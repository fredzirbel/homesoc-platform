# OPNsense Syslog Setup (MVP)

1. Open OPNsense web UI.
2. Navigate to `System -> Settings -> Logging / Targets`.
3. Add a remote log target pointing to HomeSOC API host or collector host.
4. Protocol: UDP (or TCP if preferred).
5. Port: `514` (or custom if collector uses another port).
6. Select relevant facilities (firewall, auth, system).
7. Save and apply.

Note: current MVP API ingests via HTTP endpoint. If using raw syslog transport, place a lightweight forwarder to POST logs to `/ingest/syslog`.
