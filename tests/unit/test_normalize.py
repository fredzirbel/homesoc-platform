from datetime import UTC, datetime

from libs.common.normalize import normalize_syslog, redact_private_ips


def test_redact_private_ips_masks_rfc1918() -> None:
    line = "src=192.168.1.10 dst=8.8.8.8"
    assert redact_private_ips(line) == "src=x.x.x.x dst=8.8.8.8"


def test_normalize_syslog_parses_common_fields() -> None:
    raw = "<13>Mar  3 11:20:00 opnsense sshd[123]: Failed login from 10.0.0.9 to 172.16.1.2"
    event = normalize_syslog("opnsense", raw, now=datetime(2026, 3, 3, tzinfo=UTC))
    assert event.host_name == "opnsense"
    assert event.app_name == "sshd"
    assert event.source == "opnsense"
    assert event.log_level == "error"
    assert event.source_ip == "x.x.x.x"
    assert event.destination_ip == "x.x.x.x"


def test_normalize_syslog_fallback() -> None:
    event = normalize_syslog("Docker", "random event without syslog shape")
    assert event.metadata["parser"] == "fallback"
    assert event.host_name == "unknown"
    assert event.source == "docker"
