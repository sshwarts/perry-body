#!/usr/bin/env python3
"""makemap.py house.yaml outdir: turn a floor plan into the two maps Nav2 wants.
map.pgm      walls and furniture
keepout.pgm  no-go zones, grown by the robot's radius, because Nav2 only keeps
             the robot's CENTRE out of them"""
import math, os, sys
import cv2, numpy as np, yaml

def build(plan):
    r = plan['resolution']; w, h = (int(round(v / r)) for v in plan['size'])
    px = lambda b, g=0.0: (max(0, math.floor((min(b[0], b[2]) - g) / r + 1e-6)), max(0, math.floor((min(b[1], b[3]) - g) / r + 1e-6)),
                           min(w, math.ceil((max(b[0], b[2]) + g) / r - 1e-6)), min(h, math.ceil((max(b[1], b[3]) + g) / r - 1e-6)))
    def fill(img, box, v, g=0.0):
        x1, y1, x2, y2 = px(box, g); img[y1:y2, x1:x2] = v
    m = np.zeros((h, w), bool); k = np.zeros((h, w), bool); z = np.zeros((h, w), bool)
    for b in plan['walls']: fill(m, b, True, 0.05)
    for x1, y1, x2, y2 in plan['doors']:            # cut across the wall, not into its ends
        fill(m, [x1, y1 - .05, x2, y2 + .05] if y1 == y2 else [x1 - .05, y1, x2 + .05, y2], False)
    for b in plan['furniture']: fill(m, b, True)
    for b in plan['keepout']: fill(z, b, True); fill(k, b, True, plan['robot_radius'])
    return m, k, z                                  # row 0 is y = 0

if __name__ == '__main__':
    plan = yaml.safe_load(open(sys.argv[1])); out = sys.argv[2]; os.makedirs(out, exist_ok=True)
    m, k, _ = build(plan)
    for name, a in (('map', m), ('keepout', k)):
        cv2.imwrite(f'{out}/{name}.pgm', np.where(np.flipud(a), 0, 254).astype(np.uint8))
        yaml.safe_dump(dict(image=f'{name}.pgm', mode='trinary', resolution=plan['resolution'], origin=[0.0, 0.0, 0.0],
                            negate=0, occupied_thresh=0.65, free_thresh=0.25), open(f'{out}/{name}.yaml', 'w'))
