#!/usr/bin/env python3
"""JUNGLE FURY - generates every PNG (4bpp indexed, index 0 = transparent).
Sprites are rendered with a tiny shaded-primitive rasterizer (capsules, ellipses, polygons)."""
from PIL import Image, ImageDraw
import math, os, random, sys

OUT = os.path.abspath(sys.argv[1]) if (len(sys.argv) > 1 and __name__ == "__main__") else os.path.dirname(os.path.abspath(__file__))
RNG = random.Random(7)

def pal3(colors):
    c = [(0, 0, 0)] + [(r * 32, g * 32, b * 32) for r, g, b in colors]
    c += [(0, 0, 0)] * (16 - len(c))
    return [v for rgb in c for v in rgb]

# ---- palettes (3 bit per channel) ----
# ENV: 1-3 sky bands, 4/5 far mountain light/dark, 6/7 foliage mid/dark, 8 grass bright, 9/10 dirt light/dark,
#      11/12 rock light/dark, 13 water, 14 foam/white, 15 outline
ENV0 = [(1,3,6),(2,5,7),(5,7,7),(3,5,6),(2,4,5),(1,4,2),(0,2,1),(3,6,1),(6,4,2),(3,2,1),(5,5,5),(3,3,3),(1,3,7),(7,7,7),(0,1,1)]
# PLY: 1-3 skin hl/base/shadow, 4/5 red, 6-8 pants, 9 boots, 10/11 gun, 12 gold, 13 white, 14 outline, 15 cyan
PLY  = [(7,6,4),(7,5,3),(5,3,2),(7,2,2),(4,1,1),(3,4,7),(2,3,6),(1,1,4),(1,1,2),(5,5,5),(2,2,3),(7,6,1),(7,7,7),(0,0,1),(3,6,7)]
# ENM: 1-3 skin, 4-6 uniform, 7 helmet, 8 boots, 9-11 metal, 12 red, 13 white, 14 outline, 15 orange
ENM0 = [(7,6,3),(7,5,3),(5,3,2),(4,4,3),(3,3,2),(2,2,1),(2,2,3),(1,1,1),(5,5,5),(3,3,3),(2,2,2),(7,1,1),(7,7,7),(0,0,0),(7,4,1)]

def P(c): return pal3(c)
def save(im, name): im.save(os.path.join(OUT, name), bits=4)

# ---------------- software rasterizer ----------------
LIGHT = (-0.45, -0.65, 0.62)
_l = math.sqrt(sum(v * v for v in LIGHT)); LIGHT = tuple(v / _l for v in LIGHT)

class Cv:
    def __init__(s, w, h):
        s.w, s.h = w, h; s.p = [[0] * w for _ in range(h)]
    def put(s, x, y, c):
        if 0 <= x < s.w and 0 <= y < s.h: s.p[y][x] = c
    def shade(s, x, y, nx, ny, ramp):
        z = math.sqrt(max(0.0, 1 - nx * nx - ny * ny))
        lum = nx * LIGHT[0] + ny * LIGHT[1] + z * LIGHT[2]
        s.put(x, y, ramp[0] if lum > 0.72 else ramp[1] if lum > 0.28 else ramp[2])
    def capsule(s, a, b, ra, rb, ramp):
        ax, ay = a; bx, by = b
        dx, dy = bx - ax, by - ay; L2 = dx * dx + dy * dy or 1e-9
        r = max(ra, rb)
        for y in range(int(min(ay, by) - r - 1), int(max(ay, by) + r + 2)):
            for x in range(int(min(ax, bx) - r - 1), int(max(ax, bx) + r + 2)):
                px, py = x + 0.5, y + 0.5
                t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
                cx, cy = ax + dx * t, ay + dy * t
                rr = ra + (rb - ra) * t
                d = math.hypot(px - cx, py - cy)
                if d <= rr: s.shade(x, y, (px - cx) / rr, (py - cy) / rr, ramp)
    def ellipse(s, cx, cy, rx, ry, ramp):
        for y in range(int(cy - ry - 1), int(cy + ry + 2)):
            for x in range(int(cx - rx - 1), int(cx + rx + 2)):
                nx, ny = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
                if nx * nx + ny * ny <= 1: s.shade(x, y, nx, ny, ramp)
    def poly(s, pts, ramp):
        m = Image.new("L", (s.w, s.h), 0); ImageDraw.Draw(m).polygon(pts, fill=255); q = m.load()
        def inside(x, y): return 0 <= x < s.w and 0 <= y < s.h and q[x, y]
        for y in range(s.h):
            for x in range(s.w):
                if not q[x, y]: continue
                if not inside(x - 1, y) or not inside(x, y - 1): s.put(x, y, ramp[0])
                elif not inside(x + 1, y) or not inside(x, y + 1): s.put(x, y, ramp[2])
                else: s.put(x, y, ramp[1])
    def rect(s, x0, y0, x1, y1, c):
        for y in range(int(y0), int(y1) + 1):
            for x in range(int(x0), int(x1) + 1): s.put(x, y, c)
    def blit_to(s, im, ox, oy):
        px = im.load()
        for y in range(s.h):
            for x in range(s.w):
                if s.p[y][x] and 0 <= ox + x < im.width and 0 <= oy + y < im.height: px[ox + x, oy + y] = s.p[y][x]
    def outline(s, color):
        todo = []
        for y in range(s.h):
            for x in range(s.w):
                if s.p[y][x]: continue
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < s.w and 0 <= ny < s.h and s.p[ny][nx] not in (0, color): todo.append((x, y)); break
        for x, y in todo: s.p[y][x] = color

def ik(hip, foot, l1=6.8, l2=6.8, side=1):
    hx, hy = hip; fx, fy = foot
    dx, dy = fx - hx, fy - hy; d = min(math.hypot(dx, dy), l1 + l2 - 0.05) or 0.01
    ux, uy = dx / d, dy / d
    a = (l1 * l1 - l2 * l2 + d * d) / (2 * d); h = math.sqrt(max(0.0, l1 * l1 - a * a))
    px, py = -uy * side, ux * side
    if px < 0: px, py = -px, -py
    return (hx + ux * a + px * h, hy + uy * a + py * h)

SK = (1, 2, 3)
PLAYER = dict(skin=SK, arm=SK, torso=SK, pants=(6, 7, 8), pants_back=(7, 8, 8), boots=(9, 9, 9), head=(4, 4, 5), gun=(10, 10, 11),
              belt=12, buckle=13, eye=14, tail=True)
ENEMY = dict(skin=SK, arm=(4, 5, 6), torso=(4, 5, 6), pants=(5, 6, 6), pants_back=(6, 6, 6), boots=(8, 8, 8), head=(9, 7, 7), gun=(9, 10, 11),
             belt=6, buckle=9, eye=14, tail=False)

def figure(cv, col, mode, phase=0.0, aim=0.0, bob=0.0, blink=False):
    if mode in ("prone", "crawl"):
        w = (1.0 if int(phase * 2 / math.pi) % 2 else -1.0) if mode == "crawl" else 0.0
        cv.capsule((2, 27 + w * 0.6), (9, 27), 2.0, 2.4, col["pants"]); cv.capsule((7, 26), (15, 26.5), 2.8, 3.0, col["torso"])
        cv.ellipse(1.5, 28 + w * 0.6, 2.4, 1.6, col["boots"])
        cv.rect(8, 28, 9, 29, col["belt"])
        cv.ellipse(18.5, 25.5 - (w < 0) * 0.6, 3.2, 3.1, col["skin"]); cv.rect(16, 23, 21, 24, col["head"][1])
        if col["tail"]: cv.capsule((16, 24), (12, 24.5), 0.8, 0.8, col["head"])
        cv.put(20, 25, col["eye"])
        cv.capsule((15, 27.5), (23.5, 27.2), 1.3, 1.1, col["gun"])
        return
    if mode == "dead":
        k = int(phase)
        if k >= 2:
            cv.capsule((14, 28), (22, 28.5), 2.0, 2.0, col["pants"]); cv.ellipse(22.5, 28.5, 2.2, 1.6, col["boots"])
            cv.capsule((6, 27.5), (14, 28), 2.8, 2.6, col["torso"]); cv.ellipse(4, 28, 3, 2.7, col["skin"])
            cv.capsule((5, 29), (10, 29.5), 1.1, 1.1, col["arm"]); return
        if k == 1:
            cv.capsule((13, 23), (20, 27), 2.1, 2.1, col["pants"]); cv.ellipse(21, 28, 2.4, 1.7, col["boots"])
            cv.capsule((7, 15), (13, 23), 3.0, 3.4, col["torso"]); cv.ellipse(5.5, 12.5, 3.1, 3.2, col["skin"])
            cv.capsule((8, 14), (3, 9), 1.2, 1.2, col["arm"]); return
        mode, aim, bob = "stand", 150, 0
    if mode == "ball":
        t = Cv(24, 24)
        t.capsule((12, 15), (15, 10.5), 2.3, 2.3, col["pants"]); t.capsule((15, 10.5), (11, 12.5), 2.0, 2.0, col["pants_back"])
        t.ellipse(10.5, 13, 2.5, 1.7, col["boots"]); t.capsule((12, 14), (12, 8), 3.4, 3.2, col["torso"])
        t.ellipse(14, 7.5, 3.0, 3.0, col["skin"]); t.rect(11, 5, 17, 6, col["head"][1])
        t.capsule((9.5, 10), (14, 13), 1.3, 1.3, col["arm"])
        im = Image.new("P", (24, 24), 0); t.blit_to(im, 0, 0)
        im = im.rotate(-phase * 180 / math.pi, resample=Image.NEAREST, center=(12, 12))
        px = im.load()
        for y in range(24):
            for x in range(24):
                if px[x, y]: cv.put(x, y + 4, px[x, y])
        return
    lean = 0.0; hip = (12.0, 18.0 + bob * 0.5); legs = []
    def gait(stride, lift):
        out = []
        for k, back in ((0, 0), (math.pi, 1)):
            s_, c_ = math.sin(phase + k), math.cos(phase + k)
            out.append(((12 + stride * s_, 30.0 - lift * max(0.0, c_)), back))
        out.sort(key=lambda L: -L[1]); return out
    if mode == "stand":   legs = [((9.5, 30.0), 1), ((15.0, 30.0), 0)]
    elif mode == "run":   lean = 1.2; legs = gait(6.5, 5.5)
    elif mode == "walk":  lean = 0.5; legs = gait(4.2, 3.2)
    elif mode == "skid":  lean = -1.8; hip = (11.0, 18.5); legs = [((6.5, 29.5), 1), ((16.5, 30.0), 0)]
    elif mode == "land":  lean = 1.4; hip = (12.0, 22.5); legs = [((7.5, 30.0), 1), ((17.0, 30.0), 0)]
    elif mode == "fall":  hip = (12.0, 17.5); legs = [((9.0, 27.5), 1), ((15.5, 26.0), 0)]; aim = 35 if aim == 0 else aim
    sh = (hip[0] + lean, hip[1] - 7.5 + bob * 0.5)
    ca, sa = math.cos(math.radians(aim)), -math.sin(math.radians(aim))
    for foot, back in legs:
        if not back: continue
        kn = ik(hip, foot); cv.capsule(hip, kn, 2.6, 2.1, col["pants_back"]); cv.capsule(kn, foot, 2.1, 1.7, col["pants_back"])
        cv.ellipse(foot[0] + 1, foot[1] - 0.5, 2.8, 1.7, col["boots"])
    grip = (sh[0] + ca * 6.0, sh[1] + sa * 6.0 + 0.5)
    cv.capsule((sh[0] - 1, sh[1] + 1), (grip[0], grip[1]), 1.5, 1.4, col["arm"] if col["arm"] != SK else (3, 3, 3))
    cv.capsule(hip, sh, 3.4, 3.9, col["torso"])
    cv.rect(hip[0] - 3.5, hip[1] - 1.2, hip[0] + 3.5, hip[1] + 0.2, col["belt"]); cv.put(int(hip[0]), int(hip[1] - 1), col["buckle"])
    hx, hy = sh[0] + 0.6, sh[1] - 4.6
    cv.ellipse(hx, hy, 3.3, 3.5, col["skin"])
    if col["tail"]:
        cv.rect(hx - 3.2, hy - 2.4, hx + 3.2, hy - 1.0, col["head"][1]); cv.put(int(hx - 3), int(hy - 2), col["head"][0])
        sway = math.sin(phase * 2) * 0.9 if mode in ("run", "walk") else (1.2 if mode == "skid" else 0.0)
        if mode == "fall": sway = -1.5
        cv.capsule((hx - 3, hy - 1.7), (hx - 7.5, hy - 0.7 + sway), 1.0, 0.7, col["head"])
        cv.capsule((hx - 3, hy - 1.2), (hx - 6.5, hy + 1.2 + sway), 0.9, 0.6, (5, 5, 5))
    else:
        cv.ellipse(hx - 0.2, hy - 1.3, 3.8, 2.7, col["head"]); cv.rect(hx - 3.5, hy - 0.6, hx + 3.8, hy - 0.2, col["head"][2])
    cv.put(int(hx + 1.8), int(hy - 0.1), col["skin"][1] if blink else col["eye"]); cv.put(int(hx + 3.0), int(hy + 1.0), col["skin"][2])
    for foot, back in legs:
        if back: continue
        kn = ik(hip, foot); cv.capsule(hip, kn, 2.7, 2.2, col["pants"]); cv.capsule(kn, foot, 2.2, 1.8, col["pants"])
        cv.ellipse(foot[0] + 1, foot[1] - 0.5, 2.9, 1.8, col["boots"])
    muz = (sh[0] + ca * 11.0, sh[1] + sa * 11.0 + 0.5)
    base = (sh[0] + ca * 1.5, sh[1] + sa * 1.5 + 0.8)
    cv.capsule(base, muz, 1.5, 1.2, col["gun"])
    cv.capsule((sh[0] + ca * 8.5, sh[1] + sa * 8.5 + 0.5), muz, 0.9, 0.9, (11, 11, 11))
    elbow = (sh[0] + ca * 3, sh[1] + sa * 3 + 2.0)
    cv.capsule((sh[0], sh[1] + 0.5), elbow, 1.7, 1.5, col["arm"]); cv.capsule(elbow, grip, 1.5, 1.4, col["arm"])
    cv.ellipse(grip[0], grip[1], 1.4, 1.4, col["skin"])

def make_player():
    im = Image.new("P", (144, 416), 0); im.putpalette(P(PLY))
    def cell(f, r, **kw):
        cv = Cv(24, 32); figure(cv, PLAYER, **kw); cv.outline(14); cv.blit_to(im, f * 24, r * 32)
    for f in range(6):
        ph = 2 * math.pi * f / 6
        bob = 0.8 if math.cos(2 * ph) > 0.3 else 0.0
        breath = (0.0, 0.0, 0.5, 0.9, 0.5, 0.0)[f]
        cell(f, 0, mode="stand", aim=0, bob=breath, blink=(f == 4))
        cell(f, 1, mode="run", phase=ph, aim=0, bob=bob)
        cell(f, 2, mode="stand", aim=90, bob=breath)
        cell(f, 3, mode="run", phase=ph, aim=45, bob=bob)
        cell(f, 4, mode="run", phase=ph, aim=-45, bob=bob)
        cell(f, 5, mode="prone")
        cell(f, 6, mode="ball", phase=(f % 4) * math.pi / 2 + 0.2)
        cell(f, 7, mode="dead", phase=min(f, 5))
        cell(f, 8, mode="walk", phase=ph, aim=0, bob=0.0)
        cell(f, 9, mode="skid", aim=0)
        cell(f, 10, mode="land", aim=0)
        cell(f, 11, mode="fall", aim=0)
        cell(f, 12, mode="crawl", phase=ph)
    save(im, "c_player.png")

def make_enemy():
    im = Image.new("P", (144, 64), 0); im.putpalette(P(ENM0))
    for f in range(6):
        ph = 2 * math.pi * f / 6
        bob = 0.8 if math.cos(2 * ph) > 0.3 else 0.0
        cv = Cv(24, 32); figure(cv, ENEMY, "run", ph, 0, bob); cv.outline(14); cv.blit_to(im, f * 24, 0)
        cv = Cv(24, 32); figure(cv, ENEMY, "stand", 0, 0, bob=(0.0, 0.5, 0.9)[f % 3] if f < 3 else 0.0)
        if f >= 3:
            cv.ellipse(22.5, 9.5, 2.3, 2.3, (1, 15, 12)); cv.put(22, 9, 13)
        cv.outline(14); cv.blit_to(im, f * 24, 32)
    save(im, "c_enemy.png")

METAL = (9, 10, 11); REDG = (15, 12, 11)
def make_turret():
    im = Image.new("P", (80, 16), 0); im.putpalette(P(ENM0))
    for f, ang in enumerate((180, 135, 90, 225, 270)):
        cv = Cv(16, 16)
        cv.poly([(1, 15), (3, 11), (12, 11), (14, 15)], (9, 10, 11)); cv.rect(5, 12, 10, 13, 11)
        a = math.radians(ang)
        ex, ey = 8 + 7.5 * math.cos(a), 8 - 7.5 * math.sin(a)
        cv.capsule((8, 8), (ex, ey), 1.9, 1.6, (10, 11, 11)); cv.put(int(ex), int(ey), 12)
        cv.ellipse(8, 8, 5.2, 4.8, METAL); cv.ellipse(8, 8, 2.2, 2.2, (12, 12, 11)); cv.put(7, 7, 13)
        cv.outline(14); cv.blit_to(im, f * 16, 0)
    save(im, "c_turret.png")

F5 = {"S": ["###", "#..", "###", "..#", "###"], "R": ["##.", "#.#", "##.", "#.#", "#.#"],
      "L": ["#..", "#..", "#..", "#..", "###"], "B": ["##.", "#.#", "##.", "#.#", "##."],
      "W": ["#.#", "#.#", "#.#", "###", "#.#"]}
def make_capsule():
    im = Image.new("P", (80, 32), 0); im.putpalette(P(ENM0))
    for row in range(2):
        for f, ch in enumerate("SRLBW"):
            cv = Cv(16, 16)
            ramp = (1, 15, 12) if ch == "W" else ((13, 15, 12) if row else REDG)
            cv.capsule((3, 8), (12, 8), 5.0, 5.0, ramp)
            cv.rect(0, 6, 1, 9, 10); cv.rect(14, 6, 15, 9, 10); cv.rect(7, 2, 8, 3, 9)
            for y, rr in enumerate(F5[ch]):
                for x, c in enumerate(rr):
                    if c == "#": cv.put(6 + x, 5 + y, 11 if ch == "W" else 13)
            cv.put(4, 5, 13); cv.put(5, 4, 13)
            if row: cv.put(11, 5, 13); cv.put(12, 6, 13)
            cv.outline(14); cv.blit_to(im, f * 16, row * 16)
    save(im, "c_capsule.png")

def make_flyer():
    im = Image.new("P", (48, 16), 0); im.putpalette(P(ENM0))
    for f in range(2):
        cv = Cv(24, 16)
        wy = 1.5 if f == 0 else 13.5
        cv.poly([(8, 8), (15, 8), (18, wy), (11, wy)], (10, 10, 11))
        cv.ellipse(11, 8.5, 8.5, 3.6, METAL); cv.capsule((15, 8.5), (22, 9), 2.0, 1.2, (10, 11, 11))
        cv.ellipse(13, 6.5, 3.0, 2.2, (13, 9, 10)); cv.rect(4, 11, 7, 12, 15); cv.put(3, 11, 1)
        cv.poly([(3, 7), (7, 7), (5, wy + (3.5 if f == 0 else -3.5)), (1, wy + (3.5 if f == 0 else -3.5))], (9, 11, 11))
        cv.outline(14); cv.blit_to(im, f * 24, 0)
    save(im, "c_flyer.png")

def brick_wall(cv, x0, y0, x1, y1, dark=False):
    cv.rect(x0, y0, x1, y1, 11)
    for ry, y in enumerate(range(y0, y1 + 1, 6)):
        off = 4 if ry % 2 else 0
        for x in range(x0 - off, x1 + 1, 8):
            bx0, bx1 = max(x0, x + 1), min(x1, x + 7)
            if bx1 < bx0: continue
            by1 = min(y1, y + 4)
            cv.rect(bx0, y, bx1, by1, 10 if not dark else 11)
            cv.rect(bx0, y, bx1, y, 9 if not dark else 10)
            cv.rect(bx0, by1, bx1, by1, 11)

def make_boss1():
    im = Image.new("P", (96, 64), 0); im.putpalette(P(ENM0))
    for f in range(3):
        cv = Cv(32, 64)
        brick_wall(cv, 2, 10, 31, 63, dark=(f == 2))
        cv.rect(0, 0, 31, 9, 9); cv.rect(0, 8, 31, 9, 11)
        for x in range(0, 32, 8): cv.rect(x + 4, 0, x + 7, 3, 0)
        for x in range(0, 32, 8): cv.rect(x, 4, x + 3, 4, 10)
        for y0 in (16, 48):
            cv.capsule((10, y0 + 3), (1, y0 + 3), 3.4, 3.0, (9, 10, 11)); cv.ellipse(10, y0 + 3, 3.6, 3.6, METAL)
            cv.put(1, y0 + 3, 12 if f < 2 else 11); cv.put(2, y0 + 3, 15 if f < 2 else 11)
        for rx, ry in ((4, 13), (29, 13), (4, 60), (29, 60)): cv.put(rx, ry, 13)
        cx, cy = 19.5, 36.5
        if f == 0:
            cv.ellipse(cx, cy, 11, 11, (9, 10, 11)); cv.ellipse(cx, cy, 8.5, 8.5, (10, 11, 11))
            cv.ellipse(cx, cy, 7, 7, REDG); cv.ellipse(cx, cy, 4.5, 4.5, (1, 15, 12)); cv.ellipse(cx, cy, 2, 2, (13, 13, 1))
        elif f == 1:
            cv.ellipse(cx, cy, 11, 11, (13, 9, 10)); cv.ellipse(cx, cy, 8, 8, (13, 13, 9)); cv.ellipse(cx, cy, 5, 5, (13, 13, 13))
        else:
            cv.ellipse(cx, cy, 11, 11, (10, 11, 11)); cv.ellipse(cx, cy, 6, 6, (11, 11, 11))
            for a, b in (((4, 12), (14, 30)), ((28, 40), (20, 62)), ((10, 50), (26, 56))): cv.capsule(a, b, 0.6, 0.6, (14, 14, 14))
            for x, y in ((8, 20), (24, 30), (16, 56)): cv.ellipse(x, y, 3.2, 2.6, (9, 10, 11))
        cv.outline(14); cv.blit_to(im, f * 32, 0)
    save(im, "c_boss.png")

def make_boss2():
    im = Image.new("P", (96, 64), 0); im.putpalette(P(ENM0))
    for f in range(3):
        cv = Cv(32, 64)
        mp = METAL if f < 2 else (10, 11, 11)
        for lx in (9, 23):
            cv.capsule((lx, 42), (lx + (1 if lx > 16 else -1), 56), 3.2, 2.8, mp)
            cv.poly([(lx - 6, 63), (lx - 5, 56), (lx + 5, 56), (lx + 6, 63)], (10, 11, 11)); cv.rect(lx - 5, 58, lx + 5, 58, 9)
        cv.poly([(3, 14), (29, 14), (31, 42), (1, 42)], mp)
        cv.rect(4, 30, 28, 30, 11); cv.rect(4, 36, 28, 36, 11); cv.rect(16, 15, 16, 41, 11)
        cv.ellipse(5, 17, 5.5, 4.5, METAL); cv.ellipse(27, 17, 5.5, 4.5, METAL)
        cv.ellipse(16, 9, 9.5, 8.0, mp)
        cv.rect(9, 6, 23, 10, 11)
        cv.rect(10, 7, 22, 9, 13 if f == 1 else 12); cv.rect(10, 7, 13, 7, 13)
        cv.capsule((6, 27), (0.5, 27), 3.4, 2.8, (10, 11, 11)); cv.put(1, 27, 12 if f < 2 else 11); cv.put(2, 27, 15 if f < 2 else 11)
        for rx, ry in ((7, 20), (25, 20), (7, 39), (25, 39)): cv.put(rx, ry, 13)
        cx, cy = 21, 30
        if f == 0:
            cv.ellipse(cx, cy, 6.5, 6.5, (10, 11, 11)); cv.ellipse(cx, cy, 4.8, 4.8, REDG); cv.ellipse(cx, cy, 2.5, 2.5, (1, 15, 12))
        elif f == 1:
            cv.ellipse(cx, cy, 6.5, 6.5, (13, 9, 10)); cv.ellipse(cx, cy, 4.5, 4.5, (13, 13, 13))
        else:
            cv.ellipse(cx, cy, 6.5, 6.5, (11, 11, 11))
            cv.capsule((6, 16), (22, 40), 0.6, 0.6, (14, 14, 14)); cv.capsule((26, 20), (14, 52), 0.6, 0.6, (14, 14, 14))
        cv.outline(14); cv.blit_to(im, f * 32, 0)
    save(im, "c_boss2.png")

def make_boom():
    im = Image.new("P", (96, 16), 0); im.putpalette(P(ENM0))
    spec = ((3, 0.6), (6, 0.8), (8, 1.0), (8, 0.9), (7, 0.7), (6, 0.5))
    rng = random.Random(3)
    for f, (R, heat) in enumerate(spec):
        cv = Cv(16, 16)
        for y in range(16):
            for x in range(16):
                dx, dy = x + 0.5 - 8, y + 0.5 - 8
                ang = math.atan2(dy, dx); rr = math.hypot(dx, dy)
                edge = R * (0.82 + 0.18 * math.sin(ang * 5 + f * 1.7)) + rng.uniform(-0.5, 0.5)
                if rr > edge: continue
                u = rr / max(edge, 0.1) + (1 - heat) * 0.6
                c = 13 if u < 0.25 else 1 if u < 0.45 else 15 if u < 0.7 else 12 if u < 0.9 else 11
                if heat < 0.55: c = 9 if (x + y + f) % 3 else 10
                cv.put(x, y, c)
        cv.blit_to(im, f * 16, 0)
    save(im, "c_boom.png")

def make_bullets():
    im = Image.new("P", (24, 8), 0); im.putpalette(P(PLY)); cv = Cv(24, 8)
    cv.ellipse(4, 4, 2.6, 2.6, (13, 12, 12)); cv.put(3, 3, 13)
    cv.ellipse(12, 4, 2.8, 2.8, (12, 4, 5)); cv.put(11, 3, 13)
    cv.ellipse(20, 4, 3.0, 3.0, (13, 6, 7)); cv.ellipse(20, 4, 1.5, 1.5, (13, 13, 13))
    cv.blit_to(im, 0, 0); save(im, "c_pbul.png")
    im = Image.new("P", (8, 8), 0); im.putpalette(P(ENM0)); cv = Cv(8, 8)
    cv.ellipse(4, 4, 3, 3, (15, 12, 11)); cv.ellipse(4, 4, 1.4, 1.4, (13, 13, 13)); cv.blit_to(im, 0, 0); save(im, "c_ebul.png")

def make_roller():
    im = Image.new("P", (96, 16), 0); im.putpalette(P(ENM0))
    for f in range(6):
        t = Cv(16, 16)
        for a in range(6):
            ang = a * math.pi / 3
            t.poly([(8 + 5 * math.cos(ang - 0.28), 8 + 5 * math.sin(ang - 0.28)), (8 + 8.2 * math.cos(ang), 8 + 8.2 * math.sin(ang)), (8 + 5 * math.cos(ang + 0.28), 8 + 5 * math.sin(ang + 0.28))], (9, 10, 11))
        t.ellipse(8, 8, 6.3, 6.3, METAL); t.ellipse(8, 8, 2.6, 2.6, REDG); t.put(7, 7, 13)
        t.rect(4, 4, 4, 4, 13) if False else None
        tmp = Image.new("P", (16, 16), 0); t.blit_to(tmp, 0, 0)
        tmp = tmp.rotate(-f * 60, resample=Image.NEAREST, center=(8, 8))
        cv = Cv(16, 16); px = tmp.load()
        for y in range(16):
            for x in range(16): cv.p[y][x] = px[x, y]
        cv.outline(14); cv.blit_to(im, f * 16, 0)
    save(im, "c_roller.png")

def make_dust():
    im = Image.new("P", (32, 8), 0); im.putpalette(P(PLY)); cv = Cv(32, 8)
    for f, r in enumerate((1.7, 2.6, 3.2, 3.5)):
        ramp = (13, 10, 10) if f < 3 else (10, 11, 11)
        cv.ellipse(f * 8 + 4, 4.5, r, r * 0.85, ramp)
        if f >= 2:
            for x, y in ((1, 1), (6, 2), (2, 6), (5, 6)):
                if (x + y + f) % 2: cv.put(f * 8 + x, y, 0)
    cv.blit_to(im, 0, 0); save(im, "c_dust.png")

def make_boss3():       # gunship 48x32, frames: rotorA, rotorB, flash, dead
    im = Image.new("P", (192, 32), 0); im.putpalette(P(ENM0))
    for f in range(4):
        cv = Cv(48, 32)
        mp = (13, 9, 10) if f == 2 else ((10, 11, 11) if f == 3 else METAL)
        dk = (13, 9, 10) if f == 2 else (10, 11, 11)
        cv.capsule((14, 17), (1.5, 14.5), 3.4, 2.0, mp); cv.poly([(3, 16), (0, 8), (6, 9), (8, 15)], dk)
        cv.ellipse(27, 18, 17.5, 8.5, mp); cv.rect(14, 19, 40, 19, 11)
        cv.ellipse(38, 16.5, 7.0, 5.5, (13, 9, 10) if f != 3 else (11, 11, 11)); cv.put(35, 14, 13)
        cv.rect(26, 7, 27, 10, 11)
        if f in (0, 2, 3): cv.capsule((5, 5.5), (47, 5.5), 1.0, 1.0, (10, 10, 11))
        else: cv.capsule((13, 5.5), (40, 5.5), 1.2, 1.2, (10, 10, 11)); cv.put(8, 5, 11); cv.put(44, 6, 11)
        cv.capsule((21, 25), (31, 29.5), 2.6, 2.2, (10, 11, 11)); cv.put(32, 29, 12 if f < 2 else 11)
        cv.capsule((13, 30), (42, 30), 0.9, 0.9, (10, 11, 11)); cv.rect(18, 26, 18, 30, 11); cv.rect(36, 26, 36, 30, 11)
        cv.ellipse(9, 17, 2.0, 2.0, (1, 15, 12) if f < 3 else (11, 11, 11))
        for x in (20, 25, 30): cv.put(x, 15, 12 if f < 2 else 11)
        if f == 3:
            for x, y in ((18, 14), (30, 12), (40, 20), (12, 22)): cv.ellipse(x, y, 2.5, 2.0, (15, 12, 11))
        cv.outline(14); cv.blit_to(im, f * 48, 0)
    save(im, "c_boss3.png")

def make_boss4():       # alien core 32x64, frames: normal, flash, dead
    im = Image.new("P", (96, 64), 0); im.putpalette(P(ENM0))
    for f in range(3):
        cv = Cv(32, 64)
        body = (13, 9, 10) if f == 1 else ((10, 11, 11) if f == 2 else (9, 10, 11))
        for a, b in (((7, 40), (1, 58)), ((25, 44), (31, 60)), ((12, 50), (8, 63)), ((20, 50), (24, 63))):
            cv.capsule(a, b, 3.2, 1.4, body)
        cv.poly([(5, 14), (9, 0), (14, 12)], (10, 11, 11)); cv.poly([(13, 12), (16, 0), (19, 12)], (10, 11, 11)); cv.poly([(18, 12), (23, 0), (27, 14)], (10, 11, 11))
        cv.ellipse(16, 36, 14.5, 25, body)
        for y in (24, 46, 56): cv.rect(4, y, 28, y, 11)
        for x, y in ((6, 20), (26, 20), (5, 48), (27, 48)): cv.ellipse(x, y, 2.0, 2.0, (10, 11, 11)); cv.put(x - 1, y - 1, 13)
        cx, cy = 16, 33
        if f == 0:
            cv.ellipse(cx, cy, 10, 10.5, (13, 13, 9)); cv.ellipse(cx, cy, 6.5, 8.5, REDG); cv.ellipse(cx, cy, 2.4, 5.5, (14, 14, 14)); cv.put(12, 29, 13); cv.put(13, 29, 13)
        elif f == 1:
            cv.ellipse(cx, cy, 10, 10.5, (13, 13, 13)); cv.ellipse(cx, cy, 6.5, 8.5, (13, 9, 10)); cv.ellipse(cx, cy, 2.4, 5.5, (13, 13, 13))
        else:
            cv.ellipse(cx, cy, 10, 10.5, (11, 11, 11)); cv.capsule((8, 33), (24, 33), 0.8, 0.8, (14, 14, 14))
            for a, b in (((6, 18), (14, 30)), ((26, 40), (18, 58)), ((10, 52), (24, 56))): cv.capsule(a, b, 0.6, 0.6, (14, 14, 14))
        cv.outline(14); cv.blit_to(im, f * 32, 0)
    save(im, "c_boss4.png")

def anim_water(f):
    a = Cv(8, 8); b = Cv(8, 8)
    a.rect(0, 0, 7, 7, 13)
    for x in range(8):
        if (x + 2 * f) % 8 < 3: a.put(x, 0, 14)
        if (x + 2 * f + 4) % 8 < 3: a.put(x, 1, 14)
    a.put((2 + f) % 8, 3, 3); a.put((6 - f) % 8, 4, 3); a.put((4 + 2 * f) % 8, 6, 3)
    b.rect(0, 0, 7, 7, 13)
    for x, y, c in (((1 + 2 * f) % 8, 2, 3), ((5 + f) % 8, 5, 14), ((6 - f) % 8, 1, 3), ((2 + 3 * f) % 8, 6, 14), ((4 - f) % 8, 3, 3)): b.put(x, y, c)
    return [a, b]

def anim_canopy(f):
    dx = (0, 1, 0, -1)[f]
    can = Cv(24, 16)
    can.ellipse(12, 9, 11.5, 6.5, (8, 6, 7)); can.ellipse(7 + dx * 0.5, 6, 6.5, 4.5, (8, 6, 7)); can.ellipse(17 + dx * 0.5, 6, 6.5, 4.5, (8, 6, 7))
    can.ellipse(12 + dx, 5, 5.5, 3.5, (8, 8, 6))
    for x, y in ((6 + dx, 8), (16 + dx, 9), (11 - dx, 11)): can.put(x, y, 8)
    can.outline(15)
    out = []
    for ry in (0, 8):
        for rx in (0, 8, 16):
            cv = Cv(8, 8)
            for y in range(8):
                for x in range(8): cv.p[y][x] = can.p[ry + y][rx + x]
            out.append(cv)
    return out

def anim_grass(f):
    out = []
    for v in range(2):
        c = Cv(8, 8)
        c.rect(0, 1, 7, 3, 8); c.rect(0, 4, 7, 4, 6); c.rect(0, 5, 7, 7, 9)
        for x in range(8):
            h = (x * 5 + v * 3 + f) % 4
            if h < 2: c.put(x, 0, 8)
            if h == 0: c.put(x, 1, 7)
            if (x + v + f) % 3 == 0: c.put(x, 4, 7)
        c.rect(0, 5, 7, 5, 10)
        px_noise(c, 5, 10, (6, 8), seed=100 + v); px_noise(c, 2, 11, (6, 8), seed=200 + v)
        out.append(c)
    return out

def make_anim():
    tl = []
    for f in range(4): tl += anim_water(f)
    for f in range(4): tl += anim_canopy(f)
    for f in range(4): tl += anim_grass(f)
    sheet = Image.new("P", (8 * len(tl), 8), 0); sheet.putpalette(P(ENV0))
    for i, t in enumerate(tl): t.blit_to(sheet, 8 * i, 0)
    save(sheet, "c_anim.png"); print("anim tiles:", len(tl))

# ---------------- tileset ----------------
TILE_NAMES = ["BLANK", "GRASS_A", "GRASS_B", "DIRT_A", "DIRT_B", "DIRT_C", "ROCK", "WTOP", "WATER", "PTOP", "PBOT", "TRUNK",
              "CAN_TL", "CAN_TM", "CAN_TR", "CAN_BL", "CAN_BM", "CAN_BR", "SKY0", "SKY1", "SKY2", "DITH01", "DITH12",
              "CLOUD_TL", "CLOUD_TM", "CLOUD_TR", "CLOUD_BL", "CLOUD_BM", "CLOUD_BR", "FAR_FILL_A", "FAR_FILL_B"] + \
             ["FAR_TOP_%d" % i for i in range(24)] + ["NEAR_FILL_A", "NEAR_FILL_B", "NEAR_FILL_C"] + ["NEAR_TOP_%d" % i for i in range(16)]
tiles = []
def tile(fn):
    cv = Cv(8, 8); fn(cv); tiles.append(cv)
def px_noise(cv, n, col, rows=(0, 8), seed=None):
    r = random.Random(seed) if seed is not None else RNG
    for _ in range(n): cv.put(r.randrange(8), r.randrange(rows[0], rows[1]), col)

def make_tiles():
    tile(lambda c: None)                                                       # BLANK
    for v in range(2):                                                         # GRASS_A/B
        def grass(c, v=v):
            c.rect(0, 1, 7, 3, 8); c.rect(0, 4, 7, 4, 6); c.rect(0, 5, 7, 7, 9)
            for x in range(8):
                h = (x * 5 + v * 3) % 4
                if h < 2: c.put(x, 0, 8)
                if h == 0: c.put(x, 1, 7)
                if (x + v) % 3 == 0: c.put(x, 4, 7)
            c.rect(0, 5, 7, 5, 10)
            px_noise(c, 5, 10, (6, 8), seed=100 + v); px_noise(c, 2, 11, (6, 8), seed=200 + v)
            if v: c.put(2, 2, 7); c.put(5, 3, 7)
        tile(grass)
    for v in range(3):                                                         # DIRT A/B/C
        def dirt(c, v=v):
            c.rect(0, 0, 7, 7, 9); px_noise(c, 8, 10, seed=10 + v)
            if v == 0: c.rect(1, 2, 2, 3, 10); c.put(5, 6, 11)
            if v == 1: c.capsule((0, 4), (6, 6), 0.7, 0.7, (10, 10, 10)); c.put(6, 1, 11)
            if v == 2: c.ellipse(5, 4, 1.6, 1.4, (11, 11, 12)); c.put(1, 6, 11)
        tile(dirt)
    def rock(c):                                                               # ROCK
        c.rect(0, 0, 7, 7, 12)
        c.rect(0, 0, 3, 3, 11); c.rect(4, 0, 7, 3, 11); c.rect(0, 4, 7, 7, 11)
        for x0, y0, x1, y1 in ((0, 0, 3, 3), (4, 0, 7, 3), (0, 4, 7, 7)):
            c.rect(x0, y0, x1, y0, 14 if False else 11); c.rect(x0, y1, x1, y1, 12); c.rect(x1, y0, x1, y1, 12)
        c.put(1, 1, 11); c.put(5, 2, 11); c.put(3, 6, 11)
    tile(rock)
    def wtop(c):                                                               # WTOP
        c.rect(0, 0, 7, 7, 13)
        for x in range(8): c.put(x, 0, 14 if x % 4 < 2 else 13); c.put(x, 1, 14 if x % 4 in (2, 3) else 13)
        c.put(2, 3, 3); c.put(6, 4, 3); c.put(4, 6, 3)
    tile(wtop)
    def water(c):                                                              # WATER
        c.rect(0, 0, 7, 7, 13); c.put(1, 2, 3); c.put(5, 5, 14); c.put(6, 1, 3); c.put(2, 6, 14); c.put(4, 3, 3)
    tile(water)
    def ptop(c):                                                               # PTOP
        c.rect(0, 1, 7, 2, 8); c.rect(0, 3, 7, 3, 6)
        for x in (0, 2, 5, 7): c.put(x, 0, 8)
        c.rect(0, 4, 7, 7, 12); c.rect(0, 4, 7, 4, 11)
        c.rect(0, 6, 7, 6, 11); c.rect(3, 4, 3, 6, 11); c.rect(6, 6, 6, 7, 11); c.rect(0, 7, 7, 7, 12)
        c.put(1, 5, 11); c.put(5, 5, 11)
    tile(ptop)
    def pbot(c):                                                               # PBOT
        c.rect(0, 0, 7, 4, 12); c.rect(0, 0, 7, 0, 11); c.rect(4, 0, 4, 4, 11); c.rect(0, 4, 7, 4, 15)
        for x, y in ((1, 5), (1, 6), (5, 5), (6, 5), (6, 6), (6, 7)): c.put(x, y, 7)
    tile(pbot)
    def trunk(c):                                                              # TRUNK
        c.rect(2, 0, 5, 7, 10); c.rect(2, 0, 2, 7, 9); c.rect(5, 0, 5, 7, 15)
        c.put(3, 2, 9); c.put(4, 5, 15); c.put(3, 6, 9)
    tile(trunk)
    can = Cv(24, 16)
    can.ellipse(12, 9, 11.5, 6.5, (8, 6, 7)); can.ellipse(7, 6, 6.5, 4.5, (8, 6, 7)); can.ellipse(17, 6, 6.5, 4.5, (8, 6, 7))
    can.ellipse(12, 5, 5.5, 3.5, (8, 8, 6))
    can.outline(15)
    for ry in (0, 8):                                                          # CAN_*
        for rx in (0, 8, 16):
            cv = Cv(8, 8)
            for y in range(8):
                for x in range(8): cv.p[y][x] = can.p[ry + y][rx + x]
            tiles.append(cv)
    for b, col in enumerate((1, 2, 3)):                                        # SKY0..2
        tile(lambda c, col=col: c.rect(0, 0, 7, 7, col))
    for a, b in ((1, 2), (2, 3)):                                              # DITH
        def dith(c, a=a, b=b):
            for y in range(8):
                for x in range(8): c.put(x, y, b if (x + y) % 2 == 0 and y > 2 else a if y < 5 else b)
        tile(dith)
    cl = Cv(24, 16)
    cl.ellipse(8, 10, 7.5, 4.5, (14, 14, 3)); cl.ellipse(15, 8, 8.5, 5.5, (14, 14, 3)); cl.ellipse(12, 11, 11, 3.5, (14, 3, 3))
    for ry in (0, 8):                                                          # CLOUD_*
        for rx in (0, 8, 16):
            cv = Cv(8, 8)
            for y in range(8):
                for x in range(8):
                    v = cl.p[ry + y][rx + x]; cv.p[y][x] = v if v else 1
            tiles.append(cv)
    for v in range(2):                                                         # FAR_FILL_A/B
        def far(c, v=v):
            c.rect(0, 0, 7, 7, 5)
            for i in range(8):
                c.put((i * 3 + v * 2) % 8, i, 4); c.put((i * 3 + v * 2 + 1) % 8, i, 4)
            px_noise(c, 3, 4, seed=300 + v)
        tile(far)
    sky = (1, 2, 3)
    for b in range(3):                                                         # FAR_TOP bands x 8
        for k in range(8):
            def ft(c, b=b, k=k):
                c.rect(0, 0, 7, 7, 5)
                if k: c.rect(0, 0, 7, k - 1, sky[b])
                if k < 7: c.put(1, k, 4); c.put(2, k + 1 if k + 1 < 8 else k, 4); c.put(6, k, 4)
                for i in range(k + 1, 8):
                    c.put((i * 3) % 8, i, 4)
            tile(ft)
    for v in range(3):                                                         # NEAR_FILL A/B/C
        def nf(c, v=v):
            c.rect(0, 0, 7, 7, 6); px_noise(c, 10, 7, seed=400 + v); px_noise(c, 4, 8, seed=500 + v)
        tile(nf)
    for k in range(8):                                                         # NEAR_TOP k x 2 variants
        for v in range(2):
            def nt(c, k=k, v=v):
                c.rect(0, 0, 7, 7, 6)
                r = random.Random(600 + k * 2 + v)
                for x in range(8):
                    top = k + (1 if r.random() < 0.5 else 0) - (1 if r.random() < 0.35 and k > 0 else 0)
                    top = max(0, min(7, top))
                    for y in range(0, top): c.put(x, y, 5)
                    c.put(x, top, 8 if r.random() < 0.6 else 6)
                px_noise(c, 5, 7, (k, 8), seed=700 + k * 2 + v)
            tile(nt)
    assert len(tiles) == len(TILE_NAMES), (len(tiles), len(TILE_NAMES))
    sheet = Image.new("P", (8 * len(tiles), 8), 0); sheet.putpalette(P(ENV0))
    for i, t in enumerate(tiles): t.blit_to(sheet, 8 * i, 0)
    save(sheet, "c_tiles.png")
    print("tiles:", len(tiles))

# ---------------- logo ----------------
G = {"J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
     "U": ["#...#"] * 6 + [".###."],
     "N": ["#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"],
     "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".###."],
     "L": ["#...."] * 6 + ["#####"],
     "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
     "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
     "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
     "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."], " ": ["....."] * 7}
def make_logo():
    S = 4; W, H = 256, 40
    mask = [[0] * W for _ in range(H)]; x = 4
    for ch in "JUNGLE FURY":
        if ch == " ": x += 12; continue
        for gy, row in enumerate(G[ch]):
            for gx, c in enumerate(row):
                if c == "#":
                    for yy in range(S):
                        for xx in range(S):
                            px, py = x + gx * S + xx, 4 + gy * S + yy
                            if 0 <= px < W - 4 and 0 <= py < H - 4: mask[py][px] = 1
        x += 5 * S + 4
    cv = Cv(W, H)
    for y in range(H):
        for x in range(W):
            if mask[y][x]:
                ty = y - 4
                c = 12 if ty < 9 else (4 if ty < 21 else 5)
                if ty % 8 == 1: c = 13 if c == 12 else c
                if not mask[y][x - 1] or not mask[y - 1][x]: c = 13
                elif not mask[y][x + 1] or not mask[y + 1][x]: c = 5 if c != 5 else 11
                cv.p[y][x] = c
    for y in range(H):
        for x in range(W):
            if cv.p[y][x] == 0:
                near = any(0 <= x + dx < W and 0 <= y + dy < H and mask[y + dy][x + dx] for dx in (-2, -1, 0, 1, 2) for dy in (-2, -1, 0, 1, 2))
                if near: cv.p[y][x] = 14
    for y in range(H - 1, 2, -1):
        for x in range(W - 3, 2, -1):
            if cv.p[y][x] == 0 and cv.p[y - 3][x - 3] in (12, 4, 5, 13): cv.p[y][x] = 11
    im = Image.new("P", (W, H), 0); im.putpalette(P(PLY)); cv.blit_to(im, 0, 0); save(im, "c_logo.png")

if __name__ == "__main__":
    make_player(); make_enemy(); make_turret(); make_capsule(); make_flyer()
    make_boss1(); make_boss2(); make_boss3(); make_boss4(); make_boom(); make_bullets(); make_roller(); make_dust(); make_anim(); make_tiles(); make_logo()
    if os.environ.get("PREVIEW"):
        names = ["c_capsule.png", "c_flyer.png", "c_boss.png", "c_boss2.png", "c_boss3.png", "c_boss4.png", "c_roller.png", "c_dust.png", "c_boom.png", "c_anim.png", "c_logo.png"]
        ims = [Image.open(os.path.join(OUT, n)).convert("RGBA") for n in names]
        W = max(i.width for i in ims); H = sum(i.height + 4 for i in ims)
        prev = Image.new("RGBA", (W, H), (70, 90, 120, 255)); y = 0
        for i in ims: prev.paste(i, (0, y), i); y += i.height + 4
        prev = prev.resize((W * 3, H * 3), Image.NEAREST); prev.save("/tmp/preview4.png")
