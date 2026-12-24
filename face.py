#!/usr/bin/env python3
"""Perry's mouth: draws straight to /dev/fb0 on the 800x480 HDMI screen. Run as root.

Commands are UDP text to 127.0.0.1:7700:
  smile | neutral | listen | think | stuck | left | right | off
  talk <seconds>      mouth moves, then returns to the last resting face
  level <0..1>        mouth opening from live speech loudness (overrides talk's own motion)
  say <text>          show words
  diag                live diagnostics
  light [oval]        screen white, as a lamp for the camera; oval = only what the head's cutout will show
"""
import fcntl, math, os, random, signal, socket, sys, time
import cv2
import numpy as np

W, H = 800, 480
BG, FG, DIM, RED = (0, 0, 0), (255, 214, 120), (110, 90, 55), (70, 70, 240)  # BGR
FONT = cv2.FONT_HERSHEY_DUPLEX
KDSETMODE, KD_TEXT, KD_GRAPHICS = 0x4B3A, 0, 1

stride = int(open('/sys/class/graphics/fb0/stride').read())
fb_h = int(open('/sys/class/graphics/fb0/virtual_size').read().split(',')[1])
fb = np.memmap('/dev/fb0', np.uint8, 'r+', shape=(fb_h, stride))
view = fb[:H, :W * 4].reshape(H, W, 4) if stride == W * 4 else None

def show(img):
    px = cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    if view is not None:
        view[:] = px
    else:
        fb[:H, :W * 4] = px.reshape(H, W * 4)

# target shapes: curve (+ smile), open (0..1), half-width, side shift
SHAPE = {'smile': (95, .0, 250, 0), 'neutral': (18, .0, 210, 0), 'listen': (40, .06, 170, 0),
         'talk': (45, .4, 200, 0), 'think': (6, .0, 120, 60), 'stuck': (-55, .0, 200, 0)}

def mouth(img, curve, opening, half, shift, wobble=0.0, t=0.0):
    x = np.linspace(-1, 1, 60)
    env = np.clip(1 - x ** 2, 0, 1)
    mid = H / 2 - curve * .45
    wave = wobble * np.sin(x * 14 + t * 6)
    top = mid + curve * env + wave - opening * 60 * env
    bot = mid + curve * env + wave + opening * 150 * env
    xs = W / 2 + shift + x * half
    up = np.stack([xs, top], 1); lo = np.stack([xs, bot], 1)
    if opening > .03:
        poly = np.concatenate([up, lo[::-1]]).astype(np.int32)
        cv2.fillPoly(img, [poly], (60, 45, 150), cv2.LINE_AA)
        cv2.polylines(img, [poly], True, FG, 16, cv2.LINE_AA)
    else:
        cv2.polylines(img, [up.astype(np.int32)], False, FG, 22, cv2.LINE_AA)

def text(img, s, y, scale, color=FG, thick=2, x=None):
    (w, _), _ = cv2.getTextSize(s, FONT, scale, thick)
    cv2.putText(img, s, ((W - w) // 2 if x is None else x, y), FONT, scale, color, thick, cv2.LINE_AA)

def words(img, s):
    lines, cur = [], ''
    for w in s.split():
        if len(cur) + len(w) > 20 and cur:
            lines.append(cur); cur = w
        else:
            cur = (cur + ' ' + w).strip()
    lines = (lines + [cur])[:4]
    y = H // 2 - (len(lines) - 1) * 45 + 20
    for i, l in enumerate(lines):
        text(img, l, y + i * 90, 1.9, thick=3)

def rd(p, d=''):
    try: return open(p).read().strip()
    except OSError: return d

def diag(img, cache={}):
    now = time.time()
    if now - cache.get('t', 0) > 1:
        mem = {l.split(':')[0]: int(l.split()[1]) for l in rd('/proc/meminfo').splitlines()}
        temps = [int(v) for i in range(12) if (v := rd(f'/sys/class/thermal/thermal_zone{i}/temp')).lstrip('-').isdigit()]
        up = int(float(rd('/proc/uptime').split()[0]))
        ip = os.popen("ip -br -4 a show wlP1p1s0 | awk '{print $3}' | cut -d/ -f1").read().strip()
        cache.update(t=now, rows=[
            ('host', os.uname().nodename), ('wifi', ip or 'DOWN'),
            ('load', rd('/proc/loadavg').split()[0] + f' / {os.cpu_count()} cores'),
            ('memory', f"{(mem['MemTotal'] - mem['MemAvailable']) / 1e6:.1f} of {mem['MemTotal'] / 1e6:.1f} GB"),
            ('hottest', f'{max(temps) / 1000:.0f} C' if temps else '?'),
            ('eyes', 'connected' if os.path.exists('/dev/video0') else 'MISSING'),
            ('up', f'{up // 3600}h {up % 3600 // 60:02d}m')])
    for i, (k, v) in enumerate(cache['rows']):
        text(img, k, 62 + i * 60, 1.2, DIM, 2, 50)
        text(img, v, 62 + i * 60, 1.2, RED if v in ('DOWN', 'MISSING') else FG, 2, 270)

def main():
    tty = os.open('/dev/tty1', os.O_RDWR)
    fcntl.ioctl(tty, KDSETMODE, KD_GRAPHICS)          # stop the console drawing over us
    def bye(*_):
        fcntl.ioctl(tty, KDSETMODE, KD_TEXT); sys.exit(0)
    signal.signal(signal.SIGTERM, bye); signal.signal(signal.SIGINT, bye)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.bind(('127.0.0.1', 7700)); s.setblocking(False)
    rest = state = 'smile'; arg = ''; until = 0; level = None; level_t = 0
    cur = np.array(SHAPE['neutral'], float); syl, syl_t = .3, 0
    while True:
        t = time.time()
        try:
            while True:
                cmd, _, a = s.recvfrom(600)[0].decode('utf-8', 'replace').strip().partition(' ')
                try:
                    if cmd == 'talk': state, until = 'talk', t + min(float(a or 3), 120)
                    elif cmd == 'level': level, level_t = min(max(float(a), 0), 1), t
                    elif cmd in SHAPE or cmd in ('say', 'diag', 'light', 'left', 'right', 'off'):
                        state, arg = cmd, a.encode('ascii', 'replace').decode()
                        if cmd in SHAPE: rest = cmd
                except ValueError: pass
        except BlockingIOError: pass
        live = level is not None and t - level_t < .4
        if state == 'talk' and t > until and not live: state = rest
        shape = 'talk' if live else state
        img = np.full((H, W, 3), BG, np.uint8)
        if state == 'say' and not live: words(img, arg)
        elif state == 'diag' and not live: diag(img)
        elif state == 'light' and not live:
            if arg == 'oval': cv2.ellipse(img, (W // 2, H // 2), (W // 2, H // 2), 0, 0, 360, (255, 255, 255), -1)
            else: img[:] = 255
        elif state in ('left', 'right') and not live:
            d = -1 if state == 'left' else 1
            for i in range(3):
                x = W // 2 + d * int((i - 1) * 150)
                on = int(t * 4) % 3 == i
                cv2.polylines(img, [np.array([[x - d * 45, 130], [x + d * 45, 240], [x - d * 45, 350]])], False, FG if on else DIM, 26, cv2.LINE_AA)
        elif state != 'off' or live:
            goal = np.array(SHAPE.get(shape, SHAPE['neutral']), float)
            if shape == 'talk':
                if t > syl_t: syl, syl_t = random.choice([.05, .25, .45, .7, .9]), t + random.uniform(.07, .16)
                goal[1] = level if live else syl
                goal[2] -= goal[1] * 50
            elif shape == 'listen': goal[1] += .04 * (1 + math.sin(t * 3))
            elif shape == 'smile': goal[0] += 6 * math.sin(t * 1.3)     # breathing, so it never looks frozen
            cur += (goal - cur) * (.45 if shape == 'talk' else .15)
            mouth(img, *cur, wobble=9 if shape == 'stuck' else 0, t=t)
            if shape == 'think':
                for i in range(3):
                    cv2.circle(img, (330 + i * 70, 390), 14, FG if int(t * 3) % 3 == i else DIM, -1, cv2.LINE_AA)
        show(img)
        time.sleep(max(0, 1 / 30 - (time.time() - t)))

main()
