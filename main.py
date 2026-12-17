#!/usr/bin/env python3
"""Brewed to Perfection: a sleepy owl barista's first latte art.

Original procedural illustration, Python standard library only.
Writes a 1024x1024 PNG to /output/entry.png (ENTRY_OUTPUT overrides
the path, used only for local testing).
"""
import math
import os
import random
import struct
import zlib

W = H = 1024
PX = bytearray(W * H * 3)


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def blend(x, y, color, a):
    if a <= 0 or x < 0 or y < 0 or x >= W or y >= H:
        return
    if a > 1:
        a = 1.0
    i = (y * W + x) * 3
    ia = 1.0 - a
    PX[i] = int(PX[i] * ia + color[0] * a)
    PX[i + 1] = int(PX[i + 1] * ia + color[1] * a)
    PX[i + 2] = int(PX[i + 2] * ia + color[2] * a)


def fill_bg(top, bottom):
    for y in range(H):
        t = y / (H - 1)
        r = int(top[0] + (bottom[0] - top[0]) * t)
        g = int(top[1] + (bottom[1] - top[1]) * t)
        b = int(top[2] + (bottom[2] - top[2]) * t)
        row = bytes((r, g, b)) * W
        PX[y * W * 3:(y + 1) * W * 3] = row


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    """Soft-edged (optionally rotated) filled ellipse."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(rx, ry) + 2
    x0, x1 = int(cx - ext), int(cx + ext) + 1
    y0, y1 = int(cy - ext), int(cy + ext) + 1
    m = min(rx, ry)
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            q = math.sqrt(u * u + v * v)
            a = clamp((1.0 - q) * m + 0.5) * alpha
            if a > 0:
                blend(x, y, color, a)


def ring(cx, cy, rx, ry, width, color, alpha=1.0, rot=0.0,
         a0=0.0, a1=2 * math.pi):
    """Ellipse outline; a0..a1 limits the arc (in ellipse parameter)."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(rx, ry) + width + 2
    x0, x1 = int(cx - ext), int(cx + ext) + 1
    y0, y1 = int(cy - ext), int(cy + ext) + 1
    m = min(rx, ry)
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            u = (dx * cr + dy * sr) / rx
            v = (-dx * sr + dy * cr) / ry
            q = math.sqrt(u * u + v * v)
            d = abs(q - 1.0) * m
            a = clamp(width / 2 - d + 0.5) * alpha
            if a <= 0:
                continue
            if a1 - a0 < 2 * math.pi:
                ang = math.atan2(v, u)
                if ang < 0:
                    ang += 2 * math.pi
                lo, hi = a0 % (2 * math.pi), a1 % (2 * math.pi)
                inside = lo <= ang <= hi if lo <= hi else (ang >= lo or ang <= hi)
                if not inside:
                    continue
            blend(x, y, color, a)


def polygon(points, color, alpha=1.0):
    """Scanline polygon fill."""
    ys = [p[1] for p in points]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)) + 1)
    n = len(points)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            if (y_a <= y < y_b) or (y_b <= y < y_a):
                xs.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa, xb = int(math.ceil(xs[i])), int(math.floor(xs[i + 1]))
            for x in range(max(0, xa), min(W - 1, xb) + 1):
                blend(x, y, color, alpha)


def capsule(xa, ya, xb, yb, width, color, alpha=1.0):
    """Thick soft-edged line segment."""
    r = width / 2
    x0, x1 = int(min(xa, xb) - r - 2), int(max(xa, xb) + r + 3)
    y0, y1 = int(min(ya, yb) - r - 2), int(max(ya, yb) + r + 3)
    dx, dy = xb - xa, yb - ya
    ln2 = dx * dx + dy * dy or 1.0
    for y in range(max(0, y0), min(H, y1)):
        for x in range(max(0, x0), min(W, x1)):
            t = clamp(((x - xa) * dx + (y - ya) * dy) / ln2)
            px, py = xa + t * dx, ya + t * dy
            d = math.hypot(x - px, y - py)
            a = clamp(r - d + 0.5) * alpha
            if a > 0:
                blend(x, y, color, a)


def bezier(p0, p1, p2, p3, width, color, alpha=1.0, steps=60):
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        x = (mt**3 * p0[0] + 3 * mt * mt * t * p1[0]
             + 3 * mt * t * t * p2[0] + t**3 * p3[0])
        y = (mt**3 * p0[1] + 3 * mt * mt * t * p1[1]
             + 3 * mt * t * t * p2[1] + t**3 * p3[1])
        capsule(prev[0], prev[1], x, y, width, color, alpha)
        prev = (x, y)


def rrect(cx, cy, hw, hh, rad, color, alpha=1.0, rot=0.0):
    """Soft-edged rounded rectangle (SDF)."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.hypot(hw, hh) + 2
    x0, x1 = int(cx - ext), int(cx + ext) + 1
    y0, y1 = int(cy - ext), int(cy + ext) + 1
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            u = abs(dx * cr + dy * sr) - (hw - rad)
            v = abs(-dx * sr + dy * cr) - (hh - rad)
            d = math.hypot(max(u, 0.0), max(v, 0.0)) + min(max(u, v), 0.0) - rad
            a = clamp(0.5 - d) * alpha
            if a > 0:
                blend(x, y, color, a)


def heart_points(cx, cy, scale, rot, skew, yscale=1.0):
    """Parametric heart, deliberately lopsided: one lobe swells,
    the other shrinks, and the tail leans."""
    pts = []
    cr, sr = math.cos(rot), math.sin(rot)
    for i in range(140):
        t = 2 * math.pi * i / 140
        hx = 16 * math.sin(t) ** 3
        hy = (13 * math.cos(t) - 5 * math.cos(2 * t)
              - 2 * math.cos(3 * t) - math.cos(4 * t))
        # comedy: fatten the left lobe, starve the right, droop the tip
        if hx < 0:
            hx *= 1.18
            hy = hy * 1.06 + 1.2
        else:
            hx *= 0.80
            hy = hy * 0.86 - 1.8
        hx += skew * (-hy) * 0.16          # tail slides sideways
        hx += 0.55 * math.sin(3 * t + 1.0)  # wobbly hand-poured edge
        x = cx + (hx * cr + hy * sr) * scale
        y = cy + (-hx * sr - hy * cr) * scale * yscale
        pts.append((x, y))
    return pts


# ---- palette -------------------------------------------------------------
CREAM = (255, 243, 219)
INK = (74, 47, 35)
BROWN = (146, 96, 62)
BROWN_D = (110, 68, 42)
BROWN_L = (186, 134, 92)
FACE = (255, 238, 205)
TEAL = (47, 128, 124)
TEAL_D = (34, 96, 94)
CORAL = (232, 106, 80)
COFFEE = (94, 52, 30)
COFFEE_L = (140, 86, 48)
MILK = (255, 250, 238)
GOLD = (245, 183, 84)
PINK = (244, 160, 140)


def cafe():
    fill_bg((255, 236, 199), (252, 205, 158))
    # wall dots, faint
    rng = random.Random(7)
    for _ in range(260):
        ellipse(rng.uniform(0, W), rng.uniform(0, 740),
                rng.uniform(2, 5), rng.uniform(2, 5), (255, 255, 255), 0.16)
    # arched morning window, left
    rrect(185, 330, 118, 235, 110, (120, 84, 58))
    rrect(185, 330, 104, 221, 98, (190, 224, 232))
    ellipse(140, 215, 52, 52, (255, 214, 110))            # low sun
    ellipse(140, 215, 70, 70, (255, 226, 150), 0.35)
    ellipse(238, 300, 46, 22, (255, 255, 255), 0.85)      # clouds
    ellipse(150, 390, 52, 24, (255, 255, 255), 0.8)
    ellipse(225, 460, 58, 28, (168, 205, 170))            # hill
    ellipse(150, 505, 66, 32, (140, 190, 148))
    capsule(185, 120, 185, 545, 10, (120, 84, 58))        # mullions
    capsule(85, 335, 285, 335, 10, (120, 84, 58))
    # hanging lamps
    for lx in (430, 700, 930):
        capsule(lx, 0, lx, 92, 6, INK)
        polygon([(lx - 52, 150), (lx + 52, 150), (lx + 22, 92),
                 (lx - 22, 92)], TEAL_D)
        ellipse(lx, 162, 20, 20, (255, 220, 130))
        ellipse(lx, 175, 62, 42, (255, 224, 150), 0.22)
    # shelf with cups, top right
    rrect(865, 268, 128, 11, 6, (120, 84, 58))
    for i, c in enumerate((CORAL, TEAL, GOLD)):
        cx = 775 + i * 88
        rrect(cx, 232, 30, 26, 9, c)
        ring(cx + 38, 232, 13, 15, 7, c, a0=-1.25, a1=1.25)
        ellipse(cx, 208, 30, 7, (255, 255, 255), 0.55)
    # menu board with a chalk cup, right
    rrect(905, 430, 92, 118, 14, (120, 84, 58))
    rrect(905, 430, 80, 106, 10, (63, 74, 70))
    rrect(895, 415, 34, 26, 8, (240, 244, 238))
    ring(940, 415, 15, 17, 7, (240, 244, 238), a0=-1.25, a1=1.25)
    bezier((880, 372), (868, 348), (892, 338), (880, 314), 6,
           (240, 244, 238), 0.9, 30)
    bezier((912, 372), (900, 348), (924, 338), (912, 314), 6,
           (240, 244, 238), 0.9, 30)
    for i, wdt in enumerate((52, 38, 46)):
        capsule(905 - wdt, 478 + i * 26, 905 + wdt, 478 + i * 26, 7,
                (240, 244, 238), 0.75)
    # bunting
    bezier((300, 40), (480, 130), (700, 130), (880, 30), 5, INK, 0.55, 60)
    cols = (CORAL, GOLD, TEAL, PINK, CORAL, GOLD, TEAL)
    for i, c in enumerate(cols):
        t = 0.08 + i * 0.135
        mt = 1 - t
        x = mt**3 * 300 + 3 * mt * mt * t * 480 + 3 * mt * t * t * 700 + t**3 * 880
        y = mt**3 * 40 + 3 * mt * mt * t * 130 + 3 * mt * t * t * 130 + t**3 * 30
        polygon([(x - 26, y), (x + 26, y), (x, y + 52)], c)
    # counter
    polygon([(0, 772), (W, 772), (W, H), (0, H)], (150, 98, 62))
    polygon([(0, 772), (W, 772), (W, 806), (0, 806)], (176, 122, 78))
    for i in range(7):
        y = 838 + i * 28
        capsule(0, y, W, y + (6 if i % 2 else -4), 4, (128, 80, 48), 0.55)
    for x in range(60, W, 170):
        capsule(x, 812, x - 14, H, 4, (128, 80, 48), 0.4)


def owl():
    # soft shadow on the counter
    ellipse(395, 800, 235, 34, (90, 52, 30), 0.28)
    # feet peeking under the apron hem
    for fx in (320, 470):
        ellipse(fx, 792, 42, 17, GOLD)
        for toe in (-22, 0, 22):
            capsule(fx + toe, 786, fx + toe * 1.25, 806, 7, (214, 148, 60))
    # body
    ellipse(395, 520, 232, 272, BROWN_D)
    ellipse(395, 512, 224, 264, BROWN)
    ellipse(330, 420, 150, 190, BROWN_L, 0.35)     # morning light
    # ruffled feather tufts on top (one flops over)
    for pts in ([(266, 308), (238, 214), (322, 256)],
                [(500, 256), (562, 190), (540, 300)]):
        polygon(pts, BROWN_D)
    for (tx, ty, tr) in ((330, 252, 34), (392, 238, 38), (454, 248, 34)):
        ellipse(tx, ty, tr, tr * 0.82, BROWN)      # ruffled crown bumps
    bezier((408, 222), (446, 196), (482, 216), (468, 254), 22, BROWN_D, 1, 40)
    # face disc
    ellipse(395, 398, 168, 148, FACE)
    ellipse(395, 398, 168, 148, (255, 255, 255), 0.25)
    ring(395, 398, 168, 148, 5, BROWN_L, 0.6)
    # brow feathers: sleepy, uneven
    bezier((252, 330), (300, 306), (348, 312), (372, 336), 15, BROWN_D, 1, 40)
    bezier((438, 322), (478, 300), (522, 306), (542, 330), 15, BROWN_D, 1, 40)
    # left eye: half-shut, heavy lid sliding down
    ellipse(318, 398, 46, 52, (255, 255, 255))
    ellipse(326, 414, 27, 30, INK)
    ellipse(336, 402, 10, 12, (255, 255, 255))
    ellipse(318, 362, 50, 34, BROWN_L)              # drooping lid
    bezier((270, 384), (306, 404), (342, 404), (368, 382), 9, INK, 1, 40)
    for i in range(3):                              # lashes
        capsule(282 + i * 30, 396, 272 + i * 30, 414, 6, INK)
    # right eye: wide, staring down at the mug in alarm
    ellipse(478, 392, 48, 56, (255, 255, 255))
    ellipse(494, 414, 28, 32, INK)
    ellipse(504, 400, 11, 13, (255, 255, 255))
    ellipse(484, 430, 6, 7, (255, 255, 255), 0.9)
    ring(478, 392, 48, 56, 5, INK, 0.35)
    # blush
    ellipse(262, 470, 34, 20, PINK, 0.75, rot=0.3)
    ellipse(532, 462, 34, 20, PINK, 0.75, rot=-0.3)
    # tiny beak, open in a small "oops"
    polygon([(372, 448), (422, 448), (397, 486)], GOLD)
    ellipse(397, 466, 13, 15, (120, 62, 40))
    ellipse(397, 474, 8, 8, (196, 96, 88))
    # apron
    polygon([(292, 560), (498, 560), (540, 788), (252, 788)], TEAL)
    polygon([(292, 560), (498, 560), (540, 788), (252, 788)], (255, 255, 255), 0.0)
    bezier((292, 560), (340, 610), (452, 610), (498, 560), 10, TEAL_D, 1, 40)
    capsule(306, 566, 256, 502, 15, TEAL_D)          # straps
    capsule(486, 566, 536, 502, 15, TEAL_D)
    ellipse(306, 572, 12, 12, GOLD)                  # strap buttons
    ellipse(486, 572, 12, 12, GOLD)
    # apron pocket with a spoon and a pencil
    rrect(395, 712, 74, 52, 14, TEAL_D)
    rrect(395, 706, 66, 44, 12, (58, 148, 142))
    capsule(362, 668, 352, 618, 9, (200, 205, 210))
    ellipse(350, 610, 13, 17, (214, 219, 224), rot=0.25)
    # name tag with a tiny heart
    rrect(462, 606, 38, 22, 8, (255, 250, 238), rot=-0.08)
    polygon(heart_points(462, 608, 0.8, 0.15, 0.4), CORAL)
    # belly feather scallops above the apron
    for row, yy in enumerate((528, 556)):
        for i in range(5):
            ring(300 + i * 48 + (24 if row else 0), yy, 24, 16, 5,
                 BROWN_L, 0.8, a0=0.15, a1=math.pi - 0.15)
    # left wing hanging, holding a cloth
    ellipse(196, 600, 58, 128, BROWN_D, rot=0.35)
    ellipse(202, 592, 48, 116, BROWN, rot=0.35)
    for i in range(3):
        bezier((176 + i * 22, 540), (164 + i * 22, 620),
               (182 + i * 22, 680), (206 + i * 20, 712), 6, BROWN_D, 0.7, 30)
    # right wing reaching out to the pitcher
    bezier((540, 560), (606, 506), (616, 448), (614, 404), 74, BROWN_D, 1, 50)
    bezier((540, 556), (602, 502), (612, 446), (610, 404), 60, BROWN, 1, 50)
    for i in range(3):                               # feather tips gripping
        capsule(596 + i * 15, 392, 590 + i * 15, 432, 13, BROWN_D)
    # sleepy Zzz drifting up-left
    for (zx, zy, s, a) in ((196, 196, 30, 0.95), (150, 128, 22, 0.75),
                           (118, 74, 15, 0.55)):
        capsule(zx - s, zy - s, zx + s, zy - s, 11, TEAL_D, a)
        capsule(zx + s, zy - s, zx - s, zy + s, 11, TEAL_D, a)
        capsule(zx - s, zy + s, zx + s, zy + s, 11, TEAL_D, a)


def pitcher_and_mug():
    # ---- big ceramic mug, foreground right ----
    ellipse(724, 852, 212, 36, (90, 52, 30), 0.30)          # shadow
    ellipse(724, 836, 196, 34, (255, 250, 238))              # saucer
    ellipse(724, 830, 196, 34, (238, 226, 205))
    ellipse(724, 828, 138, 22, (255, 250, 238))
    # handle behind the body
    ring(902, 726, 62, 78, 30, CORAL, a0=-1.35, a1=1.35)
    ring(902, 726, 62, 78, 12, (255, 255, 255), 0.35, a0=-1.1, a1=0.4)
    ellipse(918, 652, 20, 20, CORAL)
    ellipse(918, 800, 20, 20, CORAL)
    # body: tapered, rounded bottom
    body = []
    for i in range(41):
        t = i / 40
        ang = math.pi * t
        body.append((724 - 178 * math.cos(ang) * (1 - 0.16 * math.sin(ang)),
                     646 + 178 * math.sin(ang) ** 0.9))
    polygon([(546, 646), (902, 646)] + body[::-1], CORAL)
    ellipse(724, 812, 150, 26, CORAL)
    ellipse(622, 716, 34, 74, (255, 255, 255), 0.22, rot=0.12)  # glaze shine
    # polka dots on the mug
    for (dx, dy, r) in ((-110, 96, 15), (-30, 140, 18), (62, 104, 14),
                        (118, 150, 16), (8, 70, 12), (-72, 168, 13)):
        ellipse(724 + dx, 646 + dy, r, r, (255, 250, 238), 0.85)
    # rim + coffee surface
    ellipse(724, 646, 184, 66, (255, 250, 238))
    ellipse(724, 646, 168, 56, COFFEE)
    ellipse(724, 640, 168, 56, COFFEE_L, 0.35)
    ellipse(640, 622, 62, 16, (255, 255, 255), 0.20, rot=-0.15)
    # THE crooked heart: fat left lobe, starved right, leaning tail
    polygon(heart_points(694, 646, 4.55, -0.16, 0.55, yscale=0.55), COFFEE_L)
    polygon(heart_points(694, 644, 4.35, -0.16, 0.55, yscale=0.55), MILK)
    polygon(heart_points(648, 630, 1.3, -0.16, 0.55, yscale=0.55),
            (255, 255, 255), 0.6)
    ellipse(812, 676, 17, 9, MILK, 0.9, rot=0.4)             # stray splodge
    ellipse(618, 668, 11, 6, MILK, 0.85, rot=-0.3)
    capsule(806, 640, 838, 660, 7, MILK, 0.8)                # wobbly trail
    # steam curls
    for sx, ph in ((648, 0), (724, 1), (800, 2)):
        bezier((sx, 566), (sx - 26, 516), (sx + 26, 486), (sx - 6, 430),
               13, (255, 255, 255), 0.75, 50)
    # ---- steel milk pitcher, tilted in the wing ----
    # body as a rotated trapezoid with a spout
    cx, cy, rot = 662, 408, 0.58
    cr, sr = math.cos(rot), math.sin(rot)

    def rp(u, v):
        return (cx + u * cr - v * sr, cy + u * sr + v * cr)

    polygon([rp(-58, -64), rp(58, -64), rp(44, 78), rp(-44, 78)],
            (196, 204, 210))
    polygon([rp(-58, -64), rp(-16, -64), rp(-8, 78), rp(-44, 78)],
            (232, 238, 242))
    polygon([rp(30, -64), rp(58, -64), rp(44, 78), rp(22, 78)],
            (158, 170, 178))
    ellipse(*rp(0, -64), 58, 15, (240, 244, 246), rot=rot)
    ellipse(*rp(0, -64), 47, 11, MILK, rot=rot)
    polygon([rp(52, -70), rp(96, -44), rp(56, -30)], (214, 221, 226))  # spout
    # handle arc on the far side
    hx, hy = rp(-66, 4)
    ring(hx, hy, 34, 46, 13, (158, 170, 178), rot=rot, a0=1.2, a1=5.1)
    # milk stream: a wobbly ribbon from spout to coffee
    sx, sy = rp(92, -42)
    bezier((sx, sy), (sx + 12, sy + 92), (752, 532), (748, 610),
           16, MILK, 0.95, 60)
    bezier((sx, sy), (sx + 12, sy + 92), (752, 532), (748, 610),
           7, (255, 255, 255), 0.95, 60)
    ellipse(748, 616, 24, 8, MILK, 0.9)                      # splash pool
    for (dx, dy, r) in ((-38, -14, 7), (34, -20, 6), (52, 4, 5), (-54, 2, 5)):
        ellipse(724 + dx, 612 + dy, r, r * 1.35, MILK, 0.95)
    # one escaped drop mid-air, heading for the saucer
    ellipse(838, 560, 9, 14, MILK)
    ellipse(852, 640, 12, 6, MILK, 0.9)


def foreground():
    # croissant on a plate, bottom left
    ellipse(150, 918, 128, 26, (90, 52, 30), 0.25)
    ellipse(150, 906, 122, 27, (255, 250, 238))
    ellipse(150, 902, 92, 19, (238, 226, 205))
    for (dx, dy, rx, ry, rot) in ((-64, 6, 34, 24, 0.7), (-32, -12, 40, 30, 0.35),
                                  (6, -20, 44, 34, 0.0), (44, -12, 40, 30, -0.35),
                                  (74, 8, 32, 22, -0.7)):
        ellipse(150 + dx, 884 + dy, rx, ry, (216, 150, 78), rot=rot)
        ellipse(150 + dx - 6, 876 + dy, rx * 0.55, ry * 0.5,
                (238, 186, 110), 0.8, rot=rot)
    # scattered coffee beans
    rng = random.Random(11)
    for _ in range(14):
        bx, by = rng.uniform(300, 980), rng.uniform(884, 986)
        if 540 < bx < 920 and by < 900:
            continue
        rot = rng.uniform(0, math.pi)
        ellipse(bx, by, 15, 10, COFFEE, rot=rot)
        capsule(bx - 11 * math.cos(rot), by - 11 * math.sin(rot),
                bx + 11 * math.cos(rot), by + 11 * math.sin(rot),
                4, (60, 32, 18))
    # sugar cubes by the saucer
    for (sx, sy, rot) in ((508, 906, 0.2), (548, 928, -0.15), (522, 872, 0.45)):
        rrect(sx, sy, 21, 21, 6, (255, 252, 244), rot=rot)
        rrect(sx - 5, sy - 6, 13, 10, 5, (255, 255, 255), rot=rot)
    # gentle vignette
    for y in range(H):
        for x in range(0, W, 4):
            d = math.hypot(x - 512, y - 500) / 760
            if d > 0.72:
                a = (d - 0.72) * 0.55
                for xx in range(x, min(W, x + 4)):
                    blend(xx, y, (120, 64, 36), a)


def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += PX[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    cafe()
    owl()
    pitcher_and_mug()
    foreground()
    out = os.environ.get("ENTRY_OUTPUT", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
