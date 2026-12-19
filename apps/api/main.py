import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Event, Thread
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Response

from apps.worker.main import Worker
from libs.common.config import get_settings
from libs.common.models import IngestRequest
from libs.common.normalize import normalize_syslog
from libs.detection_engine.engine import DetectionEngine

settings = get_settings()
worker = Worker(settings)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    stop = Event()
    thread = Thread(target=worker.run, args=(stop,), daemon=True)
    thread.start()
    try:
        yield
    finally:
        stop.set()
        thread.join(timeout=7)


app = FastAPI(title="HomeSOC local monitor", lifespan=lifespan)


@app.get("/health")
def health(response: Response) -> dict[str, Any]:
    status = worker.health()
    if not status["ok"]:
        response.status_code = 503
    return status


def authorize(authorization: str = Header(default="")) -> None:
    if not settings.preview_token or not secrets.compare_digest(
        authorization.encode(), ("Bearer " + settings.preview_token).encode()
    ):
        raise HTTPException(401, "Preview token required")


def preview(entry: IngestRequest, engine: DetectionEngine) -> dict[str, Any]:
    event = normalize_syslog(source=entry.source, raw_event=entry.raw_event)
    alerts = engine.evaluate(event, dry_run=True)
    return {"preview": True, "indexed_event_id": None, "alerts_triggered": len(alerts),
            "alert_ids": [a.alert_id for a in alerts], "rules": [a.rule_id for a in alerts]}


@app.post("/ingest/syslog", dependencies=[Depends(authorize)])
def ingest_syslog(payload: IngestRequest) -> dict[str, Any]:
    return preview(payload, DetectionEngine())


@app.post("/replay", dependencies=[Depends(authorize)])
def replay(events: list[IngestRequest]) -> list[dict[str, Any]]:
    if not 1 <= len(events) <= 500:
        raise HTTPException(400, "Provide 1 to 500 events")
    engine = DetectionEngine(suppression_seconds=settings.suppression_seconds)
    return [preview(entry, engine) for entry in events]
