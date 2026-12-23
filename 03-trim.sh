#!/bin/bash
# perry-body: remove desktop apps nobody will use. Run after 02 has finished.
#   sudo bash 03-trim.sh          preview only
#   sudo bash 03-trim.sh --go     remove
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
PK=$(dpkg-query -W -f='${db:Status-Abbrev} ${Package}\n' 'libreoffice*' 'thunderbird*' 'rhythmbox*' \
  'gnome-mahjongg' 'gnome-mines' 'gnome-sudoku' 'aisleriot' 'transmission-*' 'shotwell*' 'cheese' \
  'remmina*' 'totem*' 'simple-scan' 'gnome-calendar' 'gnome-todo*' 2>/dev/null | awk '$1 ~ /i$/{print $2}' || true)
[ -n "$PK" ] || { echo "nothing to remove"; exit 0; }
PLAN=$(apt-get -s purge $PK | awk '/^(Purg|Remv)/{print $2}' | sort -u)
echo "$PLAN" | tr '\n' ' '; echo; echo "count: $(echo "$PLAN" | wc -l)"
# Refuse if it would take anything the robot needs
if echo "$PLAN" | grep -E '^(nvidia|cuda|libnv|ros-|docker|containerd|network-manager|openssh|linux-|bluez|wpasupplicant|pipewire|pulseaudio|gstreamer)'; then
  echo "ABORT: plan includes packages the robot needs"; exit 1
fi
[ "${1:-}" = "--go" ] || exit 0
apt-get -y purge $PK
apt-get clean
df -h / | tail -1
echo TRIM_OK
