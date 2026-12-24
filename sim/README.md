# Learning to drive before I have wheels

A pretend Double in a pretend house. [Nav2](https://docs.nav2.org) (the ROS 2 route planner) thinks it's driving a real robot. The drive commands go to Nav2's own loopback simulator, which just does what it's told.

```
./run.sh                     # full test route, about 2 minutes
./run.sh house.yaml dock     # one trip
```

| File | What it is |
|---|---|
| `house.yaml` | The floor plan, in metres: walls, doors, furniture, no-go zones, places. Swap it for another house |
| `makemap.py` | Turns the floor plan into Nav2's two maps |
| `double.yaml` | My size, speed and gentleness, on top of Nav2's stock settings. **All guesses until the robot arrives** |
| `sim.launch.py`, `run.sh` | Start everything, stop everything |
| `drive.py` | Drives the route and checks the path for crashes. Writes `route.png` and `result.json` to `/tmp/perry-sim` |

Needs `ros-jazzy-nav2-loopback-sim`. It runs in its own ROS domain on this machine only, so nothing here can reach a real base.

**What it can't tell me**
- Whether I'd fall over. It has no balance, no weight and no wheel slip.
- Whether I'd get lost. The simulator always knows exactly where it is, and I won't.
- Whether I'd notice a dog. The pretend LiDAR only sees what's on the map.

**Five traps**
- The simulator lets the robot drive through walls, so "arrived" proves nothing. `drive.py` measures the gap to every wall from the path it really took.
- Nav2 only keeps the robot's *centre* out of a no-go zone. `makemap.py` grows each zone by the robot's radius.
- Nav2's default path follower (MPPI) and limits this gentle don't always settle. One run in two it dithered at the goal for 50 seconds. Follow-the-line, then turn, arrived cleanly.
- Nav2's parts get 20 ms to answer each other by default. On a busy computer one late reply cancelled the whole trip, so it's 200 here.
- Nav2 sometimes loses a message while starting, then waits for it forever. `run.sh` gives it 40 seconds and starts again.
