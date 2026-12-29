#!/usr/bin/env bash
# Run once on the server, as the normal user:  bash harden.sh          then, from a NEW
# connection within 3 minutes:                bash harden.sh confirm
# Without the second step everything goes back: a mistake can't lock you out.
#
# No fail2ban on purpose: only keys can sign in, so guessing is hopeless, and a
# computer with many keys would get its owner banned.
set -euo pipefail
CONF=/etc/ssh/sshd_config.d/10-day.conf
if [[ "${1:-}" == confirm ]]; then
  sudo systemctl stop day-harden-undo.timer
  sudo ufw status verbose; echo "kept"; exit
fi
sudo systemctl reset-failed day-harden-undo.service 2>/dev/null || true
sudo systemd-run --quiet --unit day-harden-undo --on-active=180 \
  /bin/sh -c "ufw --force disable; rm -f $CONF; systemctl reload ssh"
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\nX11Forwarding no\nLoginGraceTime 30\n' \
  | sudo tee "$CONF" >/dev/null
sudo sshd -t || { sudo rm -f "$CONF"; echo "error: sshd does not accept the settings" >&2; exit 1; }
sudo systemctl reload ssh
sudo ufw default deny incoming >/dev/null; sudo ufw default allow outgoing >/dev/null
for port in 22/tcp 80/tcp 443/tcp; do sudo ufw allow "$port" >/dev/null; done
sudo ufw --force enable
# Docker opens its published ports around ufw. Only the web server should have any.
sudo docker ps --format '{{.Names}}  {{.Ports}}' 2>/dev/null | grep -E '(0\.0\.0\.0|\[::\]):' \
  | sed 's/^/open to the internet, whatever ufw says: /' || true
echo "now run 'harden.sh confirm' from a new connection within 3 minutes"
