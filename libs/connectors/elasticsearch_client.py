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
        for category in ("events", "alerts"):
            self.client.indices.put_index_template(
                name=f"homesoc-{category}-template",
                index_patterns=[f"homesoc-{category}-*"],
                template={"mappings": {"dynamic": True}},
                priority=1,
            )

    def ping(self) -> bool:
        return bool(self.client.ping())

    def close(self) -> None:
        self.client.close()

    def _index_document(self, prefix: str, document: dict[str, Any]) -> str:
        index_name = f"{prefix}-{datetime.now(UTC):%Y.%m.%d}"
        result = self.client.index(index=index_name, document=document)
        return str(result.get("_id"))

    def index_event(self, document: dict[str, Any]) -> str:
        return self._index_document("homesoc-events", document)

    def index_alert(self, document: dict[str, Any]) -> str:
        return self._index_document("homesoc-alerts", document)
