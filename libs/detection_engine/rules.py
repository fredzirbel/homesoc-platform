from dataclasses import dataclass

from libs.common.models import NormalizedEvent


@dataclass(frozen=True)
class DetectionRule:
    rule_id: str
    rule_name: str
    severity: str
    attack_technique: str
    recommendation: str

    def matches(self, event: NormalizedEvent) -> bool:
        message = event.message.lower()

        if self.rule_id == "HS-001":
            return event.source == "opnsense" and "failed login" in message
        if self.rule_id == "HS-002":
            return event.source == "proxmox" and "authentication failure" in message and "root@pam" in message
        if self.rule_id == "HS-003":
            return event.source in {"docker", "lxc"} and ("--privileged" in message or "privileged=true" in message)
        if self.rule_id == "HS-004":
            return (
                event.source == "opnsense"
                and "filterlog" in message
                and "match,block,in" in message
            )
        return False


DEFAULT_RULES: list[DetectionRule] = [
    DetectionRule(
        rule_id="HS-001",
        rule_name="Repeated Failed Firewall Login",
        severity="high",
        attack_technique="T1110",
        recommendation="Investigate source IP, enforce MFA, and confirm no brute-force campaign is active.",
    ),
    DetectionRule(
        rule_id="HS-002",
        rule_name="Proxmox Root Authentication Failure",
        severity="high",
        attack_technique="T1078",
        recommendation="Validate root account access policy and review failed auth source.",
    ),
    DetectionRule(
        rule_id="HS-003",
        rule_name="Privileged Container Execution",
        severity="medium",
        attack_technique="T1611",
        recommendation="Review container runtime config and remove privileged mode unless explicitly required.",
    ),
    DetectionRule(
        rule_id="HS-004",
        rule_name="OPNsense Inbound Blocked Traffic",
        severity="medium",
        attack_technique="T1595",
        recommendation="Review repeated inbound scan/connection attempts and validate WAN firewall policy.",
    ),
]
