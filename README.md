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

HomeSOC collects Proxmox syslog and Suricata EVE alerts through Logstash.
The API runs a persistent observer for new Proxmox records. Analysts can preview
detections without writing events or sending notifications.

## Detection coverage

| Rule | Signal | Where it runs |
| --- | --- | --- |
| HS-001 | Firewall login failure | Preview |
| HS-002 | Proxmox root authentication failure | Observer and preview |
| HS-003 | Privileged container indicator | Preview |
| HS-004 | Inbound firewall block | Preview |
| HS-005 | Windows Security event 4625 | Offline training |
| HS-006 | SSH password failure | Observer, preview and offline training |

The observer recognizes both the bundled Logstash syslog fields and parsed
host_name/program/message records. It checks the configured host every 15 seconds,
stores source references in Elasticsearch, and persists checkpoints in SQLite.
Suppression groups live matches by rule and host for 300 seconds by default.

**Migration:** Both POST endpoints now require a bearer token and return previews
only. indexed_event_id is null. The worker always marks local matches as dry runs.
Discord delivery is disconnected. Existing callers that rely on persisted replay
events or webhook delivery must adjust before upgrading.

## Quick start

Use a private Linux host with Docker Compose. Choose three distinct passwords in
.env and a random PREVIEW_TOKEN. A blank token disables both preview routes.
Set PROXMOX_HOST to your parsed hostname. Keep secrets outside source control.

```bash
cp .env.example .env
# Fill in .env before continuing
docker compose up -d elasticsearch
# For a new cluster set kibana_system to match KIBANA_SYSTEM_PASSWORD
docker exec -it homesoc-elasticsearch bin/elasticsearch-reset-password -u kibana_system -i
docker compose up -d kibana logstash
```

Complete [observer setup](docs/runbooks/observer.md) before starting the API.
Provision the two output indices and dedicated runtime account. Forward Proxmox
logs to port 5140. The first poll skips existing history.

```bash
docker compose up -d --build homesoc-api
curl -fsS http://localhost:8000/health
# Export PREVIEW_TOKEN in this shell for the following example
curl -fsS http://localhost:8000/replay \
  -H "Authorization: Bearer $PREVIEW_TOKEN" \
  -H "Content-Type: application/json" \
  --data @samples/sanitized-logs/sample-syslog.json
```

## Offline practice

With the Python dependencies available, pipe synthetic JSON lines into the
training command. It prints the line number and matching rule IDs. The first
example should match HS-005 and the second should return an empty list.

```bash
python -m apps.worker.training <<'EVENTS'
{"source":"windows","program":"Microsoft-Windows-Security-Auditing","event_id":4625}
{"source":"windows","program":"Microsoft-Windows-Security-Auditing","event_id":4624}
EVENTS
```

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
- Preview requests and offline training do not write to Elasticsearch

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
