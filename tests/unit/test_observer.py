import asyncio
import tempfile
from unittest.mock import Mock

from apps.worker.main import connect, consume, parse
from apps.worker.training import preview
from libs.connectors.discord import DiscordNotifier
from libs.detection_engine.engine import DetectionEngine


def test_observer() -> None:
    for source, program, message, eid, expected in [
        ("windows","Microsoft-Windows-Security-Auditing","",4625,["HS-005"]),
        ("windows","Microsoft-Windows-Security-Auditing","",4624,[]),
        ("windows","other","",4625,[]),
        ("linux","sshd","Failed password for alice from 192.0.2.1 port 123 ssh2",0,["HS-006"]),
        ("linux","sshd","Accepted password for alice from 192.0.2.1 port 123 ssh2",0,[]),
        ("opnsense","filterlog","12,,,match,block,in,4",0,["HS-004"]),
        ("docker","docker","run --privileged lab",0,["HS-003"]),
        ("proxmox","pvedaemon","authentication failure; user=root@pam2",0,[]),
    ]:
        row = {"source": source, "program": program, "message": message, "event_id": eid}
        assert preview(row) == expected
    doc = {
        "host_name": "pve",
        "log_type": "proxmox",
        "program": "pvedaemon",
        "message": "authentication failure; rhost=192.0.2.2 user=root@pam msg=denied",
    }
    portable = parse({
        "syslog_host": "pve",
        "syslog_program": "pvedaemon",
        "syslog_message": doc["message"],
    })
    assert portable and portable.message == doc["message"]
    assert parse(dict(doc, host_name="other")) is None
    alert, = DetectionEngine().evaluate(parse(doc))
    assert alert.rule_id == "HS-002"
    assert not asyncio.run(DiscordNotifier("https://invalid.invalid").send_alert(alert))
    hit = {"_index": "synthetic", "_id": "test", "_seq_no": 9, "_source": doc}
    client = Mock()
    with tempfile.TemporaryDirectory() as tmp:
        db = connect(tmp+"/state")
        db.execute("INSERT INTO totals VALUES (1,0,0,0,0,NULL)")
        db.commit()
        client.create.side_effect = TimeoutError()
        try:
            consume(db,client,"abc",hit,300)
        except TimeoutError:
            pass
        else:
            raise AssertionError()
        assert not db.execute("SELECT * FROM cursors").fetchall()
        client.create.side_effect = None
        consume(db,client,"abc",hit,300)
        assert "192.0.2" not in str(client.create.call_args)
        db.close()
        db = connect(tmp+"/state")
        assert db.execute("SELECT seq FROM cursors").fetchone() == (9,)
        consume(db,client,"abc",dict(hit,_seq_no=10),300)
        assert db.execute("SELECT alerts,suppressed FROM totals").fetchone() == (1,1)
        db.close()


def test_preview_routes() -> None:
    from unittest.mock import patch

    from fastapi.testclient import TestClient

    from apps.api.main import app, settings

    # No lifespan context here. The live polling thread must remain stopped.
    client = TestClient(app)
    event = {"source": "opnsense", "raw_event": "Failed login"}
    with patch.object(settings, "preview_token", "preview-fixture"):
        for url, body in [("/ingest/syslog", event), ("/replay", [event])]:
            assert client.post(url, json=body).status_code == 401
            result = client.post(url, json=body, headers={"Authorization": "Bearer preview-fixture"})
            assert result.status_code == 200
            data = result.json()
            row = data[0] if isinstance(data, list) else data
            assert row["preview"] and row["rules"] == ["HS-001"]
            assert row["indexed_event_id"] is None
    with patch.object(settings, "preview_token", ""):
        assert client.post("/replay", json=[event]).status_code == 401
    client.close()


def test_enrollment_restart_and_rollover() -> None:
    from threading import Event

    from apps.worker.main import Worker
    from libs.common.config import Settings

    stop = Event()
    client = Mock()
    worker = Worker(Settings(proxmox_host="demo"))
    shard = {"settings": {"index": {"uuid": "one", "number_of_shards": "1"}}}
    client.indices.get_settings.return_value = {"proxmox-a": shard}
    hit = {
        "_seq_no": 6,
        "_source": {
            "host_name": "demo",
            "program": "cron",
            "log_type": "proxmox",
            "message": "scheduled task",
        },
    }

    def page(*items):
        return {"timed_out": False, "_shards": {"failed": 0}, "hits": {"hits": list(items)}}

    client.search.side_effect = [page({"_seq_no": 5}), page(hit), page(), page(dict(hit, _seq_no=0))]
    with tempfile.TemporaryDirectory() as tmp:
        db = connect(tmp + "/state")
        worker.poll(db, client, stop)
        assert worker.health()["processed"] == 1
        db.close()
        db = connect(tmp + "/state")
        worker = Worker(worker.config)
        worker.poll(db, client, stop)
        assert client.search.call_args.kwargs["query"]["range"]["_seq_no"]["gt"] == 6
        shard["settings"]["index"]["uuid"] = "two"
        worker.poll(db, client, stop)
        assert client.search.call_args.kwargs["query"]["range"]["_seq_no"]["gt"] == -1
        assert worker.health()["processed"] == 2
        db.close()


def test_worker_retries_storage_errors() -> None:
    from unittest.mock import patch

    from apps.worker.main import Worker
    from libs.common.config import Settings

    worker = Worker(Settings())
    stop = Mock()
    stop.is_set.side_effect = [False, False, True]
    with patch("apps.worker.main.open", side_effect=PermissionError):
        worker.run(stop)
    assert [call.args[0] for call in stop.wait.call_args_list] == [2, 4]
    assert worker.health()["worker"] == "PermissionError"
    assert not worker.health()["ok"]
