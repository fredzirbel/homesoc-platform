from __future__ import annotations

from datetime import UTC, datetime
from hashlib import sha1

from libs.common.models import Alert, NormalizedEvent
from libs.detection_engine.rules import DEFAULT_RULES, DetectionRule


class DetectionEngine:
    def __init__(self, rules: list[DetectionRule] | None = None, suppression_seconds: int = 300) -> None:
        self.rules = rules or DEFAULT_RULES
        self.suppression_seconds = suppression_seconds
        self._recent_alerts: dict[str, datetime] = {}
        self._rule_suppression_overrides = {
            "HS-004": 1800,  # noisy by nature; alert at most every 30 minutes per host
        }

    def evaluate(self, event: NormalizedEvent, dry_run: bool = True) -> list[Alert]:
        now = datetime.now(UTC)
        self._prune_stale(now)
        alerts: list[Alert] = []
        for rule in self.rules:
            if not rule.matches(event):
                continue
            suppression_key = self._suppression_key(rule.rule_id, event)
            suppression_seconds = self._rule_suppression_overrides.get(
                rule.rule_id, self.suppression_seconds
            )
            if self._is_suppressed(suppression_key, now, suppression_seconds):
                continue
            self._recent_alerts[suppression_key] = now
            alert_id = self._make_alert_id(rule.rule_id, event.raw_event, now)
            alerts.append(
                Alert(
                    alert_id=alert_id,
                    rule_id=rule.rule_id,
                    rule_name=rule.rule_name,
                    severity=rule.severity,
                    attack_technique=rule.attack_technique,
                    source=event.source,
                    host_name=event.host_name,
                    evidence=event.message[:250],
                    recommendation=rule.recommendation,
                    dry_run=dry_run,
                )
            )
        return alerts

    def _prune_stale(self, now: datetime) -> None:
        max_ttl = max(
            max(self._rule_suppression_overrides.values(), default=0),
            self.suppression_seconds,
        )
        stale = [
            key
            for key, timestamp in self._recent_alerts.items()
            if (now - timestamp).total_seconds() > max_ttl
        ]
        for key in stale:
            del self._recent_alerts[key]

    def _is_suppressed(self, key: str, now: datetime, suppression_seconds: int) -> bool:
        previous = self._recent_alerts.get(key)
        if previous is None:
            return False
        return (now - previous).total_seconds() < suppression_seconds

    @staticmethod
    def _suppression_key(rule_id: str, event: NormalizedEvent) -> str:
        if rule_id == "HS-004":
            return f"{rule_id}:{event.host_name}"
        return f"{rule_id}:{event.host_name}:{event.source_ip or 'na'}"

    @staticmethod
    def _make_alert_id(rule_id: str, raw_event: str, now: datetime) -> str:
        digest = sha1(f"{rule_id}:{raw_event}:{now.isoformat()}".encode()).hexdigest()[:12]
        return f"{rule_id}-{digest}"
