"""Find the same points in both eyes. usage: python3 xmeasure.py img.jpg name:x,y[,half] ...  (full-res left-eye pixels)"""
import sys, cv2, numpy as np
im = cv2.imread(sys.argv[1], 0); W = im.shape[1] // 2
L, R = im[:, :W], im[:, W:]
for a in sys.argv[2:]:
    n, p = a.split(':'); v = [int(q) for q in p.split(',')]; x, y = v[:2]; h = v[2] if len(v) > 2 else 28
    t = L[y - h:y + h + 1, x - h:x + h + 1]
    x0, y0 = max(0, x - h - 160), max(0, y - h - 40)
    s = R[y0:y + h + 41, x0:x + h + 61]
    r = cv2.matchTemplate(s, t, cv2.TM_CCOEFF_NORMED); _, sc, _, (mx, my) = cv2.minMaxLoc(r)
    def sub(a, b, c): d = a - 2 * b + c; return 0 if d == 0 else (a - c) / (2 * d)
    fx = sub(r[my, mx - 1], r[my, mx], r[my, mx + 1]) if 0 < mx < r.shape[1] - 1 else 0
    fy = sub(r[my - 1, mx], r[my, mx], r[my + 1, mx]) if 0 < my < r.shape[0] - 1 else 0
    rx, ry = x0 + mx + fx + h, y0 + my + fy + h
    print(f'{n:9s} L=({x},{y}) R=({rx:.1f},{ry:.1f}) shift={x - rx:.1f} down={ry - y:.1f} match={sc:.2f}')
