#!/bin/bash
# perry-body: Ubuntu updates (NVIDIA board packages stay held), then ROS 2 Jazzy + Nav2.
# Run detached:  sudo systemd-run --unit=perry-setup bash "$PWD/02-update-ros.sh"
# Progress:      tail ~/setup.log      Result: last line is SETUP_OK or SETUP_FAILED
U=${BODY_USER:-$(id -nu 1000)}; UHOME=$(getent passwd "$U" | cut -d: -f6)   # override with BODY_USER=name
exec > "$UHOME/setup.log" 2>&1
set -Eeuo pipefail
trap 'echo SETUP_FAILED line $LINENO' ERR
export DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=l
APT="apt-get -y -o Dpkg::Options::=--force-confold -o DPkg::Lock::Timeout=600"

# upgrade, not dist-upgrade: never removes a package
$APT update
$APT upgrade --with-new-pkgs

# ROS 2 apt source (official ros2-apt-source package)
$APT install curl software-properties-common locales
locale-gen en_US.UTF-8
add-apt-repository -y universe
V=$(curl -fsSL https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -oP '"tag_name":\s*"\K[^"]+')
T=$(mktemp -d)
curl -fsSL -o "$T/ros2.deb" "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${V}/ros2-apt-source_${V}.noble_all.deb"
dpkg -i "$T/ros2.deb"
$APT update
$APT install ros-jazzy-ros-base ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
  ros-jazzy-slam-toolbox ros-jazzy-sllidar-ros2 ros-jazzy-foxglove-bridge ros-dev-tools \
  || $APT install ros-jazzy-ros-base ros-jazzy-navigation2 ros-jazzy-nav2-bringup \
  ros-jazzy-slam-toolbox ros-jazzy-foxglove-bridge ros-dev-tools
usermod -aG dialout "$U"
grep -q jazzy "$UHOME/.bashrc" || echo 'source /opt/ros/jazzy/setup.bash' >> "$UHOME/.bashrc"
echo SETUP_OK
