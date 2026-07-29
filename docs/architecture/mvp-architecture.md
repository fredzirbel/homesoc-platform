# MVP Architecture

## Data Flow
1. Log source emits event (`opnsense` / `proxmox` / `docker` / `lxc`)
2. Event sent to FastAPI `/ingest/syslog` endpoint
3. Normalization layer parses and redacts sensitive local network data
4. Event indexed into `homesoc-events-*` OpenSearch index
5. Detection engine evaluates event against loaded rules
6. Alert documents indexed into `homesoc-alerts-*`
7. Discord notifier posts alert summary to `#HomeSOC`

## Reliability Controls
1. OpenSearch index templates created on API startup
2. Alert suppression window to reduce duplicate noise
3. Health endpoint checks OpenSearch connectivity and runtime mode

## Security Controls
1. Private IP masking in normalized output
2. Dry-run default for all response-style actions
3. Environment variable-based secret management
