# OPNsense Syslog Setup (MVP)

1. Open OPNsense web UI.
2. Navigate to `System -> Settings -> Logging / Targets`.
3. Add a remote log target pointing to the HomeSOC Logstash host.
4. Protocol: UDP (or TCP if preferred).
5. Port: `5140`.
6. Select relevant facilities (firewall, auth, system).
7. Save and apply.

Logstash accepts the raw syslog stream directly and writes parsed events to Elasticsearch.
Use the FastAPI `/ingest/syslog` endpoint only for HTTP-based integrations.
