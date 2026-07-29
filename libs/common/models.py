from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, Field


class IngestRequest(BaseModel):
    source: str = Field(description="log source name, e.g. opnsense")
    raw_event: str = Field(min_length=1)


class NormalizedEvent(BaseModel):
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: str
    host_name: str = "unknown"
    event_category: str = "network"
    event_action: str = "observe"
    log_level: str = "info"
    message: str
    raw_event: str
    source_ip: str | None = None
    destination_ip: str | None = None
    app_name: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_index_document(self) -> dict[str, Any]:
        return {
            "@timestamp": self.timestamp.isoformat(),
            "source": {"service": self.source, "ip": self.source_ip},
            "destination": {"ip": self.destination_ip},
            "host": {"name": self.host_name},
            "event": {"category": self.event_category, "action": self.event_action},
            "log": {"level": self.log_level},
            "service": {"name": self.app_name or self.source},
            "message": self.message,
            "raw_event": self.raw_event,
            "metadata": self.metadata,
        }


class Alert(BaseModel):
    alert_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    rule_id: str
    rule_name: str
    severity: str
    attack_technique: str
    source: str
    host_name: str
    evidence: str
    recommendation: str
    dry_run: bool = True

    def to_index_document(self) -> dict[str, Any]:
        return {
            "@timestamp": self.timestamp.isoformat(),
            "alert_id": self.alert_id,
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "severity": self.severity,
            "attack_technique": self.attack_technique,
            "source": self.source,
            "host_name": self.host_name,
            "evidence": self.evidence,
            "recommendation": self.recommendation,
            "dry_run": self.dry_run,
        }
