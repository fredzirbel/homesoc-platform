from __future__ import annotations

import ipaddress
import re
from datetime import UTC, datetime
from typing import Iterable

from libs.common.models import NormalizedEvent

SYSLOG_RE = re.compile(
    r"^(?:<\d+>)?(?P<ts>\w{3}\s+\d+\s+\d+:\d+:\d+)\s+(?P<host>[^\s]+)\s+(?P<app>[^:\[]+)(?:\[\d+\])?:\s*(?P<msg>.*)$"
)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _find_ips(text: str) -> list[str]:
    ips: list[str] = []
    for candidate in IP_RE.findall(text):
        try:
            ipaddress.ip_address(candidate)
            ips.append(candidate)
        except ValueError:
            continue
    return ips


def _mask_private_ip(candidate: str) -> str:
    ip = ipaddress.ip_address(candidate)
    if ip.is_private:
        return "x.x.x.x"
    return candidate


def redact_private_ips(text: str) -> str:
    return IP_RE.sub(lambda m: _mask_private_ip(m.group(0)), text)


def sanitize_hostname(name: str) -> str:
    if "." in name and not name.endswith(".local"):
        return "host-redacted"
    return name


def normalize_syslog(source: str, raw_event: str, now: datetime | None = None) -> NormalizedEvent:
    timestamp = now or datetime.now(UTC)
    original = raw_event.strip()
    original_ips = _find_ips(original)
    masked_ips = [_mask_private_ip(ip) for ip in original_ips]
    cleaned = redact_private_ips(original)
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
        source=source.lower(),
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


def _contains_any(text: str, tokens: Iterable[str]) -> bool:
    lowered = text.lower()
    return any(token in lowered for token in tokens)


def _infer_category(source: str, message: str) -> str:
    lowered = f"{source} {message}".lower()
    if _contains_any(lowered, ["login", "auth", "pam", "sudo"]):
        return "authentication"
    if _contains_any(lowered, ["dns", "firewall", "blocked", "suricata"]):
        return "network"
    return "host"


def _infer_action(message: str) -> str:
    if _contains_any(message, ["fail", "denied", "blocked"]):
        return "deny"
    if _contains_any(message, ["allow", "accepted", "success"]):
        return "allow"
    return "observe"


def _infer_log_level(message: str) -> str:
    if _contains_any(message, ["critical", "panic", "fatal"]):
        return "critical"
    if _contains_any(message, ["error", "failed", "denied"]):
        return "error"
    if _contains_any(message, ["warn"]):
        return "warning"
    return "info"
