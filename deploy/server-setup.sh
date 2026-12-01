#!/bin/sh
# One-time setup of a fresh Ubuntu 24.04 server (Oracle Cloud Always Free, or any VPS).
# Installs Docker and opens ports 80 and 443 in the server's own firewall.
# Run as the default user:  sh deploy/server-setup.sh
set -eu

echo "== Docker"
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh
  sudo sh /tmp/get-docker.sh
  sudo usermod -aG docker "$USER"
fi

echo "== Firewall: allow web traffic (Oracle's Ubuntu images block it with iptables)"
for port in 80 443; do
  if ! sudo iptables -C INPUT -p tcp --dport "$port" -m state --state NEW -j ACCEPT 2>/dev/null; then
    sudo iptables -I INPUT 5 -p tcp --dport "$port" -m state --state NEW -j ACCEPT
  fi
done
if [ -d /etc/iptables ]; then
  sudo sh -c 'iptables-save > /etc/iptables/rules.v4'
fi

echo "== Done. Log out and back in once (so docker works without sudo), then follow GO_LIVE.md step 3."
