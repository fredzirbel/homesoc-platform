import httpx

from libs.common.models import Alert


def _truncate(text: str, max_length: int) -> str:
    if len(text) > max_length:
        return f"{text[: max_length - 3]}..."
    return text


class DiscordNotifier:
    def __init__(self, webhook_url: str) -> None:
        self.webhook_url = webhook_url.strip()
        self._client = httpx.AsyncClient(timeout=10.0)

    async def send_alert(self, alert: Alert) -> bool:
        if alert.dry_run or not self.webhook_url:
            return False

        evidence = _truncate(alert.evidence.strip().replace("```", "'''"), 350)
        recommendation = _truncate(alert.recommendation.strip(), 400)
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
        response = await self._client.post(self.webhook_url, json=payload)
        return response.status_code < 300

    async def close(self) -> None:
        await self._client.aclose()
