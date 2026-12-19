"""Offline exercise. One synthetic JSON object per line. Never print input."""
import json
import sys
from typing import Any

from libs.common.models import NormalizedEvent
from libs.detection_engine.engine import DetectionEngine


def preview(row: dict[str, Any]) -> list[str]:
    event = NormalizedEvent(source=row["source"], host_name="training",
                            app_name=row["program"], message=row.get("message", ""),
                            raw_event="", metadata={"event_id": row.get("event_id")})
    return [a.rule_id for a in DetectionEngine().evaluate(event)]


if __name__ == "__main__":
    for line, raw in enumerate(sys.stdin, 1):
        try:
            print(line, preview(json.loads(raw)))
        except (ValueError, KeyError, TypeError):
            raise SystemExit(f"Invalid exercise record on line {line}") from None
