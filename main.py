#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam — pure-stdlib square PNG generator.

Draws the cutest tiny robot buddy holding a cup of coffee, flat vector /
cozy indie-game style, with code-drawn shapes only (no PIL, no fonts,
no network, no randomness). Deterministic: same bytes every run.

Usage: python3 main.py  (VARIANT constant below selects the design)
Output: $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png)
"""
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- PNG core
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(bg) * (w * h)

    def blend(self, x, y, color, alpha):
        if x < 0 or y < 0 or x >= self.w or y >= self.h or alpha <= 0.0:
            return
        i = (y * self.w + x) * 3
        if alpha >= 1.0:
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]
        else:
            a = alpha
            self.px[i] = int(self.px[i] * (1 - a) + color[0] * a + 0.5)
            self.px[i + 1] = int(self.px[i + 1] * (1 - a) + color[1] * a + 0.5)
            self.px[i + 2] = int(self.px[i + 2] * (1 - a) + color[2] * a + 0.5)

    def disc(self, cx, cy, r, color, alpha=1.0):
        r0 = int(r) + 2
        x0 = max(0, int(cx) - r0)
        x1 = min(self.w - 1, int(cx) + r0)
        y0 = max(0, int(cy) - r0)
        y1 = min(self.h - 1, int(cy) + r0)
        for y in range(y0, y1 + 1):
            dy = y + 0.5 - cy
            for x in range(x0, x1 + 1):
                dx = x + 0.5 - cx
                d = (dx * dx + dy * dy) ** 0.5
                a = alpha * _edge(r - d)
                if a > 0.0:
                    self.blend(x, y, color, a)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        x0 = max(0, int(cx - rx) - 2)
        x1 = min(self.w - 1, int(cx + rx) + 2)
        y0 = max(0, int(cy - ry) - 2)
        y1 = min(self.h - 1, int(cy + ry) + 2)
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            for x in range(x0, x1 + 1):
                dx = (x + 0.5 - cx) / rx
                d = (dx * dx + dy * dy) ** 0.5
                a = alpha * _edge(1.0 - d)
                if a > 0.0:
                    self.blend(x, y, color, a)

    def rrect(self, x0, y0, x1, y1, r, color, alpha=1.0):
        ix0 = max(0, int(x0) - 2)
        ix1 = min(self.w - 1, int(x1) + 2)
        iy0 = max(0, int(y0) - 2)
        iy1 = min(self.h - 1, int(y1) + 2)
        for y in range(iy0, iy1 + 1):
            cy = y + 0.5
            for x in range(ix0, ix1 + 1):
                cx = x + 0.5
                qx = max(x0 + r - cx, 0.0, cx - (x1 - r))
                qy = max(y0 + r - cy, 0.0, cy - (y1 - r))
                d = (qx * qx + qy * qy) ** 0.5
                inside = (x0 <= cx <= x1 and y0 <= cy <= y1)
                a = alpha * (_edge(r - d) if inside else 0.0)
                if a > 0.0:
                    self.blend(x, y, color, a)

    def capsule(self, x0, y0, x1, y1, width, color, alpha=1.0):
        r = width / 2.0
        bx0 = max(0, int(min(x0, x1) - r) - 2)
        bx1 = min(self.w - 1, int(max(x0, x1) + r) + 2)
        by0 = max(0, int(min(y0, y1) - r) - 2)
        by1 = min(self.h - 1, int(max(y0, y1) + r) + 2)
        vx = x1 - x0
        vy = y1 - y0
        vv = vx * vx + vy * vy
        for y in range(by0, by1 + 1):
            cy = y + 0.5
            for x in range(bx0, bx1 + 1):
                cx = x + 0.5
                if vv == 0:
                    d = ((cx - x0) ** 2 + (cy - y0) ** 2) ** 0.5
                else:
                    t = ((cx - x0) * vx + (cy - y0) * vy) / vv
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                    px = x0 + t * vx
                    py = y0 + t * vy
                    d = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
                a = alpha * _edge(r - d)
                if a > 0.0:
                    self.blend(x, y, color, a)

    def poly_capsule(self, pts, width, color, alpha=1.0):
        for i in range(len(pts) - 1):
            self.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                         width, color, alpha)

    def vgrad(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            c = (int(top[0] + (bottom[0] - top[0]) * t + 0.5),
                 int(top[1] + (bottom[1] - top[1]) * t + 0.5),
                 int(top[2] + (bottom[2] - top[2]) * t + 0.5))
            base = y * self.w * 3
            self.px[base:base + self.w * 3] = bytes(c) * self.w


def _edge(d):
    if d >= 1.5:
        return 1.0
    if d <= -0.5:
        return 0.0
    return (d + 0.5) / 2.0


def _arc_pts(cx, cy, r, a0, a1, n=24):
    import math
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _star(c, cx, cy, r, color, alpha=1.0):
    c.capsule(cx - r, cy, cx + r, cy, r * 0.45, color, alpha)
    c.capsule(cx, cy - r, cx, cy + r, r * 0.45, color, alpha)


def _heart(c, cx, cy, s, color):
    c.disc(cx - s * 0.45, cy - s * 0.25, s * 0.55, color)
    c.disc(cx + s * 0.45, cy - s * 0.25, s * 0.55, color)
    # triangle-ish lower half: stacked discs shrinking downward
    for i in range(7):
        t = i / 6.0
        w = s * (1.05 - 0.95 * t)
        c.disc(cx, cy - s * 0.1 + t * s * 0.95, w * 0.5, color)


# ---------------------------------------------------------------- variants
VARIANT = "A"

VARIANTS = {
    "A": dict(
        bg_top=(255, 233, 201), bg_bot=(255, 217, 168),
        sun=(255, 246, 216), sun_pos=(822, 178, 150),
        body=(79, 179, 172), body_dark=(58, 143, 136), body_light=(94, 196, 188),
        belly=(205, 238, 232), accent=(228, 87, 75), cup=(255, 253, 246),
        coffee=(107, 66, 38), ground=(247, 201, 143),
        eye_style="open", pose="hug", scarf=True,
    ),
    "B": dict(
        bg_top=(255, 214, 196), bg_bot=(255, 183, 164),
        sun=(255, 244, 214), sun_pos=(200, 170, 140),
        body=(155, 138, 251), body_dark=(122, 104, 224), body_light=(172, 156, 255),
        belly=(232, 228, 255), accent=(255, 138, 76), cup=(255, 250, 240),
        coffee=(107, 66, 38), ground=(244, 178, 150),
        eye_style="happy", pose="wave", scarf=False,
    ),
    "C": dict(
        bg_top=(205, 240, 214), bg_bot=(168, 224, 196),
        sun=(255, 250, 220), sun_pos=(820, 160, 130),
        body=(255, 243, 214), body_dark=(232, 190, 120), body_light=(255, 248, 228),
        belly=(255, 226, 178), accent=(228, 87, 75), cup=(255, 138, 76),
        coffee=(90, 52, 28), ground=(150, 208, 170),
        eye_style="open", pose="sit", scarf=True,
    ),
}


def draw(p):
    c = Canvas(W, H, p["bg_top"])
    c.vgrad(p["bg_top"], p["bg_bot"])
    # soft sun + glow rings
    sx, sy, sr = p["sun_pos"]
    c.disc(sx, sy, sr + 46, p["sun"], alpha=0.35)
    c.disc(sx, sy, sr + 18, p["sun"], alpha=0.55)
    c.disc(sx, sy, sr, p["sun"])
    # drifting clouds (soft white ellipses)
    for (cx, cy, rx, ry) in [(180, 250, 110, 34), (850, 330, 90, 28),
                             (150, 620, 80, 24), (880, 660, 100, 30)]:
        c.ellipse(cx, cy, rx, ry, (255, 255, 255), alpha=0.55)
    # ground shadow
    c.ellipse(512, 892, 390, 62, p["ground"], alpha=0.9)
    c.ellipse(512, 888, 300, 44, (0, 0, 0), alpha=0.07)

    body = p["body"]
    dark = p["body_dark"]
    light = p["body_light"]
    sit = p["pose"] == "sit"
    body_y0 = 560 if sit else 480
    body_y1 = 862 if sit else 860
    head_y0 = 330 if sit else 296
    head_y1 = 540 if sit else 520

    # feet
    if sit:
        c.ellipse(398, 838, 62, 34, dark)
        c.ellipse(626, 838, 62, 34, dark)
        c.ellipse(398, 830, 62, 30, body)
        c.ellipse(626, 830, 62, 30, body)
    else:
        c.ellipse(420, 856, 62, 30, dark)
        c.ellipse(604, 856, 62, 30, dark)
        c.ellipse(420, 848, 62, 26, body)
        c.ellipse(604, 848, 62, 26, body)

    # body
    c.rrect(372, body_y0, 652, body_y1, 92, body)
    if sit:
        # sitting feet stick out sideways past the body (drawn after the body)
        c.ellipse(378, 846, 56, 28, dark)
        c.ellipse(646, 846, 56, 28, dark)
        c.ellipse(378, 840, 56, 24, body)
        c.ellipse(646, 840, 56, 24, body)
    c.rrect(412, body_y0 + 96, 612, body_y1 - 42, 58, p["belly"])
    # belly buttons
    for by in (body_y0 + 150, body_y0 + 210):
        c.disc(512, by, 12, dark, alpha=0.85)
        c.disc(508, by - 4, 4, (255, 255, 255), alpha=0.8)

    # ears
    c.disc(372, 420 if not sit else 448, 32, dark)
    c.disc(652, 420 if not sit else 448, 32, dark)
    c.disc(372, 420 if not sit else 448, 17, light)
    c.disc(652, 420 if not sit else 448, 17, light)

    # head
    c.rrect(392, head_y0, 632, head_y1, 82, light)
    c.rrect(392, head_y0, 632, head_y1, 82, body, alpha=0.0)
    # antenna
    c.capsule(512, head_y0 + 6, 512, head_y0 - 58, 16, dark)
    c.disc(512, head_y0 - 72, 27, (255, 201, 60))
    c.disc(504, head_y0 - 80, 9, (255, 255, 255), alpha=0.9)

    ey = head_y0 + 118
    # face
    if p["eye_style"] == "happy":
        # closed happy eyes: upward arcs
        c.poly_capsule(_arc_pts(462, ey + 6, 34, 3.14159 * 1.08, 3.14159 * 1.92), 13,
                       (34, 51, 59))
        c.poly_capsule(_arc_pts(562, ey + 6, 34, 3.14159 * 1.08, 3.14159 * 1.92), 13,
                       (34, 51, 59))
    else:
        for ex in (462, 562):
            c.disc(ex, ey, 54, (255, 255, 255))
            c.disc(ex + 4, ey + 6, 27, (34, 51, 59))
            c.disc(ex - 6, ey - 6, 11, (255, 255, 255))
            c.disc(ex + 12, ey + 14, 6, (255, 255, 255), alpha=0.85)
    # blush
    for bx in (418, 606):
        c.disc(bx, ey + 72, 27, (255, 158, 158), alpha=0.85)
    # smile
    import math
    if p["eye_style"] == "happy":
        c.poly_capsule(_arc_pts(512, ey + 78, 46, 0.15 * math.pi, 0.85 * math.pi), 12,
                       (34, 51, 59))
    else:
        # smile kept high so the scarf band never covers it
        c.poly_capsule(_arc_pts(512, ey + 40, 36, 0.15 * math.pi, 0.85 * math.pi), 11,
                       (34, 51, 59))

    # scarf (hanging end on the LEFT so it never crosses the steam/cup)
    if p["scarf"]:
        sy0 = head_y1 - 8
        c.rrect(384, sy0, 640, sy0 + 46, 20, p["accent"])
        c.rrect(400, sy0 + 30, 446, sy0 + 128, 16, p["accent"])
        c.rrect(400, sy0 + 96, 446, sy0 + 112, 16, (255, 255, 255), alpha=0.85)

    # arms + cup (pose)
    cup_cx, cup_cy = 512, 700 if not sit else 716
    if p["pose"] == "wave":
        # left arm hugs cup, right arm waves up
        c.capsule(388, 620, 452, 692, 36, body)
        c.disc(456, 696, 24, light)
        c.capsule(636, 600, 700, 470, 36, body)
        c.disc(704, 458, 26, light)
        c.disc(704, 430, 12, light)
        c.disc(688, 442, 10, light)
        c.disc(720, 442, 10, light)
    elif p["pose"] == "sit":
        c.capsule(392, 640, 452, 716, 36, body)
        c.capsule(632, 640, 572, 716, 36, body)
        c.disc(456, 720, 24, light)
        c.disc(568, 720, 24, light)
    else:  # hug
        c.capsule(388, 618, 452, 694, 36, body)
        c.capsule(636, 618, 572, 694, 36, body)
        c.disc(456, 698, 24, light)
        c.disc(568, 698, 24, light)

    # cup: body, coffee, handle, heart, steam (no saucer: it read as a stain)
    c.rrect(cup_cx - 62, cup_cy - 58, cup_cx + 62, cup_cy + 82, 26, dark, alpha=1.0)
    c.rrect(cup_cx - 56, cup_cy - 52, cup_cx + 56, cup_cy + 76, 22, p["cup"])
    c.ellipse(cup_cx, cup_cy - 50, 56, 17, p["coffee"])
    c.ellipse(cup_cx, cup_cy - 52, 44, 12, (139, 90, 54))
    # handle (right side)
    c.poly_capsule(_arc_pts(cup_cx + 58, cup_cy + 8, 30, -1.2, 1.2), 14, p["cup"])
    # heart on the cup
    _heart(c, cup_cx, cup_cy + 22, 15, p["accent"])
    # steam: two short wavy curls, kept clear of the scarf
    for sx0 in (cup_cx - 26, cup_cx + 24):
        pts = [(sx0, cup_cy - 62), (sx0 - 12, cup_cy - 86),
               (sx0 + 8, cup_cy - 108), (sx0 - 6, cup_cy - 128)]
        c.poly_capsule(pts, 10, (255, 255, 255), alpha=0.8)

    # sparkles
    _star(c, 300, 330, 26, (255, 201, 60))
    _star(c, 730, 300, 20, (255, 255, 255), alpha=0.9)
    _star(c, 770, 560, 16, (255, 201, 60), alpha=0.9)
    _star(c, 250, 560, 15, (255, 255, 255), alpha=0.85)
    return c


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(
        ">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(c, path):
    raw = bytearray()
    for y in range(c.h):
        raw.append(0)
        raw.extend(c.px[y * c.w * 3:(y + 1) * c.w * 3])
    ihdr = struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    path = os.path.join(out_dir, "entry.png")
    p = VARIANTS[VARIANT]
    canvas = draw(p)
    n = write_png(canvas, path)
    print("wrote %s (%d bytes, %dx%d, variant %s)" % (path, n, W, H, VARIANT))


if __name__ == "__main__":
    main()
