"""Single-process observer for append-only, single-shard Proxmox indices."""
from __future__ import annotations

import fcntl
import logging
import sqlite3
import time
from datetime import UTC, datetime
from threading import Event
from typing import Any

from elastic_transport import TransportError
from elasticsearch import ApiError, ConflictError, Elasticsearch

from libs.common.config import Settings
from libs.common.models import NormalizedEvent
from libs.detection_engine.engine import DetectionEngine

Document = dict[str, Any]
STATUS = "homesoc-worker-status-v1"
ALERTS = "homesoc-alerts-observer-v1"
logger = logging.getLogger(__name__)
logging.getLogger("elastic_transport").setLevel(logging.ERROR)


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS cursors(uuid TEXT PRIMARY KEY, seq INTEGER);
    CREATE TABLE IF NOT EXISTS suppression(key TEXT PRIMARY KEY, until REAL);
    CREATE TABLE IF NOT EXISTS totals(id INTEGER PRIMARY KEY, processed INTEGER,
        skipped INTEGER, alerts INTEGER, suppressed INTEGER, last_seen TEXT);
    """)
    return db


def parse(doc: Document, host: str = "pve") -> NormalizedEvent | None:
    # Support both parsed Logstash layouts. Never trust an index prefix as a host.
    if "syslog_host" in doc:
        node, app, message = doc["syslog_host"], doc.get("syslog_program"), doc.get("syslog_message")
    else:
        if doc.get("log_type") != "proxmox":
            return None
        node, app, message = doc.get("host_name"), doc.get("program"), doc.get("message")
    if not host or node != host or not isinstance(app, str) or not isinstance(message, str):
        return None
    if any(tag in (doc.get("tags") or []) for tag in ("_grokparsefailure", "_syslog_grok_failure")):
        return None
    program = app.split("[")[0]
    source = "linux" if program in {"sshd", "sshd-session"} else "proxmox"
    return NormalizedEvent(source=source, host_name=host, app_name=program,
                           message=message, raw_event="")


def consume(db: sqlite3.Connection, client: Elasticsearch, uid: str, hit: Document,
            window: int, host: str = "pve") -> None:
    seq = hit["_seq_no"]
    doc = hit["_source"]
    event = parse(doc, host)
    created = suppressed = 0
    now = time.time()
    with db:
        for a in DetectionEngine().evaluate(event, dry_run=True) if event else []:
            key = f"{a.rule_id}:{event.host_name}"
            if db.execute("SELECT 1 FROM suppression WHERE key=? AND until>?", (key, now)).fetchone():
                suppressed += 1
                continue
            a.alert_id = f"{uid}-{seq}-{a.rule_id}"
            a.evidence = "Review the linked source document in the original index"
            record = dict(a.to_index_document(), input_index=hit["_index"], input_id=hit["_id"],
                          input_time=str(doc.get("@timestamp", "")))
            try:
                client.create(index=ALERTS, id=a.alert_id, document=record)
            except ConflictError as err:
                if err.error != "version_conflict_engine_exception":
                    raise
            db.execute("REPLACE INTO suppression VALUES (?,?)", (key, now + window))
            created += 1
        db.execute("REPLACE INTO cursors VALUES (?,?)", (uid, seq))
        db.execute("""UPDATE totals SET processed=processed+1, skipped=skipped+?,
                      alerts=alerts+?, suppressed=suppressed+?, last_seen=? WHERE id=1""",
                   (int(event is None), created, suppressed, datetime.now(UTC).isoformat()))


def page(client: Elasticsearch, name: str, seq: int | None = None) -> list[Document]:
    result = client.search(index=name, size=1 if seq is None else 250,
                           sort=[{"_seq_no": "desc" if seq is None else "asc"}],
                           query={"match_all": {}} if seq is None else {"range": {"_seq_no": {"gt": seq}}},
                           source_includes=["host_name","program","message","log_type","tags","@timestamp",
                                            "syslog_host","syslog_program","syslog_message"],
                           seq_no_primary_term=True, track_total_hits=False, allow_partial_search_results=False)
    if result["timed_out"] or result["_shards"]["failed"]:
        raise RuntimeError("incomplete search")
    return list(result["hits"]["hits"])


class Worker:
    def __init__(self, config: Settings) -> None:
        self.config = config
        self.last = 0.0
        self.status: Document = {}
        self.error = "starting"

    def health(self) -> Document:
        ok = not self.error and time.monotonic() - self.last < 90
        return dict(self.status, ok=ok, elasticsearch_connected=ok, dry_run=True,
                    worker=self.error or ("running" if ok else "stale"))

    def poll(self, db: sqlite3.Connection, client: Elasticsearch, stop: Event) -> int:
        settings = client.indices.get_settings(index="proxmox-*", name="index.number_of_shards,index.uuid",
                                               allow_no_indices=False)
        indices = {}
        for name, value in settings.items():
            info = value["settings"]["index"]
            if info["number_of_shards"] != "1":
                raise RuntimeError("unsupported shard count")
            indices[name] = info["uuid"]
        if not indices:
            raise RuntimeError("missing input")
        if not db.execute("SELECT 1 FROM totals").fetchone():
            with db:
                for name, uid in indices.items():
                    head = page(client, name)
                    db.execute("INSERT INTO cursors VALUES (?,?)", (uid, head[0]["_seq_no"] if head else -1))
                db.execute("INSERT INTO totals VALUES (1,0,0,0,0,NULL)")
        busy = False
        for name, uid in sorted(indices.items(), reverse=True):
            cursor = db.execute("SELECT seq FROM cursors WHERE uuid=?", (uid,)).fetchone()
            hits = page(client, name, cursor[0] if cursor else -1)
            busy |= len(hits) == 250
            for hit in hits:
                if stop.is_set():
                    return 1
                consume(db, client, uid, hit, self.config.suppression_seconds, self.config.proxmox_host)
        row = db.execute("SELECT processed, skipped, alerts, suppressed, last_seen FROM totals").fetchone()
        status: Document = dict(zip(("processed","skipped","alerts","suppressed","last_seen"), row))
        status.update(indices=len(indices), catching_up=busy, **{"@timestamp": datetime.now(UTC).isoformat()})
        client.index(index=STATUS, id="current", document=status)
        self.status, self.error, self.last = status, "", time.monotonic()
        return 1 if busy else 15

    def run(self, stop: Event) -> None:
        delay = 2
        while not stop.is_set():
            try:
                with open("/state/observer.lock", "a") as lock:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    cfg = self.config
                    db = connect("/state/checkpoints.sqlite3")
                    try:
                        with Elasticsearch(cfg.elasticsearch_url,
                                basic_auth=(cfg.elasticsearch_username, cfg.elasticsearch_password),
                                verify_certs=cfg.elasticsearch_verify_certs, request_timeout=5,
                                max_retries=0) as client:
                            while not stop.is_set():
                                seconds = self.poll(db, client, stop)
                                delay = 2
                                stop.wait(seconds)
                    finally:
                        db.close()
            except (ApiError, TransportError, OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
                self.error = type(exc).__name__
                logger.warning("Observer retry in %ss (%s)", delay, self.error)
                stop.wait(delay)
                delay = min(delay * 2, 60)
