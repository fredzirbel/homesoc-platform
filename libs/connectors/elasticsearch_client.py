from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from elasticsearch import Elasticsearch


class ElasticsearchConnector:
    def __init__(self, url: str, username: str, password: str, verify_certs: bool) -> None:
        http_auth = (username, password) if username and password else None
        self.client = Elasticsearch(
            hosts=[url],
            basic_auth=http_auth,
            verify_certs=verify_certs,
        )

    def ensure_indices(self) -> None:
        events_template = {
            "index_patterns": ["homesoc-events-*"],
            "template": {"mappings": {"dynamic": True}},
            "priority": 1,
        }
        alerts_template = {
            "index_patterns": ["homesoc-alerts-*"],
            "template": {"mappings": {"dynamic": True}},
            "priority": 1,
        }
        self.client.indices.put_index_template(name="homesoc-events-template", **events_template)
        self.client.indices.put_index_template(name="homesoc-alerts-template", **alerts_template)

    def ping(self) -> bool:
        return bool(self.client.ping())

    def index_event(self, document: dict[str, Any]) -> str:
        index_name = f"homesoc-events-{datetime.now(UTC):%Y.%m.%d}"
        result = self.client.index(index=index_name, document=document, refresh=True)
        return str(result.get("_id"))

    def index_alert(self, document: dict[str, Any]) -> str:
        index_name = f"homesoc-alerts-{datetime.now(UTC):%Y.%m.%d}"
        result = self.client.index(index=index_name, document=document, refresh=True)
        return str(result.get("_id"))
