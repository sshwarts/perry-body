#!/bin/bash
# run.sh [floorplan.yaml] [goal ...]: start the simulator, drive the test route, stop everything.
# Runs in its own ROS domain, on this machine only, so its drive commands can never reach a real base.
cd "$(dirname "$0")"; P=${1:-house.yaml}; shift; O=${OUT:-/tmp/perry-sim}
source /opt/ros/jazzy/setup.bash
export ROS_DOMAIN_ID=${DOMAIN:-77} ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
mkdir -p "$O"; python3 makemap.py "$P" "$O" || exit 1
stop(){ kill -INT -$L 2>/dev/null; for i in 1 2 3 4 5 6 7 8; do pgrep -g $L >/dev/null || return; sleep 1; done; kill -KILL -$L 2>/dev/null; }
trap stop EXIT
for try in 1 2 3; do
  setsid ros2 launch ./sim.launch.py maps:="$O" > "$O/launch.log" 2>&1 & L=$!
  timeout -k 5 ${LIMIT:-600} python3 drive.py "$P" "$O" "$@"; rc=$?
  [ $rc = 3 ] || exit $rc
  stop; echo "restarting Nav2"
done
exit 3
