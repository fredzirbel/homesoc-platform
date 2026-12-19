# Observer setup and recovery

The API runs one Linux worker using a file lock and SQLite. Keep one replica and one
Uvicorn process. The Compose volume at `/state` must be writable by UID 10001.
The API gets only its own credentials. Protect port 8000 with a trusted network or
TLS proxy. Keep collector and database ports private.

## Provision Elasticsearch once

Start Elasticsearch and Kibana following the README. In Kibana Dev Tools, use an
administrator for these requests. For an existing installation inspect the indices
first and preserve existing data. Create only missing indices. Choose a replica
count appropriate to the cluster. These examples assume one node.

```http
PUT homesoc-worker-status-v1
{
  "settings": {"number_of_replicas": 0},
  "mappings": {"properties": {
    "@timestamp": {"type": "date"}, "last_seen": {"type": "date"},
    "processed": {"type": "long"}, "skipped": {"type": "long"},
    "alerts": {"type": "long"}, "suppressed": {"type": "long"},
    "indices": {"type": "long"}, "catching_up": {"type": "boolean"}
  }}
}

PUT homesoc-alerts-observer-v1
{
  "settings": {"number_of_replicas": 0},
  "mappings": {"properties": {
    "@timestamp": {"type": "date"}, "rule_id": {"type": "keyword"},
    "input_id": {"type": "keyword"}, "input_index": {"type": "keyword"},
    "input_time": {"type": "keyword"}, "dry_run": {"type": "boolean"}
  }}
}

PUT _security/role/homesoc_observer
{
  "cluster": [],
  "indices": [
    {"names":["proxmox-*"], "privileges":["read","view_index_metadata"]},
    {"names":["homesoc-alerts-observer-v1"], "privileges":["create_doc"]},
    {"names":["homesoc-worker-status-v1"], "privileges":["index"]}
  ]
}
```

In Stack Management create a native user named `homesoc_runtime` with only this
role. Store its password in `ELASTICSEARCH_PASSWORD` in the private .env file.
Use separate credentials for Kibana and the elastic administrator.
Set `PROXMOX_HOST` to the exact hostname in your parsed records.

## Check operation

Forward Proxmox syslog and verify a matching index exists. Until then the API
returns 503 and retries. Check `GET /health` twice about 20 seconds apart.
The heartbeat should advance. Compare last_seen with the latest source arrival.
Processed includes skipped records. No matches alone cannot establish feed health.

In Kibana Discover, inspect `homesoc-worker-status-v1` for counters and
`homesoc-alerts-observer-v1` for matches. Follow input_index and input_id to the
source document. The observer timestamps processing separately from the collector.
Restrict dashboard read access separately. Plan retention for the alert index.

## Checkpoint semantics

First enrollment sets each existing index cursor to its latest visible sequence
number. New index UUIDs start from the beginning. The observer expects append-only
single-shard indices and increasing visible sequence numbers. Out-of-order visibility,
deletions or expired indices can leave gaps. A multi-shard input stops polling.
Errors retry after 2 to 60 seconds. A stale heartbeat or failed poll returns 503.

Stable alert IDs make retries idempotent. The committed cursor and per-host rule
suppression deadlines survive restarts. Preserve the volume when updating the API.
Stop the API before copying SQLite state. Losing the database causes fresh enrollment
and skips existing history. Suricata collection is independent of this worker.
