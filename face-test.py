#!/usr/bin/env python3
"""Step through every face, save a contact sheet to /tmp/faces.png, then demo. Run as root."""
import socket, time, cv2, numpy as np
S = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
def cmd(c): S.sendto(c.encode(), ('127.0.0.1', 7700))
st = int(open('/sys/class/graphics/fb0/stride').read())
h = int(open('/sys/class/graphics/fb0/virtual_size').read().split(',')[1])
fb = np.memmap('/dev/fb0', np.uint8, 'r', shape=(h, st))
def grab(): return np.array(fb[:480, :3200]).reshape(480, 800, 4)[:, :, :3]
tiles = []
for c in ['smile', 'talk 5', 'listen', 'think', 'stuck', 'left', 'say Hi Scott, I like my new face', 'diag', 'neutral']:
    cmd(c); time.sleep(1.4); tiles.append(cv2.resize(grab(), (400, 240)))
cv2.imwrite('/tmp/faces.png', np.vstack([np.hstack(tiles[i:i + 3]) for i in (0, 3, 6)]))
cmd('smile')
