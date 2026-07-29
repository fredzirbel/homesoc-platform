# Proxmox Log Forwarding to HomeSOC (MVP)

These steps forward Proxmox node logs to HomeSOC via rsyslog.

## 1. Add rsyslog forwarder rule on Proxmox
Edit `/etc/rsyslog.d/60-homesoc.conf`:

```conf
# Forward auth and daemon logs to HomeSOC receiver
auth,authpriv.*  @HOMESOC_IP:5140
daemon.*         @HOMESOC_IP:5140
```

Use `@@HOMESOC_IP:5140` for TCP instead of UDP if preferred.

## 2. Restart rsyslog
```bash
systemctl restart rsyslog
systemctl status rsyslog --no-pager
```

## 3. Validate log flow from Proxmox
```bash
logger -p authpriv.info "homesoc test from proxmox"
```

Check the `proxmox-*` Elasticsearch index or Logstash logs for the test message.

## Notes
- Keep this in MVP scope: auth and daemon facilities are sufficient.
- Expand to additional facilities after baseline stability metrics are healthy.
