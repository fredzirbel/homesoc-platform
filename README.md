# HomeSOC Platform

**Live homelab telemetry pipeline for detection engineering and SOC automation practice.**

![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/runtime-Docker-2496ED?logo=docker&logoColor=white)
![Elastic](https://img.shields.io/badge/backend-Elasticsearch-005571?logo=elasticsearch&logoColor=white)
![Status](https://img.shields.io/badge/status-active-success)

HomeSOC ingests live logs from OPNsense and Proxmox into **Elasticsearch**, normalizes
events, evaluates ATT&CK-mapped detections, and publishes analyst-ready Discord alerts.
It runs in a dedicated Proxmox LXC on a full **ELK stack** (Elasticsearch, Logstash,
Kibana) and is built to demonstrate a real detection-engineering workflow end to end.

## What It Does

- Ingests syslog telemetry from OPNsense and Proxmox (real homelab traffic)
- Normalizes events into ECS-like fields with private-IP masking
- Stores events and alerts in Elasticsearch (`homesoc-events-*`, `homesoc-alerts-*`)
- Runs detection rules with suppression logic (`HS-001` to `HS-004`)
- Sends formatted Discord alerts to `#HomeSOC`
- Keeps response mode in `dry-run` for safe tuning

## Detection Set

- `HS-001` Repeated Failed Firewall Login (`T1110`)
- `HS-002` Proxmox Root Authentication Failure (`T1078`)
- `HS-003` Privileged Container Execution (`T1611`)
- `HS-004` OPNsense Inbound Blocked Traffic (`T1595`), tuned suppression window

## Architecture
1. `apps/api` — FastAPI ingest and replay API, runs the detection engine
2. `libs/common` — config, models, normalization, redaction
3. `libs/detection_engine` — rule matching and suppression controls
4. `libs/connectors` — Elasticsearch + Discord integrations
5. `logstash/pipeline` — syslog/EVE-JSON ingest pipeline (port 5140)
6. `docker-compose.yml` — Elasticsearch, Logstash, Kibana, and the API runtime
7. `docs/runbooks` — source onboarding and Proxmox deployment workflows

## Quick Start

Preferred runtime: a dedicated Proxmox LXC. Requires Docker + Compose.

```bash
cp .env.example .env
# edit .env: set ELASTIC_PASSWORD, KIBANA_SYSTEM_PASSWORD, ELASTICSEARCH_PASSWORD
# (keep ELASTICSEARCH_PASSWORD == ELASTIC_PASSWORD), and DISCORD_WEBHOOK_URL

docker compose up -d elasticsearch
# wait for ES to be healthy, then set the kibana_system password to match .env:
docker exec -it homesoc-elasticsearch \
  bin/elasticsearch-reset-password -u kibana_system -i

docker compose up -d
```

Endpoints:

- API health: `http://<homesoc-ip>:8000/health`
- API docs (OpenAPI): `http://<homesoc-ip>:8000/docs`
- Kibana: `http://<homesoc-ip>:5601` (example: `http://192.168.1.196:5601`)

Ingest a single event:

```bash
curl -s -X POST http://localhost:8000/ingest/syslog \
  -H "Content-Type: application/json" \
  --data '{"source":"opnsense","raw_event":"<13>Mar 3 11:20:00 opnsense sshd[123]: Failed login from 10.0.0.9 to 172.16.1.2"}'
```

Replay a batch of sanitized samples:

```bash
curl -s -X POST http://localhost:8000/replay \
  -H "Content-Type: application/json" \
  --data @samples/sanitized-logs/sample-syslog.json
```

## Configuration

All runtime config is environment-driven (see `.env.example`):

| Variable | Purpose |
|----------|---------|
| `ELASTICSEARCH_URL` | ES endpoint the API connects to (`http://elasticsearch:9200` in compose) |
| `ELASTICSEARCH_USERNAME` / `ELASTICSEARCH_PASSWORD` | API auth to ES (`elastic` user) |
| `ELASTICSEARCH_VERIFY_CERTS` | TLS verification toggle (TLS typically terminated upstream) |
| `ELASTIC_PASSWORD` | Bootstraps the `elastic` superuser on first ES start |
| `KIBANA_SYSTEM_PASSWORD` | Password for the `kibana_system` user |
| `DISCORD_WEBHOOK_URL` | Alert destination |
| `DRY_RUN` | When `true`, detections are evaluated but no response actions taken |
| `SUPPRESSION_SECONDS` | Default alert suppression window |

## Testing

```bash
python -m pip install -e ".[dev]"
python -m ruff check .
python -m mypy apps libs
python -m pytest -q
```

## Safety

- Private RFC1918 IPs are masked as `x.x.x.x` during normalization
- `.env` is excluded from git; no secrets are committed
- `DRY_RUN=true` by default for all response recommendations

## Documentation

- `docs/architecture/homelab-inventory.md`
- `docs/architecture/mvp-architecture.md`
- `docs/runbooks/source-onboarding-checklist.md`
- `docs/runbooks/opnsense-syslog-setup.md`
- `docs/runbooks/proxmox-log-forwarding.md`
- `docs/runbooks/proxmox-lxc-deployment.md`

## Notes

- Backend is Elasticsearch via `elasticsearch-py`; Kibana provides the analyst UI.
- The API listens on port **8000**.
