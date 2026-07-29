<div align="center">

# HomeSOC Platform

**Live homelab telemetry pipeline for detection engineering and SOC automation practice.**

![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white)
![Docker](https://img.shields.io/badge/runtime-Docker-2496ED?logo=docker&logoColor=white)
![Elastic](https://img.shields.io/badge/backend-Elasticsearch-005571?logo=elasticsearch&logoColor=white)
![Status](https://img.shields.io/badge/status-active-success)
[![CI](https://github.com/fredzirbel/homesoc-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/fredzirbel/homesoc-platform/actions/workflows/ci.yml)

</div>

---

HomeSOC is an ELK-native security telemetry and detection platform for a live homelab.
Logstash receives raw OPNsense and Proxmox telemetry for Elasticsearch and Kibana, while
the FastAPI ingestion path normalizes events, evaluates ATT&CK-mapped detections, stores
alerts in Elasticsearch, and publishes analyst-ready Discord notifications.

The complete stack runs in a dedicated Proxmox LXC using Elasticsearch, Logstash,
Kibana, and the HomeSOC API.

## What It Does

- Receives OPNsense and Proxmox syslog/EVE JSON through Logstash on port `5140`
- Stores collector telemetry in daily Elasticsearch indices (`proxmox-*`, `suricata-*`)
- Normalizes API-ingested events into ECS-like fields with private-IP masking
- Stores normalized events and alerts in `homesoc-events-*` and `homesoc-alerts-*`
- Runs ATT&CK-mapped detection rules with suppression logic (`HS-001` to `HS-004`)
- Sends formatted Discord alerts for API-ingested detections
- Keeps response mode in `dry-run` for safe tuning

## Detection Set

- `HS-001` Repeated Failed Firewall Login (`T1110`)
- `HS-002` Proxmox Root Authentication Failure (`T1078`)
- `HS-003` Privileged Container Execution (`T1611`)
- `HS-004` OPNsense Inbound Blocked Traffic (`T1595`), tuned suppression window

## Architecture

```text
OPNsense / Proxmox ──syslog:5140──> Logstash ──> Elasticsearch ──> Kibana

HTTP clients / replay ──:8000──> FastAPI ──> normalize + detect
                                      ├──> Elasticsearch events and alerts
                                      └──> Discord notifications
```

1. `apps/api` — FastAPI ingestion and replay API
2. `libs/common` — configuration, models, normalization, and redaction
3. `libs/detection_engine` — rule matching and suppression controls
4. `libs/connectors` — Elasticsearch and Discord integrations
5. `logstash/pipeline` — raw syslog/EVE JSON collection and routing
6. `docker-compose.yml` — Elasticsearch, Logstash, Kibana, and API runtime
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
docker compose ps
curl -s http://localhost:8000/health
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

GitHub Actions runs the same quality gates, validates the Compose configuration, and
builds the API container on every pull request and every push to `main`.

## Safety

- Private RFC1918 IPs are masked as `x.x.x.x` during normalization
- `.env` is excluded from Git and the Docker build context
- The API container runs as a non-root user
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
