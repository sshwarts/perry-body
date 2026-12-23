#!/usr/bin/env python3
"""Rough depth picture from one side-by-side stereo shot, before real calibration.
usage: depthpic.py look.jpg out.jpg
Rows are lined up from matched features; depth uses the X-mark numbers of 2026-12-22."""
import sys, cv2, numpy as np
F_B, OFF = 563*0.06, 20.0           # px*m, px (full-res), good near the centre only
im = cv2.imread(sys.argv[1]); h, w = im.shape[:2]; w //= 2
L, R = im[:, :w], im[:, w:]
gl, gr = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in (L, R))
sift = cv2.SIFT_create(6000)
kl, dl = sift.detectAndCompute(gl, None); kr, dr = sift.detectAndCompute(gr, None)
good = [m for m, n in cv2.BFMatcher().knnMatch(dl, dr, k=2) if m.distance < .7*n.distance]
p = np.float64([kl[m.queryIdx].pt for m in good]); q = np.float64([kr[m.trainIdx].pt for m in good])
d = p[:, 0]-q[:, 0]; v = q[:, 1]-p[:, 1]
k = (d > 0) & (d < 200) & (abs(v-13.5) < 15); p, q, d, v = p[k], q[k], d[k], v[k]
def basis(x, y):
    x = (x-w/2)/w; y = (y-h/2)/w
    return np.stack([np.ones_like(x), x, y, x*x, x*y, y*y, x**3, x*x*y, x*y*y, y**3], -1)
# vertical offset as a smooth function of position in the RIGHT eye, with outlier rejection
k = np.ones(len(v), bool)
for _ in range(8):
    c = np.linalg.lstsq(basis(q[k, 0], q[k, 1]), v[k], rcond=None)[0]
    r = v-basis(q[:, 0], q[:, 1])@c; k = abs(r) < max(1.0, 2.5*np.median(abs(r[k])))
print("matches", len(v), "kept", k.sum(), "row error px (median, 95%)",
      np.median(abs(r[k])).round(2), np.percentile(abs(r[k]), 95).round(2))
X, Y = np.meshgrid(np.arange(w, dtype=np.float64), np.arange(h, dtype=np.float64))
V = (basis(X, Y)@c)
Rw = cv2.remap(R, X.astype('f4'), (Y+V).astype('f4'), cv2.INTER_LINEAR)
s = .5
a, b = (cv2.cvtColor(cv2.resize(i, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for i in (L, Rw))
n, bs = 96, 7
def pad(i): return cv2.copyMakeBorder(i, 0, 0, n, 0, cv2.BORDER_CONSTANT)
sg = cv2.StereoSGBM_create(0, n, bs, 8*bs*bs, 32*bs*bs, 1, 31, 8, 120, 2, cv2.STEREO_SGBM_MODE_HH)
D = sg.compute(pad(a), pad(b))[:, n:].astype('f4')/16/s
ok = D > OFF+4
Z = np.where(ok, F_B/np.maximum(D-OFF, 1), np.nan)
near, far = .6, 2.2
t = np.clip((1/np.nan_to_num(Z, nan=far)-1/far)/(1/near-1/far), 0, 1)
col = cv2.applyColorMap((t*255).astype('u1'), cv2.COLORMAP_TURBO); col[~ok] = (40, 40, 40)
H, W = a.shape
bar = np.full((70, W*2, 3), 20, 'u1'); g = np.linspace(0, 1, 800)
bar[10:32, W-400:W+400] = cv2.applyColorMap((g[None]*255).astype('u1'), cv2.COLORMAP_TURBO)
for z in (2.2, 1.5, 1.2, 1.0, .8, .7, .6):
    x = int(W-400+800*(1/z-1/far)/(1/near-1/far))
    cv2.putText(bar, f"{z*100:.0f}", (x-15, 56), 0, .55, (255,)*3, 1, cv2.LINE_AA)
cv2.putText(bar, "far", (W-460, 28), 0, .6, (255,)*3, 1, cv2.LINE_AA)
cv2.putText(bar, "near (cm)", (W+412, 28), 0, .6, (255,)*3, 1, cv2.LINE_AA)
cv2.imwrite(sys.argv[2], np.vstack([np.hstack([cv2.resize(L, (W, H)), col]), bar]))
print("filled %.0f%%" % (100*ok.mean()))
for name, x, y in (("board", 1014, 420), ("Xleft", 911, 358), ("Xright", 1122, 355)):
    p_ = Z[int(y*s)-8:int(y*s)+9, int(x*s)-8:int(x*s)+9]; print(name, np.nanmedian(p_).round(2) if np.isfinite(p_).any() else None)
