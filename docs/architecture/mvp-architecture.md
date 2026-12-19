# HomeSOC data flow

1. Logstash receives EVE JSON and syslog on TCP or UDP port 5140.
2. Elasticsearch retains raw inputs in daily suricata-* and proxmox-* indices.
3. A single worker inside FastAPI polls the Proxmox indices and evaluates parsed records.
4. SQLite holds checkpoints, counters and suppression deadlines. Matches create local
   alert documents with source references. Kibana reads matches and worker status.
5. Authenticated HTTP previews and the offline exercise command evaluate samples
   independently. Neither path writes to the collector or contacts Discord.

See [observer setup and recovery](../runbooks/observer.md) for permissions,
failure behavior, limitations and operational checks.
