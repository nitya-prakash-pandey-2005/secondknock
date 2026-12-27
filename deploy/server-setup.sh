#!/usr/bin/env bash
# Prepares a new Ubuntu 24.04 server. Safe to run again. From your own computer:
#   ssh -i <key> azureuser@<host> 'sudo bash -s' < deploy/server-setup.sh
# Tests and CI use only the settings part:
#   bash deploy/server-setup.sh settings <file>
set -euo pipefail

random() { od -An -v -tx1 -N32 /dev/urandom | tr -d ' \n'; }

# Never replaces a file: a new SECRET_KEY would make the stored keys and hashes useless.
write_settings() {
  if [ -e "$1" ]; then
    echo "setup: kept $1"
    return
  fi
  (
    umask 077
    mkdir -p "$(dirname "$1")"
    cat > "$1" << SETTINGS
# SecondKnock settings. Only root can read this file. Write NAME=value without spaces.

# The name people open, without https:// in front, for example secondknock.example.com
SITE_ADDRESS=

# Made by server-setup.sh. Keep a copy of SECRET_KEY in a password manager: a restored
# backup needs the same one. The database passwords cannot be changed by editing this file.
SECRET_KEY=$(random)
DB_OWNER_PASSWORD=$(random)
DB_APP_PASSWORD=$(random)

TMS_BASE_URL=https://d2fx6o52qv8n2b.cloudfront.net
TMS_API_KEY=

# true opens /api/eval for the evaluators.
EVAL_ENABLED=false

# none, sarvam, groq or clef. Only the chosen one needs a key.
LLM_PROVIDER=none
SARVAM_API_KEY=
GROQ_API_KEY=
CLOUDFLARE_ACCOUNT_ID=
CLOUDFLARE_API_TOKEN=

# Without a bot nobody is offered Telegram: see docs/deploy.md.
TELEGRAM_BOT_TOKEN=

# Without all four of them nobody is offered WhatsApp: see docs/deploy.md.
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_WHATSAPP_NUMBER=
TWILIO_JOIN_WORDS=

# What customers wrote, their names and addresses are deleted after so many quiet days.
KEEP_CUSTOMER_DATA_DAYS=90

# false for a server that belongs to a shop: see docs/adopt.md.
DEMO=true
# true lets scripted customers answer some deliveries of the demo. They are labelled as simulated.
SIMULATE_CUSTOMERS=false
SETTINGS
  )
  echo "setup: made $1"
}

if [ "${1:-}" = settings ]; then
  write_settings "${2:?name the settings file}"
  exit 0
fi

stop() {
  echo "setup: $1" >&2
  exit 1
}

# One function, so that bash has read the whole script before a command could eat its input.
main() {
  [ "$(id -u)" = 0 ] || stop "run it with sudo"
  # shellcheck source=/dev/null
  . /etc/os-release
  [ "$ID $VERSION_ID" = "ubuntu 24.04" ] || stop "this script is for Ubuntu 24.04"

  echo "setup: updates"
  export DEBIAN_FRONTEND=noninteractive
  apt-get -q update
  apt-get -qy -o Dpkg::Options::=--force-confold upgrade
  apt-get -qy install ca-certificates curl unattended-upgrades

  echo "setup: Docker"
  install -d -m 0755 /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  cat > /etc/apt/sources.list.d/docker.sources << SOURCE
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $VERSION_CODENAME
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
SOURCE
  apt-get -q update
  apt-get -qy install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

  echo "setup: swap"
  if [ ! -e /swapfile ]; then
    fallocate -l 2G /swapfile.new
    chmod 600 /swapfile.new
    mkswap /swapfile.new > /dev/null
    mv /swapfile.new /swapfile
  fi
  grep -qx "/swapfile" <<< "$(swapon --show=NAME --noheadings)" || swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab

  echo "setup: automatic security updates"
  cat > /etc/apt/apt.conf.d/20auto-upgrades << 'APT'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT

  echo "setup: SSH with a key only"
  login=${SUDO_USER:-root}
  keys=$(getent passwd "$login" | cut -d: -f6)/.ssh/authorized_keys
  # Without a key in place this would lock everyone out.
  [ -s "$keys" ] || stop "$login has no SSH key in $keys, so password login stays on"
  # The first file wins, and cloud images bring their own 50-cloud-init.conf.
  cat > /etc/ssh/sshd_config.d/00-secondknock.conf << 'SSH'
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
SSH
  mkdir -p /run/sshd
  sshd -t
  systemctl try-reload-or-restart ssh

  echo "setup: folders, settings and the nightly backup"
  install -d -m 0755 /opt/secondknock/releases
  write_settings /etc/secondknock/settings
  cat > /etc/systemd/system/secondknock-backup.service << 'UNIT'
[Unit]
Description=Copy the SecondKnock database
ConditionPathExists=/opt/secondknock/current

[Service]
Type=oneshot
ExecStart=/opt/secondknock/current/deploy/backup.sh
UNIT
  cat > /etc/systemd/system/secondknock-backup.timer << 'UNIT'
[Unit]
Description=Copy the SecondKnock database every night

[Timer]
OnCalendar=*-*-* 03:00:00 Asia/Kolkata
Persistent=true

[Install]
WantedBy=timers.target
UNIT
  systemctl daemon-reload
  systemctl enable --now secondknock-backup.timer

  echo "setup: done. Next: sudo nano /etc/secondknock/settings"
  if [ -e /var/run/reboot-required ]; then echo "setup: an update needs a restart: sudo reboot"; fi
}
main < /dev/null
