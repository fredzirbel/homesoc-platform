from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterable
from datetime import UTC, datetime

from libs.common.models import NormalizedEvent

SYSLOG_RE = re.compile(
    r"^(?:<\d+>)?(?P<ts>\w{3}\s+\d+\s+\d+:\d+:\d+)\s+(?P<host>[^\s]+)\s+(?P<app>[^:\[]+)(?:\[\d+\])?:\s*(?P<msg>.*)$"
)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _extract_and_redact(text: str) -> tuple[list[str], str]:
    """Return validated IPs and text with private addresses redacted."""
    masked_ips: list[str] = []

    def _replacer(match: re.Match[str]) -> str:
        candidate = match.group(0)
        try:
            ip = ipaddress.ip_address(candidate)
        except ValueError:
            return candidate
        masked = "x.x.x.x" if ip.is_private else candidate
        masked_ips.append(masked)
        return masked

    redacted = IP_RE.sub(_replacer, text)
    return masked_ips, redacted


def redact_private_ips(text: str) -> str:
    _, redacted = _extract_and_redact(text)
    return redacted


def sanitize_hostname(name: str) -> str:
    if "." in name and not name.endswith(".local"):
        return "host-redacted"
    return name


def normalize_syslog(source: str, raw_event: str, now: datetime | None = None) -> NormalizedEvent:
    timestamp = now or datetime.now(UTC)
    source = source.lower()
    original = raw_event.strip()
    masked_ips, cleaned = _extract_and_redact(original)
    match = SYSLOG_RE.match(cleaned)

    if not match:
        return NormalizedEvent(
            timestamp=timestamp,
            source=source,
            host_name="unknown",
            message=cleaned,
            raw_event=cleaned,
            source_ip=masked_ips[0] if masked_ips else None,
            destination_ip=masked_ips[1] if len(masked_ips) > 1 else None,
            metadata={"parser": "fallback"},
        )

    data = match.groupdict()
    message = data["msg"].strip()
    return NormalizedEvent(
        timestamp=timestamp,
        source=source,
        host_name=sanitize_hostname(data["host"]),
        app_name=data["app"].strip().lower(),
        message=message,
        raw_event=cleaned,
        source_ip=masked_ips[0] if masked_ips else None,
        destination_ip=masked_ips[1] if len(masked_ips) > 1 else None,
        event_category=_infer_category(source, message),
        event_action=_infer_action(message),
        log_level=_infer_log_level(message),
        metadata={"parser": "syslog"},
    )


def _contains_any(lowered: str, tokens: Iterable[str]) -> bool:
    return any(token in lowered for token in tokens)


def _infer_category(source: str, message: str) -> str:
    lowered = f"{source} {message}".lower()
    if _contains_any(lowered, ("login", "auth", "pam", "sudo")):
        return "authentication"
    if _contains_any(lowered, ("dns", "firewall", "blocked", "suricata")):
        return "network"
    return "host"


def _infer_action(message: str) -> str:
    lowered = message.lower()
    if _contains_any(lowered, ("fail", "denied", "blocked")):
        return "deny"
    if _contains_any(lowered, ("allow", "accepted", "success")):
        return "allow"
    return "observe"


def _infer_log_level(message: str) -> str:
    lowered = message.lower()
    if _contains_any(lowered, ("critical", "panic", "fatal")):
        return "critical"
    if _contains_any(lowered, ("error", "failed", "denied")):
        return "error"
    if _contains_any(lowered, ("warn",)):
        return "warning"
    return "info"
