# SPDX-License-Identifier: MIT
"""Sofa Fluff Denial — deterministic offline cartoon, pure stdlib.

Draws a proud golden retriever sitting amid exploded sofa-cushion fluff,
pretending nothing happened. Renders at 2x and box-downsamples to a
1024x1024 PNG written to /output/entry.png (or ./entry.png locally).
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
OUT = 1024
buf = bytearray(W * H * 3)


def C(hexstr):
    return (int(hexstr[1:3], 16), int(hexstr[3:5], 16), int(hexstr[5:7], 16))


# palette
INK = C("#4a2c1a")
WALL_T, WALL_B = C("#f7e3c2"), C("#eecfa3")
FLOOR_T, FLOOR_B = C("#b97a4b"), C("#8a552f")
RUG, RUG_D = C("#d96f5a"), C("#b9503d")
SOFA, SOFA_D, SOFA_L = C("#2e7f86"), C("#1f5c63"), C("#45a3ab")
TEAR = C("#173f45")
FLUFF, FLUFF_S = C("#fffaf0"), C("#e8dcc4")
GOLD, GOLD_D, GOLD_L = C("#e8a94e"), C("#c47f2e"), C("#f7cd85")
CREAM = C("#fbe8c4")
NOSE = C("#3a2418")
PINK = C("#ef9a9a")
WHITE = C("#ffffff")


def px(x, y, col):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(col)


def span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0); x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    x, y, w, h = int(x * S), int(y * S), int(w * S), int(h * S)
    for yy in range(y, y + h):
        span(yy, x, x + w - 1, col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    if rot == 0.0:
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            span(yy, int(cx - dx), int(cx + dx), col)
        return
    ca, sa = math.cos(rot), math.sin(rot)
    R = max(rx, ry)
    for yy in range(int(cy - R), int(cy + R) + 1):
        for xx in range(int(cx - R), int(cx + R) + 1):
            dx, dy = xx - cx, yy - cy
            u = (dx * ca + dy * sa) / rx
            v = (-dx * sa + dy * ca) / ry
            if u * u + v * v <= 1.0:
                px(xx, yy, col)


def poly(pts, col):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]; x1, y1 = pts[(i + 1) % n]
            if (y0 <= yy < y1) or (y1 <= yy < y0):
                xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), col)


def disc(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def line(x0, y0, x1, y1, wdt, col):
    d = max(abs(x1 - x0), abs(y1 - y0))
    steps = max(2, int(d * S / 2))
    for i in range(steps + 1):
        t = i / steps
        disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, wdt / 2, col)


def path(pts, wdt, col, close=False):
    seq = list(pts) + ([pts[0]] if close else [])
    for a, b in zip(seq, seq[1:]):
        line(a[0], a[1], b[0], b[1], wdt, col)


def bez(p0, p1, p2, p3, wdt, col):
    prev = p0
    for i in range(1, 41):
        t = i / 40
        mt = 1 - t
        x = mt**3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t**3 * p3[0]
        y = mt**3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t**3 * p3[1]
        line(prev[0], prev[1], x, y, wdt, col)
        prev = (x, y)


def ellipse_outline(cx, cy, rx, ry, wdt, col, rot=0.0, a0=0.0, a1=2 * math.pi):
    steps = max(24, int(max(rx, ry) * abs(a1 - a0)))
    prev = None
    ca, sa = math.cos(rot), math.sin(rot)
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        u, v = rx * math.cos(a), ry * math.sin(a)
        pt = (cx + u * ca - v * sa, cy + u * sa + v * ca)
        if prev:
            line(prev[0], prev[1], pt[0], pt[1], wdt, col)
        prev = pt


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in [(x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)]:
        disc(cx, cy, r, col)


def rrect_outline(x, y, w, h, r, wdt, col):
    line(x + r, y, x + w - r, y, wdt, col)
    line(x + r, y + h, x + w - r, y + h, wdt, col)
    line(x, y + r, x, y + h - r, wdt, col)
    line(x + w, y + r, x + w, y + h - r, wdt, col)
    for cx, cy, a0 in [(x + w - r, y + r, -math.pi / 2), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, math.pi / 2), (x + r, y + r, math.pi)]:
        ellipse_outline(cx, cy, r, r, wdt, col, a0=a0, a1=a0 + math.pi / 2)


def grad(y0, y1, top, bot):
    for yy in range(int(y0 * S), int(y1 * S)):
        t = (yy / S - y0) / max(1, y1 - y0)
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        span(yy, 0, W - 1, col)


def fluff(cx, cy, r, seed=0):
    """One cloud-like puff of cushion stuffing with a soft outline."""
    bumps = [(0, 0, 1.0), (-0.62, 0.18, 0.66), (0.62, 0.15, 0.7),
             (-0.3, -0.42, 0.62), (0.34, -0.4, 0.6), (0.05, 0.42, 0.72)]
    for dx, dy, k in bumps:
        disc(cx + dx * r, cy + dy * r + r * 0.10, r * k, FLUFF_S)
    for dx, dy, k in bumps:
        disc(cx + dx * r, cy + dy * r, r * k, FLUFF)
    # a few fibre squiggles
    for j in range(3):
        a = seed * 1.7 + j * 2.1
        sx, sy = cx + math.cos(a) * r * 0.45, cy + math.sin(a) * r * 0.32
        bez((sx - r * 0.22, sy), (sx - r * 0.05, sy - r * 0.18),
            (sx + r * 0.08, sy + r * 0.14), (sx + r * 0.24, sy - r * 0.05),
            max(2.2, r * 0.07), FLUFF_S)


def room():
    grad(0, 700, WALL_T, WALL_B)
    grad(700, 1024, FLOOR_T, FLOOR_B)
    # skirting + floor boards
    rect(0, 688, 1024, 14, C("#fff3da"))
    for i, y in enumerate(range(730, 1024, 52)):
        line(0, y, 1024, y, 3, C("#7c4a28"))
        for x in range((i * 173) % 340, 1024, 340):
            line(x, y, x - 14, y + 52, 3, C("#7c4a28"))
    # wall panels
    for x in (56, 356, 656):
        rrect_outline(x, 70, 250, 470, 18, 4, C("#e3bd8a"))
    # crooked framed portrait of a very innocent dog (tilted by the blast)
    cx, cy, ang = 178, 205, -0.14
    ca, sa = math.cos(ang), math.sin(ang)
    def rot(pts):
        return [(cx + (x - cx) * ca - (y - cy) * sa,
                 cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]
    poly(rot([(96, 118), (260, 118), (260, 292), (96, 292)]), C("#8a552f"))
    poly(rot([(110, 132), (246, 132), (246, 278), (110, 278)]), C("#fdf3dc"))
    # mini dog in frame
    ellipse(cx, cy + 38, 34, 30, GOLD)
    ellipse(cx - 34, cy + 22, 13, 30, GOLD_D, rot=0.25)
    ellipse(cx + 34, cy + 22, 13, 30, GOLD_D, rot=-0.25)
    ellipse(cx, cy + 52, 19, 14, CREAM)
    disc(cx - 13, cy + 28, 4.5, INK); disc(cx + 13, cy + 28, 4.5, INK)
    ellipse(cx, cy + 46, 8, 6, NOSE)
    # rug
    ellipse(512, 888, 452, 118, RUG_D)
    ellipse(512, 880, 452, 118, RUG)
    ellipse_outline(512, 880, 398, 94, 6, C("#f0a58e"))
    ellipse_outline(512, 880, 300, 66, 5, C("#f0a58e"))


def sofa():
    # shadow
    ellipse(500, 742, 420, 40, C("#6e4526"))
    # legs
    for x in (150, 830):
        poly([(x, 690), (x + 34, 690), (x + 26, 744), (x + 6, 744)], C("#5d3a20"))
    # back
    rrect(118, 318, 788, 300, 70, SOFA_D)
    rrect(134, 332, 756, 272, 58, SOFA)
    # back cushions: left intact, right exploded
    rrect(168, 356, 300, 218, 44, SOFA_L)
    rrect_outline(168, 356, 300, 218, 44, 6, SOFA_D)
    for bx, by in [(250, 430), (386, 430), (250, 510), (386, 510)]:
        disc(bx, by, 9, SOFA_D)
    # right cushion: torn shell with a jagged hole
    rrect(500, 356, 330, 218, 44, SOFA_L)
    rrect_outline(500, 356, 330, 218, 44, 6, SOFA_D)
    hole = [(600, 392), (652, 430), (706, 398), (724, 462), (788, 452),
            (756, 512), (800, 548), (716, 566), (668, 532), (606, 566),
            (584, 500), (540, 528), (556, 452), (528, 420)]
    poly(hole, TEAR)
    path(hole, 7, INK, close=True)
    # fabric flaps peeling back from the hole
    poly([(600, 392), (652, 430), (606, 452), (566, 410)], SOFA)
    path([(600, 392), (652, 430), (606, 452), (566, 410)], 5, INK, close=True)
    poly([(788, 452), (756, 512), (806, 512), (824, 466)], SOFA)
    path([(788, 452), (756, 512), (806, 512), (824, 466)], 5, INK, close=True)
    poly([(716, 566), (668, 532), (660, 588), (722, 600)], SOFA_D)
    # seat cushions
    rrect(168, 566, 318, 118, 36, SOFA_L)
    rrect_outline(168, 566, 318, 118, 36, 6, SOFA_D)
    rrect(500, 566, 330, 118, 36, C("#3b969e"))
    rrect_outline(500, 566, 330, 118, 36, 6, SOFA_D)
    # base + arms
    rrect(118, 648, 788, 62, 26, SOFA_D)
    rrect(96, 452, 118, 252, 52, SOFA)
    rrect_outline(96, 452, 118, 252, 52, 6, SOFA_D)
    ellipse(155, 470, 52, 34, SOFA_L)
    rrect(810, 452, 118, 252, 52, SOFA)
    rrect_outline(810, 452, 118, 252, 52, 6, SOFA_D)
    ellipse(869, 470, 52, 34, SOFA_L)
    # stuffing erupting from the hole + draped over the arm
    for cx, cy, r, sd in [(676, 508, 44, 1), (614, 478, 28, 2), (744, 474, 30, 3),
                          (656, 552, 32, 4), (736, 544, 28, 5), (800, 512, 30, 7),
                          (716, 420, 26, 8)]:
        fluff(cx, cy, r, sd)
    # springs popping out of the wreck
    for sx, sy, ph in [(618, 452, 0), (712, 486, 2)]:
        pts = [(sx + 16 * math.sin(ph + i * 1.15), sy - i * 11) for i in range(7)]
        path(pts, 5, C("#9aa3a8"))


def dog():
    cx = 430  # dog centre x; sofa wreck is to his left (viewer right)
    # tail sweeping out to the right, wag arcs
    bez((cx + 120, 852), (cx + 300, 880), (cx + 330, 790), (cx + 262, 736), 64, GOLD_D)
    bez((cx + 120, 852), (cx + 300, 880), (cx + 330, 790), (cx + 262, 736), 44, GOLD)
    bez((cx + 150, 838), (cx + 282, 852), (cx + 302, 792), (cx + 252, 752), 20, GOLD_L)
    for r in (58, 88):
        ellipse_outline(cx + 262, 736, r, r * 0.8, 6, C("#c98d54"),
                        a0=-0.5, a1=0.9)
    # haunches
    ellipse(cx - 128, 820, 104, 108, GOLD_D)
    ellipse(cx + 128, 820, 104, 108, GOLD_D)
    ellipse(cx - 122, 812, 92, 98, GOLD)
    ellipse(cx + 122, 812, 92, 98, GOLD)
    ellipse_outline(cx - 122, 812, 92, 98, 6, INK, a0=2.4, a1=5.6)
    ellipse_outline(cx + 122, 812, 92, 98, 6, INK, a0=-0.4, a1=2.8)
    # torso: proud, chest out
    ellipse(cx, 690, 138, 205, GOLD)
    poly([(cx - 120, 880), (cx - 138, 660), (cx + 138, 660), (cx + 120, 880)], GOLD)
    bez((cx - 96, 522), (cx - 146, 600), (cx - 140, 760), (cx - 118, 880), 6, INK)
    bez((cx + 96, 522), (cx + 146, 600), (cx + 140, 760), (cx + 118, 880), 6, INK)
    # cream chest ruff (zigzag bib)
    bib = [(cx - 58, 536), (cx - 66, 620), (cx - 52, 700), (cx - 34, 762),
           (cx - 44, 790), (cx, 836), (cx + 44, 790), (cx + 34, 762),
           (cx + 52, 700), (cx + 66, 620), (cx + 58, 536), (cx + 28, 518),
           (cx, 544), (cx - 28, 518)]
    poly(bib, CREAM)
    # front legs, perfectly parallel, paws together = "I did nothing"
    for dx in (-52, 52):
        rrect(cx + dx - 30, 706, 60, 190, 28, C("#f0b95e"))
        line(cx + dx - 30, 756, cx + dx - 30, 868, 6, INK)
        line(cx + dx + 30, 756, cx + dx + 30, 868, 6, INK)
        ellipse(cx + dx, 902, 44, 26, GOLD_L)
        ellipse_outline(cx + dx, 902, 44, 26, 6, INK, a0=0.15, a1=math.pi - 0.15)
        for t in (-16, 0, 16):
            line(cx + dx + t, 890, cx + dx + t, 908, 5, INK)
    # hind paws peeking out
    for dx in (-168, 168):
        ellipse(cx + dx, 908, 52, 26, GOLD_L)
        ellipse_outline(cx + dx, 908, 52, 26, 6, INK, a0=0.15, a1=math.pi - 0.15)
        for t in (-18, 0, 18):
            line(cx + dx + t, 896, cx + dx + t, 914, 5, INK)
    # ears: long wavy, behind head
    for sgn in (-1, 1):
        ear = [(cx + sgn * 92, 300), (cx + sgn * 168, 330), (cx + sgn * 176, 452),
               (cx + sgn * 140, 540), (cx + sgn * 108, 496), (cx + sgn * 128, 452),
               (cx + sgn * 100, 420)]
        poly(ear, GOLD_D)
        path(ear, 6, INK, close=True)
        bez((cx + sgn * 128, 360), (cx + sgn * 148, 430),
            (cx + sgn * 132, 480), (cx + sgn * 124, 512), 7, C("#a86a24"))
    # head, held high
    ellipse(cx, 392, 138, 124, GOLD)
    ellipse_outline(cx, 392, 138, 124, 7, INK)
    # forehead tuft
    poly([(cx - 44, 286), (cx - 18, 258), (cx + 2, 282), (cx + 26, 254),
          (cx + 40, 286), (cx + 12, 272), (cx - 14, 274)], GOLD_L)
    path([(cx - 44, 286), (cx - 18, 258), (cx + 2, 282), (cx + 26, 254),
          (cx + 40, 286)], 5, INK)
    # cheeks + muzzle
    ellipse(cx - 78, 452, 52, 44, GOLD_L)
    ellipse(cx + 78, 452, 52, 44, GOLD_L)
    ellipse(cx, 466, 76, 56, CREAM)
    ellipse_outline(cx, 466, 76, 56, 5, C("#d9a55c"), a0=0.3, a1=math.pi - 0.3)
    # nose
    ellipse(cx, 436, 34, 25, NOSE)
    ellipse(cx - 12, 427, 11, 7, C("#7a5a44"))
    line(cx, 460,  cx, 480, 6, INK)
    # smug asymmetric smile, chin up
    bez((cx, 480), (cx - 26, 502), (cx - 52, 500), (cx - 62, 484), 7, INK)
    bez((cx, 480), (cx + 30, 506), (cx + 62, 502), (cx + 74, 478), 7, INK)
    disc(cx + 74, 478, 5, INK)
    # tongue tip peeking, very pleased with himself
    poly([(cx + 18, 498), (cx + 48, 500), (cx + 44, 532), (cx + 24, 530)], PINK)
    path([(cx + 18, 498), (cx + 48, 500), (cx + 44, 532), (cx + 24, 530)], 5, INK, close=True)
    line(cx + 33, 504, cx + 33, 526, 4, C("#d96f7a"))
    # eyes: big, looking up-and-away (toward the wreck? never)
    for dx in (-58, 58):
        ellipse(cx + dx, 384, 27, 31, WHITE)
        ellipse_outline(cx + dx, 384, 27, 31, 6, INK)
        disc(cx + dx - 11, 374, 13, INK)          # pupils averted up-left
        disc(cx + dx - 15, 369, 4.5, WHITE)
    # raised innocent brows
    bez((cx - 92, 336), (cx - 66, 318), (cx - 36, 318), (cx - 24, 332), 9, GOLD_D)
    bez((cx + 24, 328), (cx + 40, 310), (cx + 72, 310), (cx + 94, 328), 9, GOLD_D)
    # blush
    ellipse(cx - 104, 442, 22, 13, C("#f2b183"))
    ellipse(cx + 104, 442, 22, 13, C("#f2b183"))
    # evidence he cannot explain: fluff on head, ear, nose, chest
    fluff(cx - 66, 282, 30, 11)
    fluff(cx + 148, 470, 26, 12)
    fluff(cx + 30, 428, 17, 13)
    fluff(cx - 88, 640, 24, 14)
    # tilted halo, slipping
    ellipse_outline(cx + 6, 208, 74, 20, 13, C("#f6c945"), rot=-0.16)
    ellipse_outline(cx + 6, 208, 74, 20, 5, C("#ffe9a8"), rot=-0.16)


# tiny stroke font for the speech bubble: each glyph is polylines on a 4x6 grid
GLYPH = {
    "W": [[(0, 0), (1, 6), (2, 2), (3, 6), (4, 0)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "O": [[(1, 0), (3, 0), (4, 1.5), (4, 4.5), (3, 6), (1, 6), (0, 4.5), (0, 1.5), (1, 0)]],
    "M": [[(0, 6), (0, 0), (2, 3.4), (4, 0), (4, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.2, 3)]],
    ",": [[(-0.7, 5), (-1.3, 6.6)]],
    "?": [[(0.6, 1.2), (1.6, 0.2), (3.2, 0.4), (3.8, 1.8), (2, 3.4), (2, 4.4)],
          [(2, 6), (2.01, 6)]],
    " ": [],
}


def text(s, x, y, scale, col, wdt=9):
    for ch in s:
        for stroke in GLYPH[ch]:
            path([(x + gx * scale, y + gy * scale) for gx, gy in stroke], wdt, col)
        x += 5.4 * scale


def bubble():
    # speech bubble top-right of the dog's head
    poly([(560, 300), (512, 356), (606, 330)], WHITE)
    path([(560, 300), (512, 356)], 6, INK)
    path([(512, 356), (606, 330)], 6, INK)
    rrect(548, 104, 392, 224, 58, WHITE)
    rrect_outline(548, 104, 392, 224, 58, 7, INK)
    text("WHO,", 604, 138, 13, INK, 10)
    text("ME?", 640, 232, 13, INK, 10)


def scatter():
    # airborne fluff drifting across the room
    for cx, cy, r, sd in [(210, 420, 34, 21), (300, 300, 26, 22), (150, 560, 40, 23),
                          (880, 620, 36, 24), (760, 250, 28, 25), (96, 330, 24, 26),
                          (940, 430, 26, 27), (540, 210, 22, 28)]:
        fluff(cx, cy, r, sd)
    # fluff drifts piled on the rug and floor
    for cx, cy, r, sd in [(158, 862, 54, 31), (252, 946, 58, 32), (726, 946, 60, 33),
                          (874, 856, 54, 34), (640, 852, 40, 35), (82, 956, 48, 36),
                          (946, 956, 50, 37), (500, 972, 52, 38), (222, 778, 38, 39),
                          (822, 764, 40, 40)]:
        fluff(cx, cy, r, sd)
    # one torn fabric scrap on the rug, teal, damning
    poly([(664, 868), (724, 850), (746, 888), (700, 912), (662, 896)], SOFA)
    path([(664, 868), (724, 850), (746, 888), (700, 912), (662, 896)], 5, INK, close=True)
    fluff(704, 878, 22, 41)


def save(path_out):
    # box downsample 2x -> 1024, then write PNG with zlib (stdlib only)
    raw = bytearray()
    for y in range(OUT):
        raw.append(0)
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        for x in range(OUT):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for k in range(3):
                raw.append((buf[i0 + k] + buf[i0 + 3 + k] +
                            buf[i1 + k] + buf[i1 + 3 + k] + 2) // 4)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path_out, "wb") as f:
        f.write(png)
    return len(png)


def main():
    room()
    sofa()
    scatter_back = [(250, 716, 46, 51), (700, 724, 52, 52)]
    for cx, cy, r, sd in scatter_back:
        fluff(cx, cy, r, sd)
    dog()
    scatter()
    bubble()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    n = save(out)
    print(f"wrote {out} {n} bytes 1024x1024")


if __name__ == "__main__":
    main()
