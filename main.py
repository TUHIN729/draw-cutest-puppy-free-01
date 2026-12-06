#!/usr/bin/env python3
"""Draw the Cutest Puppy — make.fun bounty
u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.

A self-contained, stdlib-only program. It draws one golden-retriever puppy
(a big head tilted with curiosity, floppy ears, huge glossy eyes, a red
polka-dot bandana, a tiny daisy tucked behind one ear and a little pink
tongue peeking out) onto a warm sunny background and writes the result to
/output/entry.png. No network, no external assets, no files besides the PNG.

The renderer is a small vector engine: supersampling-free scanline fills
with analytic edge coverage, Catmull-Rom smoothed outlines, and a hand-rolled
PNG encoder (zlib + struct, both stdlib).
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024
OUT = "/output/entry.png"

# ---------------------------------------------------------------- palette
CREAM_TOP = (255, 243, 222)
CREAM_BOT = (255, 216, 166)
HALO = (255, 250, 235)
FUR = (242, 190, 107)          # golden retriever coat
FUR_DARK = (214, 146, 58)      # ear / shading gold
FUR_DEEP = (190, 122, 40)      # deepest ear shadow
FUR_LIGHT = (253, 235, 200)    # muzzle / chest cream
FUR_PALE = (247, 214, 150)     # forehead / cheek light
NOSE = (74, 44, 23)
EYE = (46, 27, 14)
EYE_BROWN = (94, 58, 28)
TONGUE = (242, 139, 139)
TONGUE_DARK = (226, 105, 105)
BANDANA = (228, 87, 46)
BANDANA_DARK = (198, 62, 32)
BLUSH = (246, 168, 160)
DAISY_WHITE = (255, 255, 255)
DAISY_YELLOW = (255, 205, 92)
HEART = (244, 130, 130)
SHADOW = (120, 70, 20)


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.buf = bytearray(w * h * 3)

    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def blend_px(self, x, y, color, cov):
        """Blend one pixel toward color by coverage cov in [0, 1]."""
        if cov <= 0.0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = self._idx(x, y)
        b = self.buf
        if cov >= 1.0:
            b[i] = color[0]
            b[i + 1] = color[1]
            b[i + 2] = color[2]
        else:
            b[i] = int(b[i] + (color[0] - b[i]) * cov + 0.5)
            b[i + 1] = int(b[i + 1] + (color[1] - b[i + 1]) * cov + 0.5)
            b[i + 2] = int(b[i + 2] + (color[2] - b[i + 2]) * cov + 0.5)

    def fill_row(self, y, x0, x1, color):
        """Fill pixels [x0, x1) of row y with a solid color (fast slice)."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        i = self._idx(x0, y)
        n = x1 - x0
        self.buf[i:i + n * 3] = bytes(color) * n

    def fill_span(self, y, xl, xr, color):
        """Fill the real-valued span [xl, xr] on row y with edge AA."""
        if y < 0 or y >= self.h or xr <= xl:
            return
        li = math.floor(xl)
        ri = math.floor(xr)
        if li == ri:
            self.blend_px(li, y, color, xr - xl)
            return
        # left edge pixel: coverage from xl to li+1
        self.blend_px(li, y, color, (li + 1) - xl)
        # right edge pixel: coverage from ri to xr
        self.blend_px(ri, y, color, xr - ri)
        # solid middle
        self.fill_row(y, li + 1, ri, color)

    def fill_polygon(self, pts, color):
        """Scanline fill of a polygon (list of (x, y)) with edge AA."""
        if len(pts) < 3:
            return
        ymin = max(0, int(math.floor(min(p[1] for p in pts))))
        ymax = min(self.h - 1, int(math.ceil(max(p[1] for p in pts))))
        n = len(pts)
        for y in range(ymin, ymax + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    t = (yc - y1) / (y2 - y1)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.fill_span(y, xs[k], xs[k + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot_deg=0.0, segments=72):
        """Filled ellipse; rot_deg rotates it about its centre."""
        if rot_deg == 0.0:
            ymin = max(0, int(math.floor(cy - ry)))
            ymax = min(self.h - 1, int(math.ceil(cy + ry)))
            for y in range(ymin, ymax + 1):
                yc = y + 0.5
                dy = (yc - cy) / ry
                if abs(dy) >= 1.0:
                    continue
                dx = rx * math.sqrt(1.0 - dy * dy)
                self.fill_span(y, cx - dx, cx + dx, color)
        else:
            pts = []
            th = math.radians(rot_deg)
            ct, st = math.cos(th), math.sin(th)
            for i in range(segments):
                a = 2.0 * math.pi * i / segments
                ex = rx * math.cos(a)
                ey = ry * math.sin(a)
                pts.append((cx + ex * ct - ey * st, cy + ex * st + ey * ct))
            self.fill_polygon(pts, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ellipse_alpha(self, cx, cy, rx, ry, color, alpha, falloff=True):
        """Soft ellipse blended over the canvas; alpha fades to 0 at the rim."""
        x0 = max(0, int(cx - rx))
        x1 = min(self.w - 1, int(cx + rx))
        y0 = max(0, int(cy - ry))
        y1 = min(self.h - 1, int(cy + ry))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            for x in range(x0, x1 + 1):
                dx = (x + 0.5 - cx) / rx
                d2 = dx * dx + dy * dy
                if d2 >= 1.0:
                    continue
                a = alpha
                if falloff:
                    a = alpha * (1.0 - d2) * (1.0 - d2)
                self.blend_px(x, y, color, a)

    def thick_polyline(self, pts, width, color):
        """A smooth thick line through pts (round joins and caps)."""
        r = width / 2.0
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            dx, dy = x2 - x1, y2 - y1
            L = math.hypot(dx, dy)
            if L < 1e-6:
                continue
            nx, ny = -dy / L * r, dx / L * r
            self.fill_polygon(
                [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                 (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        for (x, y) in pts:
            self.circle(x, y, r, color)

    def arc(self, cx, cy, r, a0, a1, width, color, steps=24):
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.thick_polyline(pts, width, color)


# ---------------------------------------------------------------- helpers
def catmull_rom(pts, closed=True, samples=14):
    """Smooth a point list into a dense polyline (Catmull-Rom spline)."""
    out = []
    n = len(pts)
    idx = range(n) if closed else range(n - 1)
    for i in idx:
        p0 = pts[(i - 1) % n] if closed else pts[max(i - 1, 0)]
        p1 = pts[i]
        p2 = pts[(i + 1) % n] if closed else pts[min(i + 1, n - 1)]
        p3 = pts[(i + 2) % n] if closed else pts[min(i + 2, n - 1)]
        for s in range(samples):
            t = s / samples
            t2, t3 = t * t, t * t * t
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
            out.append((x, y))
    return out


def rot(pt, cx, cy, deg):
    """Rotate point pt about (cx, cy) by deg degrees."""
    th = math.radians(deg)
    ct, st = math.cos(th), math.sin(th)
    x, y = pt[0] - cx, pt[1] - cy
    return (cx + x * ct - y * st, cy + x * st + y * ct)


def heart_pts(cx, cy, s):
    pts = []
    for i in range(48):
        t = 2.0 * math.pi * i / 48
        x = 16 * math.sin(t) ** 3
        y = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((cx + x * s / 16.0, cy - y * s / 16.0))
    return pts


def paw_print(cv, cx, cy, s, color, alpha=0.5):
    """A faint little paw print (one pad + three toes)."""
    cv.ellipse_alpha(cx, cy + 6 * s, 16 * s, 12 * s, color, alpha)
    for dx, dy in ((-20, -8), (0, -14), (20, -8)):
        cv.ellipse_alpha(cx + dx * s, cy + dy * s, 6.5 * s, 8 * s, color, alpha)


def daisy(cv, cx, cy, s, tilt=0.0):
    """A tiny white daisy with a yellow heart."""
    for k in range(6):
        a = math.radians(tilt + k * 60)
        px = cx + 13 * s * math.cos(a)
        py = cy + 13 * s * math.sin(a)
        cv.ellipse(px, py, 9 * s, 5.5 * s, DAISY_WHITE, rot_deg=tilt + k * 60)
    cv.circle(cx, cy, 7 * s, DAISY_YELLOW)
    cv.circle(cx - 2 * s, cy - 2 * s, 2.5 * s, (255, 226, 140))


def sparkle(cv, cx, cy, s, color):
    pts = [(cx, cy - 2.2 * s), (cx + 0.45 * s, cy - 0.45 * s),
           (cx + 2.2 * s, cy), (cx + 0.45 * s, cy + 0.45 * s),
           (cx, cy + 2.2 * s), (cx - 0.45 * s, cy + 0.45 * s),
           (cx - 2.2 * s, cy), (cx - 0.45 * s, cy - 0.45 * s)]
    cv.fill_polygon(pts, color)


# ---------------------------------------------------------------- drawing
def draw():
    cv = Canvas(W, H)

    # ---- warm sunny background: vertical gradient + halo glow ----
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(CREAM_TOP[i] + (CREAM_BOT[i] - CREAM_TOP[i]) * t) for i in range(3))
        cv.fill_row(y, 0, W, c)
    cv.ellipse_alpha(512, 470, 430, 400, HALO, 0.55)

    # faint paw prints drifting in the background
    paw_print(cv, 150, 210, 1.0, (232, 170, 100), 0.35)
    paw_print(cv, 880, 170, 0.85, (232, 170, 100), 0.30)
    paw_print(cv, 905, 830, 1.1, (232, 170, 100), 0.28)
    paw_print(cv, 120, 800, 0.9, (232, 170, 100), 0.30)

    # floating hearts and sparkles
    cv.fill_polygon(heart_pts(168, 330, 26), HEART)
    cv.ellipse_alpha(168, 330, 26, 24, HEART, 0.12)
    cv.fill_polygon(heart_pts(862, 300, 20), HEART)
    cv.fill_polygon(heart_pts(838, 640, 15), (250, 160, 150))
    sparkle(cv, 250, 150, 9, (255, 255, 255))
    sparkle(cv, 790, 120, 7, (255, 255, 255))
    sparkle(cv, 930, 480, 8, (255, 255, 255))

    # ---- ground shadow ----
    cv.ellipse_alpha(512, 968, 330, 42, SHADOW, 0.30)

    # ---- wagging tail (right side, behind body) ----
    tail = catmull_rom([(700, 890), (795, 850), (850, 775), (848, 690),
                        (822, 632)], closed=False, samples=16)
    cv.thick_polyline(tail, 78, FUR)
    cv.thick_polyline(tail, 44, FUR_LIGHT)
    cv.circle(822, 632, 36, FUR_LIGHT)
    # wag motion arc
    cv.arc(880, 700, 55, -60, 25, 7, (255, 255, 255))

    # ---- sitting body ----
    body = catmull_rom([
        (318, 1000), (296, 830), (318, 690), (392, 612),
        (512, 592), (632, 612), (706, 690), (728, 830), (706, 1000),
    ], closed=True)
    cv.fill_polygon(body, FUR)
    # soft belly shading on the body's sides
    cv.ellipse(332, 830, 30, 130, FUR_DARK, rot_deg=8)
    cv.ellipse(692, 830, 30, 130, FUR_DARK, rot_deg=-8)
    # cream chest
    chest = catmull_rom([
        (512, 660), (440, 700), (420, 800), (440, 920), (512, 980),
        (584, 920), (604, 800), (584, 700),
    ], closed=True)
    cv.fill_polygon(chest, FUR_LIGHT)

    # ---- red polka-dot bandana around the neck ----
    band = catmull_rom([
        (360, 648), (512, 612), (664, 648), (700, 700),
        (640, 760), (512, 780), (384, 760), (324, 700),
    ], closed=True)
    cv.fill_polygon(band, BANDANA)
    cv.fill_polygon(catmull_rom([
        (372, 660), (512, 628), (652, 660), (676, 700),
        (620, 748), (512, 764), (404, 748), (348, 700),
    ], closed=True), BANDANA_DARK)
    # polka dots on the bandana
    for (dx, dy) in ((-110, 30), (-40, 48), (35, 50), (105, 32),
                     (-75, 78), (0, 88), (78, 80), (-150, 55), (150, 58)):
        cv.circle(512 + dx, 640 + dy, 9, (255, 244, 230))
    # bandana knot + tails on the puppy's left (viewer right)
    cv.ellipse(700, 690, 30, 22, BANDANA_DARK, rot_deg=25)
    cv.fill_polygon(catmull_rom([
        (716, 700), (760, 730), (782, 780), (748, 792), (724, 748),
    ], closed=True), BANDANA)
    cv.fill_polygon(catmull_rom([
        (706, 712), (736, 762), (742, 812), (710, 806), (692, 758),
    ], closed=True), BANDANA_DARK)

    # ---- head group (tilted ~6 degrees for curiosity) ----
    HCX, HCY, TILT = 512, 415, -6.0

    def hp(x, y):
        return rot((x, y), HCX, HCY, TILT)

    # floppy ears (behind the head, sticking out past its silhouette)
    ear_l = catmull_rom([
        hp(420, 245), hp(318, 268), hp(252, 360), hp(238, 480),
        hp(268, 600), hp(340, 618), hp(398, 520), hp(416, 380),
    ], closed=True)
    cv.fill_polygon(ear_l, FUR_DARK)
    ear_l_in = catmull_rom([
        hp(404, 290), hp(330, 330), hp(292, 420), hp(300, 520),
        hp(330, 570), hp(372, 500), hp(384, 400),
    ], closed=True)
    cv.fill_polygon(ear_l_in, FUR_DEEP)
    ear_r = catmull_rom([
        hp(604, 245), hp(706, 268), hp(772, 360), hp(786, 480),
        hp(756, 600), hp(684, 618), hp(626, 520), hp(608, 380),
    ], closed=True)
    cv.fill_polygon(ear_r, FUR_DARK)
    ear_r_in = catmull_rom([
        hp(620, 290), hp(694, 330), hp(732, 420), hp(724, 520),
        hp(694, 570), hp(652, 500), hp(640, 400),
    ], closed=True)
    cv.fill_polygon(ear_r_in, FUR_DEEP)

    # daisy tucked behind the left ear, peeking out
    daisy(cv, *hp(262, 300), 1.15, tilt=-25)

    # head
    cv.ellipse(HCX, HCY, 252, 232, FUR)
    # forehead tuft: one soft little curl
    cv.fill_polygon(catmull_rom([
        hp(478, 200), hp(496, 172), hp(512, 198), hp(528, 170), hp(546, 200),
    ], closed=True), FUR_PALE)
    # cheek fur lightening
    cv.ellipse(*hp(400, 500), 62, 46, FUR_PALE, rot_deg=-18)
    cv.ellipse(*hp(624, 500), 62, 46, FUR_PALE, rot_deg=18)

    # muzzle
    cv.ellipse(*hp(512, 512), 132, 92, FUR_LIGHT)
    cv.ellipse(*hp(512, 530), 108, 66, (253, 240, 210))

    # ---- eyes: big, glossy, slightly uneven for charm ----
    for (ex, ey, rx, ry) in ((418, 392, 46, 52), (606, 392, 46, 52)):
        cx, cy = hp(ex, ey)
        # warm eye rim
        cv.ellipse(cx, cy, rx + 7, ry + 7, EYE_BROWN)
        # dark eye
        cv.ellipse(cx, cy, rx, ry, EYE)
        # big glossy highlight (upper left)
        cv.circle(cx - 16, cy - 18, 15, (255, 255, 255))
        cv.circle(cx - 16, cy - 18, 15, (255, 255, 255))
        # tiny second sparkle (lower right)
        cv.circle(cx + 18, cy + 16, 7, (255, 255, 255))
        # warm glint at the bottom of the eye
        cv.ellipse(cx, cy + 30, 18, 8, (120, 72, 34), rot_deg=-12)
    # eyebrows: two soft raised arcs
    cv.arc(*hp(418, 330), 34, 205, 335, 9, FUR_DARK)
    cv.arc(*hp(606, 330), 34, 205, 335, 9, FUR_DARK)

    # ---- nose, mouth, tongue ----
    nose_pts = catmull_rom([
        hp(512, 462), hp(470, 468), hp(462, 494), hp(486, 512),
        hp(512, 520), hp(538, 512), hp(562, 494), hp(554, 468),
    ], closed=True)
    cv.fill_polygon(nose_pts, NOSE)
    cv.ellipse(*hp(492, 478), 12, 7, (120, 80, 55), rot_deg=-20)
    # philtrum + mouth curves
    mx, my = hp(512, 520)
    cv.thick_polyline([(mx, my), (mx, my + 26)], 7, NOSE)
    cv.arc(*hp(478, 540), 30, 15, 165, 7, NOSE)
    cv.arc(*hp(546, 540), 30, 15, 165, 7, NOSE)
    # little pink tongue peeking out
    tongue = catmull_rom([
        hp(492, 566), hp(486, 600), hp(494, 626), hp(512, 634),
        hp(530, 626), hp(538, 600), hp(532, 566),
    ], closed=True)
    cv.fill_polygon(tongue, TONGUE)
    cv.ellipse(*hp(512, 606), 12, 16, TONGUE_DARK)

    # blush on the cheeks
    cv.ellipse_alpha(*hp(352, 498), 34, 22, BLUSH, 0.55)
    cv.ellipse_alpha(*hp(672, 498), 34, 22, BLUSH, 0.55)

    # ---- front paws ----
    for (px, py) in ((428, 952), (596, 952)):
        cv.ellipse(px, py, 78, 52, FUR_LIGHT)
        cv.ellipse(px, py - 6, 62, 38, FUR_LIGHT)
        for dx in (-26, 0, 26):
            cv.thick_polyline([(px + dx, py - 20), (px + dx, py + 24)], 6, FUR_DARK)
        cv.ellipse(px, py - 2, 52, 26, (253, 240, 210))

    # ---- final sparkle on the nose + a heart above the head ----
    sparkle(cv, *hp(540, 452), 7, (255, 255, 255))
    cv.fill_polygon(heart_pts(512, 128, 22), HEART)

    return cv


# ---------------------------------------------------------------- PNG encode
def png_bytes(cv):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += cv.buf[y * stride:(y + 1) * stride]
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + chunk(b"IEND", b""))


def main():
    cv = draw()
    data = png_bytes(cv)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(data)
    print(f"wrote {OUT}: {len(data)} bytes, {W}x{H}")


if __name__ == "__main__":
    main()
