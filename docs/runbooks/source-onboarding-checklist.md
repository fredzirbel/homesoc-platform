# Source Onboarding Checklist (Your Homelab)

Date baseline: March 3, 2026

## Priority 1: OPNsense (VM 100)
1. Enable remote syslog target to HomeSOC receiver IP.
2. Include firewall + auth facilities.
3. Send test auth failure event and confirm ingest.

## Priority 2: Proxmox Node (`pve`)
1. Add rsyslog forwarding rule (auth/daemon facilities).
2. Restart rsyslog and send `logger` test entry.
3. Confirm `source=proxmox` parsing and detection tagging.

## Priority 3: Docker CT (`CT 103`)
1. Ship Docker daemon or container logs via local forwarder.
2. Map container name/service tags to `service.name`.
3. Validate privileged container detection and suppression behavior.

## Priority 4: UniFi + AdGuard (`CT 101/102`)
1. Decide which event types are high signal for MVP.
2. Add parsers only for selected high-signal events.
3. Track parse success and false positive impact before expanding.
