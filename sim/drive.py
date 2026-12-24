#!/usr/bin/env python3
"""drive.py house.yaml outdir: drive the test route and mark the homework.
The simulator lets the robot pass through walls, so crashes are checked here,
from the path actually driven, not from what Nav2 says about itself."""
import json, math, os, sys, threading, time
import cv2, numpy as np, rclpy, yaml
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped, Twist
from lifecycle_msgs.srv import GetState
from nav2_simple_commander.robot_navigator import BasicNavigator, TaskResult
from rclpy.executors import SingleThreadedExecutor
from rclpy.node import Node
from rclpy.time import Time
from std_srvs.srv import SetBool
from tf2_ros import Buffer, TransformListener
from makemap import build

plan = yaml.safe_load(open(sys.argv[1])); out = sys.argv[2]
R, RES, P = plan['robot_radius'], plan['resolution'], plan['places']
walls, _, zone = build(plan)
# distance in metres from each cell to the nearest wall / no-go cell
dist = lambda a: cv2.distanceTransform((~a).astype(np.uint8), cv2.DIST_L2, 5) * RES
dwall, dzone = dist(walls), dist(zone)
def at(d, x, y):
    r, c = int(y / RES), int(x / RES)
    return float(d[r, c]) if 0 <= r < d.shape[0] and 0 <= c < d.shape[1] else 0.0

class Watcher(Node):
    def __init__(s):
        super().__init__('perry_watcher'); s.track = []; s.cmd = []
        s.buf = Buffer(); s.tl = TransformListener(s.buf, s)
        s.create_timer(0.05, s.tick)
        s.create_subscription(Twist, 'cmd_vel', lambda m: s.cmd.append((time.monotonic(), m.linear.x, m.angular.z)), 50)
    def tick(s):
        try: t = s.buf.lookup_transform('map', 'base_link', Time()).transform
        except Exception: return
        s.track.append((time.monotonic(), t.translation.x, t.translation.y, 2 * math.atan2(t.rotation.z, t.rotation.w)))

def pose(name, cls=PoseStamped):
    x, y, d = P[name]; p = cls(); p.header.frame_id = 'map'
    q = p.pose if cls is PoseStamped else p.pose.pose
    q.position.x, q.position.y = float(x), float(y)
    q.orientation.z, q.orientation.w = math.sin(math.radians(d) / 2), math.cos(math.radians(d) / 2)
    return p

rclpy.init(); w = Watcher(); ex = SingleThreadedExecutor(); ex.add_node(w); threading.Thread(target=ex.spin, daemon=True).start()
nav = BasicNavigator()
pub = nav.create_publisher(PoseWithCovarianceStamped, 'initialpose', 1)
t0 = time.monotonic()
while not w.track and time.monotonic() - t0 < 35: pub.publish(pose('start', PoseWithCovarianceStamped)); time.sleep(1)
# Nav2 sometimes loses a message while starting and then waits for it forever, so
# don't wait forever with it: exit 3 tells run.sh to start again.
state = nav.create_client(GetState, '/bt_navigator/get_state')
def active():
    if not state.wait_for_service(1): return False
    f = state.call_async(GetState.Request()); rclpy.spin_until_future_complete(nav, f, timeout_sec=2)
    return f.done() and f.result().current_state.label == 'active'
while not (w.track and active()):
    if time.monotonic() - t0 > 40: print('Nav2 stuck while starting', flush=True); os._exit(3)
    time.sleep(0.5)
time.sleep(3)
print('up after %.0f s' % (time.monotonic() - t0), flush=True)

def plan_xy(a, b):              # a=None: from wherever I am
    p = nav.getPath(pose(a or b), pose(b), use_start=a is not None)
    return [(q.pose.position.x, q.pose.position.y) for q in p.poses] if p else None
length = lambda xy: sum(math.dist(a, b) for a, b in zip(xy, xy[1:]))
def zone_filter(on):
    c = nav.create_client(SetBool, '/global_costmap/keepout_filter/toggle_filter'); c.wait_for_service(10)
    f = c.call_async(SetBool.Request(data=on)); rclpy.spin_until_future_complete(nav, f, timeout_sec=10)
    nav.clearGlobalCostmap(); time.sleep(3)      # without the clear, the old no-go cells linger and 'off' looks like 'on'
    return f.result().success

res = {'plans': {}, 'legs': []}
zone_filter(False); off = plan_xy('bedroom', 'kitchen')
zone_filter(True); on = plan_xy('bedroom', 'kitchen')
for k, xy in (('zone_off', off), ('zone_on', on)):
    res['plans'][k] = xy and {'metres': round(length(xy), 2), 'closest_to_zone_centre_line': round(min(at(dzone, *q) for q in xy), 2)}
print(json.dumps(res['plans']), flush=True)

for goal in sys.argv[3:] or ['bedroom', 'kitchen', 'utility', 'pond', 'dock']:
    n, c, t = len(w.track), len(w.cmd), time.monotonic()
    # Ask first. Left to itself Nav2 spins and shuffles for 20 s before giving up on a bad goal.
    ok = bool(plan_xy(None, goal)); timed_out = False; rec = 0
    if ok: nav.goToPose(pose(goal))
    while ok and not nav.isTaskComplete():
        fb = nav.getFeedback(); rec = max(rec, fb.number_of_recoveries if fb else 0)
        if time.monotonic() - t > 150: timed_out = True; nav.cancelTask(); break
    r = 'refused' if not ok else 'TIMED OUT' if timed_out else {TaskResult.SUCCEEDED: 'arrived', TaskResult.FAILED: 'failed', TaskResult.CANCELED: 'cancelled'}.get(nav.getResult(), '?')
    secs = time.monotonic() - t; time.sleep(1)
    tr, cm = w.track[n:], w.cmd[c:]; x, y, a = tr[-1][1:]; gx, gy, gd = P[goal]
    vs = [(q[0], math.dist(p[1:3], q[1:3]) / (q[0] - p[0])) for p, q in zip(tr[::10], tr[10::10])]
    leg = dict(goal=goal, result=r, seconds=round(secs, 1), metres=round(length([q[1:3] for q in tr]), 2), recoveries=rec,
               miss_cm=round(100 * math.dist((x, y), (gx, gy)), 1), miss_deg=round(abs((math.degrees(a) - gd + 180) % 360 - 180), 1),
               wall_gap_cm=round(100 * (min(at(dwall, *q[1:3]) for q in tr) - R), 1),
               zone_gap_cm=round(100 * (min(at(dzone, *q[1:3]) for q in tr) - R), 1),
               top_speed=round(max([v for _, v in vs] or [0]), 2),
               commanded_metres=round(sum(abs(p[1]) * min(q[0] - p[0], 1) for p, q in zip(cm, cm[1:])), 2))
    res['legs'].append(leg); print(json.dumps(leg), flush=True)

S = 100; H, W = walls.shape                       # picture: 100 px per metre
img = np.full((H, W, 3), 255, np.uint8); img[zone] = (190, 190, 255); img[walls] = (60, 60, 60)
img = cv2.resize(np.flipud(img), (int(W * RES * S), int(H * RES * S)), interpolation=cv2.INTER_NEAREST)
px = lambda x, y: (int(x * S), int((H * RES - y) * S))
if off: cv2.polylines(img, [np.array([px(*q) for q in off])], False, (150, 150, 230), 2, cv2.LINE_AA)
pts = [px(*q[1:3]) for q in w.track]
cv2.polylines(img, [np.array(pts)], False, (200, 110, 20), 4, cv2.LINE_AA)
for name, (x, y, d) in P.items():
    cv2.circle(img, px(x, y), 9, (40, 40, 200) if name == 'pond' else (40, 150, 40), -1, cv2.LINE_AA)
    cv2.putText(img, name, (px(x, y)[0] + 13, px(x, y)[1] - 9), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 2, cv2.LINE_AA)
cv2.circle(img, pts[-1], int(R * S), (200, 110, 20), 2, cv2.LINE_AA)
cv2.imwrite(f'{out}/route.png', img); json.dump(res, open(f'{out}/result.json', 'w'), indent=1)
L = res['legs']; bad = [l['goal'] for l in L if l['result'] != ('refused' if l['goal'] == 'pond' else 'arrived') or l['recoveries'] or l['wall_gap_cm'] < 0 or l['zone_gap_cm'] < 0]
print('PASS' if not bad else 'FAIL: ' + ', '.join(bad), flush=True); os._exit(bool(bad))
