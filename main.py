"""KITE HOSPITAL, No. 7 -- a shopfront that is itself a kite.

The building says what it sells before a word is read: one giant
diamond kite stands on the pavement, its four panels in coral,
teal, gold and plum, patched squares stitched across the tears,
wooden spars crossing at the round window, and a bow tail curling
down to a spool by the door. The name rides a banner across the
middle, the number 7 sits on a plaque beside the door, and the
base reads WE MEND TORN KITES. Nothing is cropped: sky, clouds,
lamp posts and cobbled pavement frame the whole building.
Stdlib-only procedural render, 2x supersampled, deterministic
1024x1024 PNG under 1 MiB; lettering from the glyph table below.
"""

import math
import os
import struct
import zlib

S = 2
W = H = 1024
PW, PH = W * S, H * S
buf = bytearray(PW * PH * 3)

SKY_TOP = (38, 92, 120)
SKY_MID = (96, 160, 178)
SKY_LOW = (248, 205, 150)
CLOUD = (250, 240, 220)
CORAL = (232, 92, 72)
TEAL = (32, 150, 150)
GOLD = (244, 184, 64)
PLUM = (122, 72, 140)
CREAM = (252, 244, 222)
INK = (34, 36, 52)
WOOD = (120, 78, 44)
PAVE = (96, 92, 104)
PAVE_D = (72, 68, 82)
GLASS = (186, 226, 232)


def span(y, x0, x1, c):
    y = int(y)
    if y < 0 or y >= PH:
        return
    x0 = max(0, int(x0))
    x1 = min(PW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * PW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x, y, w, h, c):
    for yy in range(int(y * S), int((y + h) * S)):
        span(yy, x * S, (x + w) * S - 1, c)


def ellipse(cx, cy, rx, ry, c):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = ((yy / S - cy) / ry) ** 2
        if t > 1:
            continue
        dx = rx * math.sqrt(1 - t)
        span(yy, (cx - dx) * S, (cx + dx) * S, c)


def poly(pts, c):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            if (y0 <= y < y1) or (y1 <= y < y0):
                xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * S, xs[i + 1] * S, c)


def line(x0, y0, x1, y1, w, c):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * S))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, w / 2, c)


def dashed(x0, y0, x1, y1, w, c, dash=14):
    total = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(total // dash))
    for i in range(n + 1):
        t0 = i / (n + 0.5)
        t1 = min(1.0, t0 + 0.55 / (n + 0.5))
        line(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0,
             x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1, w, c)


GLYPH = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(1, 4), (3, 4)]],
    "D": [[(0, 0), (0, 6)], [(0, 0), (2.5, 0), (4, 2), (4, 4), (2.5, 6), (0, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 0), (3, 0)], [(2, 0), (2, 6)], [(1, 6), (3, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0, 3.5)], [(1.2, 2.8), (4, 6)]],
    "L": [[(0, 0), (0, 6), (4, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(2, 0), (4, 1.5), (4, 4.5), (2, 6), (0, 4.5), (0, 1.5), (2, 0)]],
    "P": [[(0, 6), (0, 0), (3, 0), (4, 1.5), (3, 3), (0, 3)]],
    "R": [[(0, 6), (0, 0), (3, 0), (4, 1.5), (3, 3), (0, 3)], [(2, 3), (4, 6)]],
    "S": [[(4, 1), (2, 0), (0, 1), (0, 2.5), (4, 3.5), (4, 5), (2, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "W": [[(0, 0), (1, 6), (2, 2), (3, 6), (4, 0)]],
    "7": [[(0, 0), (4, 0), (1.5, 6)]],
    " ": [],
}


def text(x, y, s, h, c, weight=None, align="left"):
    w = weight if weight else max(2.0, h / 7)
    width = len(s) * h * 5 / 6 - h / 6
    if align == "center":
        x -= width / 2
    elif align == "right":
        x -= width
    sc = h / 6
    for ch in s.upper():
        for stroke in GLYPH.get(ch, []):
            for i in range(len(stroke) - 1):
                line(x + stroke[i][0] * sc, y + stroke[i][1] * sc,
                     x + stroke[i + 1][0] * sc, y + stroke[i + 1][1] * sc,
                     w, c)
        x += 5 * sc


def cloud(cx, cy, s):
    ellipse(cx, cy, 70 * s, 30 * s, CLOUD)
    ellipse(cx - 45 * s, cy + 8 * s, 45 * s, 22 * s, CLOUD)
    ellipse(cx + 48 * s, cy + 8 * s, 48 * s, 24 * s, CLOUD)


def patch(cx, cy, s, ang, c):
    pts = []
    for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        pts.append((cx + (dx * math.cos(ang) - dy * math.sin(ang)) * s,
                    cy + (dx * math.sin(ang) + dy * math.cos(ang)) * s))
    poly(pts, c)
    for i in range(4):
        dashed(pts[i][0], pts[i][1], pts[(i + 1) % 4][0],
               pts[(i + 1) % 4][1], 4, INK, 16)


def draw():
    # Sky in three bands, low sun, clouds
    rect(0, 0, W, 300, SKY_TOP)
    rect(0, 300, W, 300, SKY_MID)
    rect(0, 600, W, 264, SKY_LOW)
    ellipse(884, 128, 58, 58, GOLD)
    ellipse(884, 128, 44, 44, (252, 214, 110))
    cloud(150, 120, 1.0)
    cloud(790, 250, 0.8)
    cloud(180, 330, 0.7)
    # Pavement with cobbles
    rect(0, 864, W, 160, PAVE)
    rect(0, 864, W, 10, PAVE_D)
    for row, yy in enumerate((906, 950, 992)):
        for xx in range(40 + (row % 2) * 55, W, 110):
            ellipse(xx, yy, 46, 15, PAVE_D)
    # Lamp posts
    for lx in (104, 920):
        line(lx, 864, lx, 560, 10, INK)
        ellipse(lx, 536, 26, 26, GOLD)
        ellipse(lx, 536, 16, 16, CREAM)
        rect(lx - 22, 850, 44, 14, INK)
    # Shop base (trapezoid wall the kite stands on)
    poly([(292, 864), (732, 864), (664, 636), (360, 636)], CREAM)
    poly([(292, 864), (732, 864), (724, 830), (300, 830)], (232, 214, 180))
    # The kite itself: four panels
    top, left, right, bottom, mid = (512, 92), (192, 424), (832, 424), \
        (512, 706), (512, 424)
    poly([top, left, mid], CORAL)
    poly([top, mid, right], TEAL)
    poly([left, bottom, mid], GOLD)
    poly([mid, bottom, right], PLUM)
    # Spars and outline
    line(top[0], top[1], bottom[0], bottom[1], 11, WOOD)
    line(left[0], left[1], right[0], right[1], 11, WOOD)
    for a, b in ((top, left), (left, bottom), (bottom, right), (right, top)):
        line(a[0], a[1], b[0], b[1], 9, INK)
    # Stitched patches over the tears
    patch(348, 322, 44, 0.4, CREAM)
    patch(676, 306, 36, -0.3, GOLD)
    patch(392, 548, 38, -0.35, TEAL)
    patch(648, 556, 42, 0.3, CORAL)
    # Round window with a little kite inside
    ellipse(512, 318, 70, 70, WOOD)
    ellipse(512, 318, 58, 58, GLASS)
    poly([(512, 272), (478, 318), (512, 364)], CORAL)
    poly([(512, 272), (546, 318), (512, 364)], GOLD)
    line(512, 272, 512, 364, 5, WOOD)
    # Banner with the shop's name
    rect(226, 448, 572, 104, CREAM)
    rect(226, 448, 572, 8, INK)
    rect(226, 544, 572, 8, INK)
    text(512, 462, "KITE HOSPITAL", 46, INK, 7, "center")
    text(512, 518, "WE MEND TORN KITES", 24, CORAL, 3.6, "center")
    # Tail of bows curling down the left side
    prev = left
    for i in range(1, 15):
        t = i / 14
        x = 192 - 96 * math.sin(math.pi * t) + 30 * t
        y = 424 + 424 * t
        line(prev[0], prev[1], x, y, 5, INK)
        if i % 2 == 0:
            c = (CORAL, TEAL, GOLD, PLUM)[(i // 2) % 4]
            poly([(x, y), (x - 34, y - 18), (x - 34, y + 18)], c)
            poly([(x, y), (x + 34, y - 18), (x + 34, y + 18)], c)
            ellipse(x, y, 8, 8, INK)
        prev = (x, y)
    # Door, awning, windows, number plaque
    for i in range(6):
        c = CORAL if i % 2 == 0 else CREAM
        poly([(440 + i * 24, 676), (464 + i * 24, 676),
              (472 + i * 24, 716), (432 + i * 24, 716)], c)
    rect(462, 716, 100, 148, TEAL)
    ellipse(512, 716, 50, 34, TEAL)
    rect(478, 736, 68, 84, GLASS)
    line(512, 736, 512, 820, 6, WOOD)
    ellipse(544, 838, 8, 8, GOLD)
    for wx in (384, 640):
        rect(wx - 42, 724, 84, 96, WOOD)
        rect(wx - 32, 734, 64, 76, GLASS)
        poly([(wx, 748), (wx - 20, 772), (wx, 796)], CORAL)
        poly([(wx, 748), (wx + 20, 772), (wx, 796)], GOLD)
    rect(580, 700, 66, 66, INK)
    text(613, 712, "7", 44, CREAM, 7, "center")
    # Spool of string and planters by the door
    line(832, 424, 700, 806, 4, CREAM)
    rect(668, 792, 64, 56, WOOD)
    rect(660, 782, 80, 14, WOOD)
    rect(660, 844, 80, 14, WOOD)
    for yy in (806, 820, 834):
        line(672, yy, 728, yy, 6, CORAL)
    for px in (330, 694):
        poly([(px - 44, 864), (px + 44, 864), (px + 32, 820),
              (px - 32, 820)], CORAL)
        for dx, c in ((-24, GOLD), (0, PLUM), (24, CORAL)):
            ellipse(px + dx, 806, 15, 15, c)
            ellipse(px + dx, 806, 6, 6, CREAM)


def png_bytes():
    raw = bytearray()
    for yy in range(H):
        raw.append(0)
        for xx in range(W):
            r = g = b = 0
            for dy in range(S):
                base = ((yy * S + dy) * PW + xx * S) * 3
                for dx in range(S):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = S * S
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw()
    data = png_bytes()
    assert len(data) <= 1024 * 1024, len(data)
    os.makedirs("/output", exist_ok=True)
    with open("/output/entry.png", "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
