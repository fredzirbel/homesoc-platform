# MVP Architecture

## Data Flow
1. OPNsense and Proxmox send raw syslog to Logstash on TCP or UDP port `5140`.
2. Logstash parses syslog or Suricata EVE JSON and indexes it into Elasticsearch.
3. API clients can also send events to FastAPI `/ingest/syslog` or `/replay`.
4. The normalization layer parses API events and redacts sensitive local network data.
5. Normalized API events are indexed into `homesoc-events-*`.
6. The detection engine evaluates normalized events against loaded rules.
7. Alert documents are indexed into `homesoc-alerts-*`.
8. The Discord notifier posts analyst-ready alert summaries.

## Reliability Controls
1. Elasticsearch index templates are created on API startup.
2. Alert suppression windows reduce duplicate noise.
3. Expired suppression state is pruned in-process.
4. The health endpoint reports Elasticsearch connectivity and runtime mode.
5. Compose health checks and restart policies supervise each service.

## Security Controls
1. Private IP masking in normalized output.
2. Dry-run default for all response-style actions.
3. Environment-based secret management with `.env` excluded from Git and Docker builds.
4. Elasticsearch security enabled and the API container runs as a non-root user.
