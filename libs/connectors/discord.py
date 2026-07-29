import httpx

from libs.common.models import Alert


class DiscordNotifier:
    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url.strip()

    async def send_alert(self, alert: Alert) -> bool:
        if not self.webhook_url:
            return False

        evidence = alert.evidence.strip().replace("```", "'''")
        if len(evidence) > 350:
            evidence = f"{evidence[:347]}..."
        recommendation = alert.recommendation.strip()
        if len(recommendation) > 400:
            recommendation = f"{recommendation[:397]}..."
        mode = "DRY-RUN" if alert.dry_run else "LIVE"

        payload = {
            "content": (
                f"**HomeSOC Alert**\n"
                f"**Severity:** `{alert.severity.upper()}`\n"
                f"**Rule:** `{alert.rule_id}` {alert.rule_name}\n"
                f"**ATT&CK:** `{alert.attack_technique}`\n"
                f"**Source:** `{alert.source}` | **Host:** `{alert.host_name}`\n"
                f"**Mode:** `{mode}`\n"
                f"**Evidence**\n"
                f"```text\n{evidence}\n```\n"
                f"**Recommendation:** {recommendation}"
            )
        }
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(self.webhook_url, json=payload)
            return response.status_code < 300
