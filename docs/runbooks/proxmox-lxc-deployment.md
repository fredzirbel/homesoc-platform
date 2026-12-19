# Proxmox LXC Deployment (Recommended)

Date baseline: July 28, 2026

This deploys HomeSOC inside a dedicated Ubuntu LXC on your Proxmox host.

## 1. Create LXC (on Proxmox)
Suggested container:
- OS: Ubuntu 24.04 template
- vCPU: 4
- RAM: 8 GB (minimum 6 GB)
- Disk: 64 GB
- Network: `vmbr0` with static IP preferred
- Features: `nesting=1`, `keyctl=1`

Example (using `CT 105`):
```bash
pct create 105 local:vztmpl/ubuntu-24.04-standard_24.04-1_amd64.tar.zst \
  --hostname homesoc \
  --cores 4 --memory 8192 --swap 1024 \
  --rootfs local-lvm:64 \
  --net0 name=eth0,bridge=vmbr0,ip=dhcp,type=veth \
  --features nesting=1,keyctl=1 --unprivileged 1
pct start 105
pct exec 105 -- bash -lc "apt-get update && apt-get install -y curl git ca-certificates"
```

## 2. Install Docker inside LXC
Run in container shell:
```bash
apt-get update
apt-get install -y ca-certificates curl gnupg
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo $VERSION_CODENAME) stable" \
  | tee /etc/apt/sources.list.d/docker.list > /dev/null
apt-get update
apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
systemctl enable docker
systemctl start docker
docker --version
docker compose version
```

## 3. Clone HomeSOC repo and configure env
```bash
cd /opt
git clone <YOUR_GITHUB_REPO_URL> homesoc-platform
cd /opt/homesoc-platform
cp .env.example .env
```

Follow the [quick start](../../README.md#quick-start) and
[observer setup](observer.md). Use the dedicated runtime account. The
Elasticsearch administrator password must stay out of the API environment.

## 5. Configure log forwarding
1. OPNsense -> Logstash syslog target at `<LXC_IP>:5140`.
2. Proxmox node -> rsyslog forward to `<LXC_IP>:5140`.
3. Verify the configured hostname matches the parsed syslog host.

See:
- `opnsense-syslog-setup.md`
- `proxmox-log-forwarding.md`

## 6. Auto-start on boot with systemd
Create `/etc/systemd/system/homesoc-compose.service`:

```ini
[Unit]
Description=HomeSOC Docker Compose Stack
Requires=docker.service
After=docker.service network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/homesoc-platform
ExecStart=/usr/bin/docker compose up -d
ExecStop=/usr/bin/docker compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
```

Enable:
```bash
systemctl daemon-reload
systemctl enable homesoc-compose.service
systemctl start homesoc-compose.service
systemctl status homesoc-compose.service --no-pager
```

## 7. Verification
```bash
curl -s http://localhost:8000/health
```

See [authenticated replay](../../README.md#quick-start) for a preview-only test.
