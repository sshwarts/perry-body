#!/bin/bash
# perry-body base setup: passwordless sudo, key-only SSH, headless boot, name, apt preview.
# Run on the Orin as root:  sudo bash 01-base.sh
set -euo pipefail
U=${BODY_USER:-$(id -nu 1000)}   # the robot's login user; override with BODY_USER=name
echo "$U ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/90-perry
chmod 440 /etc/sudoers.d/90-perry
visudo -cf /etc/sudoers.d/90-perry

# Key-only SSH. 00- sorts first, and sshd takes the first value it reads.
printf 'PasswordAuthentication no\nKbdInteractiveAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/00-perry.conf
sshd -t && systemctl reload ssh

# No desktop (undo: systemctl set-default graphical.target)
systemctl set-default multi-user.target

# Unused servers that fail at boot
systemctl disable --now isc-dhcp-server isc-dhcp-server6 dnsmasq 2>/dev/null || true
systemctl reset-failed

# Stay on JetPack 7.2.1: hold NVIDIA's board packages
dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 'nvidia-l4t-*' | awk '$1 ~ /i$/{print $2}' | xargs -r apt-mark hold >/dev/null
apt-get update -qq
echo "--- would upgrade:"
apt-get -s dist-upgrade | grep -E '^Inst' | wc -l
echo "--- nvidia/cuda/kernel items in that list:"
apt-get -s dist-upgrade | grep -E '^(Inst|Remv)' | grep -iE 'nvidia|cuda|tegra|linux-|tensorrt|^Remv' | cut -c1-120 || true
apt-mark showhold | wc -l
