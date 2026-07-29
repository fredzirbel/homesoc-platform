from datetime import UTC, datetime

from libs.common.models import NormalizedEvent
from libs.detection_engine.engine import DetectionEngine


def test_opnsense_failed_login_triggers_alert() -> None:
    engine = DetectionEngine(suppression_seconds=0)
    event = NormalizedEvent(
        timestamp=datetime(2026, 3, 3, tzinfo=UTC),
        source="opnsense",
        host_name="opnsense",
        message="Failed login from 1.2.3.4",
        raw_event="Failed login from 1.2.3.4",
    )
    alerts = engine.evaluate(event)
    assert len(alerts) == 1
    assert alerts[0].rule_id == "HS-001"


def test_suppression_prevents_duplicate_alerts() -> None:
    engine = DetectionEngine(suppression_seconds=3600)
    event = NormalizedEvent(
        source="opnsense",
        host_name="opnsense",
        source_ip="1.1.1.1",
        message="Failed login from 1.1.1.1",
        raw_event="Failed login from 1.1.1.1",
    )
    first = engine.evaluate(event)
    second = engine.evaluate(event)
    assert len(first) == 1
    assert len(second) == 0
