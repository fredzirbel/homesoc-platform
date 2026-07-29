from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from libs.common.config import get_settings
from libs.common.models import IngestRequest, NormalizedEvent
from libs.common.normalize import normalize_syslog
from libs.connectors.discord import DiscordNotifier
from libs.connectors.elasticsearch_client import ElasticsearchConnector
from libs.detection_engine.engine import DetectionEngine

settings = get_settings()
elasticsearch = ElasticsearchConnector(
    url=settings.elasticsearch_url,
    username=settings.elasticsearch_username,
    password=settings.elasticsearch_password,
    verify_certs=settings.elasticsearch_verify_certs,
)
detector = DetectionEngine(suppression_seconds=settings.suppression_seconds)
discord = DiscordNotifier(webhook_url=settings.discord_webhook_url)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        try:
            await asyncio.to_thread(elasticsearch.ensure_indices)
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(f"failed to initialize Elasticsearch indices: {exc}") from exc
        yield
    finally:
        await discord.close()
        await asyncio.to_thread(elasticsearch.close)


app = FastAPI(title="HomeSOC Platform API", version="0.1.0", lifespan=lifespan)


class IngestResponse(BaseModel):
    indexed_event_id: str
    alerts_triggered: int
    alert_ids: list[str]


@app.get("/health")
async def health() -> dict[str, bool | str]:
    connected = await asyncio.to_thread(elasticsearch.ping)
    return {
        "ok": True,
        "elasticsearch_connected": connected,
        "dry_run": settings.dry_run,
    }


@app.post("/ingest/syslog", response_model=IngestResponse)
async def ingest_syslog(payload: IngestRequest) -> IngestResponse:
    event = normalize_syslog(source=payload.source, raw_event=payload.raw_event)
    return await _process_event(event)


@app.post("/replay", response_model=list[IngestResponse])
async def replay(events: list[IngestRequest]) -> list[IngestResponse]:
    if not events:
        raise HTTPException(status_code=400, detail="events list cannot be empty")
    responses: list[IngestResponse] = []
    for entry in events:
        event = normalize_syslog(source=entry.source, raw_event=entry.raw_event)
        responses.append(await _process_event(event))
    return responses


async def _process_event(event: NormalizedEvent) -> IngestResponse:
    event_id = await asyncio.to_thread(elasticsearch.index_event, event.to_index_document())
    alerts = detector.evaluate(event, dry_run=settings.dry_run)
    for alert in alerts:
        await asyncio.to_thread(elasticsearch.index_alert, alert.to_index_document())
        await discord.send_alert(alert)

    return IngestResponse(
        indexed_event_id=event_id,
        alerts_triggered=len(alerts),
        alert_ids=[a.alert_id for a in alerts],
    )
