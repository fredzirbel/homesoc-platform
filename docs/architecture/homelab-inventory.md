# Homelab Inventory (Captured March 3, 2026)

## Host Node
- Platform: Minisforum MS-A2
- Hypervisor: Proxmox VE on Debian 13 (trixie), kernel `6.17.13-1-pve`
- Hostname: `pve`

## Storage
- `local-lvm` (lvmthin): primary VM/LXC disk storage
- `local` (dir): local ISO/backups/templates
- `freddy-pc-backup` (CIFS): external backup share

## Virtual Machines
1. `VM 100` `opnsense`
- Status: running
- CPU: 4 cores
- RAM: 4096 MB
- Disk: 32 GB (`virtio0`)
- Security role: edge router/firewall log source

2. `VM 104` `homeassistant`
- Status: running
- CPU: 2 cores
- RAM: 4096 MB
- Disk: 32 GB (`scsi0`)
- Network: `vmbr0`
- Security role: low-priority telemetry source for phase 2

## Containers (LXC)
1. `CT 101` `unifi`
- Status: running
- CPU: 2 cores
- RAM: 2048 MB
- Rootfs: 16 GB
- Network: `vmbr0` (DHCP)

2. `CT 102` `adguard`
- Status: running
- CPU: 1 core
- RAM: 512 MB
- Rootfs: 8 GB
- Network: `vmbr0` (DHCP)

3. `CT 103` `docker`
- Status: running
- CPU: 4 cores
- RAM: 16384 MB
- Rootfs: 64 GB
- Mount: `/mnt/media`
- Network: `vmbr0` (DHCP)
- Security role: main app/log source host (ARR stack and monitoring stack likely here)

## Source Priority for MVP
1. OPNsense auth/firewall logs
2. Proxmox auth logs (`pvedaemon`, `pveproxy`, `sshd`)
3. Docker host/container runtime logs
4. LXC service logs (`unifi`, `adguard`) as follow-up

## Ingestion Plan
1. Configure OPNsense remote syslog target to HomeSOC receiver
2. Configure Proxmox rsyslog forwarding to HomeSOC receiver
3. Deploy lightweight forwarder on Docker CT to ship container logs
4. Normalize all streams into common schema and tag `source.service`
