#!/usr/bin/env python3
"""The Cat Is Innocent.

One-frame gag: a haloed cat sits in perfect, eyes-closed serenity with its
front paws pressed together like a saint -- while the goldfish it has just
fished out of the (now empty) bowl beside it sits dripping on top of its
head, staring straight at the viewer.  No caption, one clue, readable at
thumbnail size: grey cat, huge orange fish, empty blue bowl.

Pure stdlib: shapes are rasterised into a supersampled buffer and written
as a PNG with zlib + struct.  Deterministic -- no randomness anywhere.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor, box-downsampled at the end
SW, SH = W * SS, H * SS

# ---------------------------------------------------------------- palette
INK    = (38, 42, 66)       # outline navy
WALL   = (247, 231, 196)    # warm cream
ARCH   = (255, 246, 220)    # pale stage arch behind the cat
FLOOR  = (23, 112, 110)     # deep teal
RUG    = (214, 84, 74)      # coral red
RUG_IN = (232, 122, 96)
CAT    = (62, 72, 94)       # slate grey (so the orange fish pops)
CAT_DK = (46, 54, 74)
CREAM  = (250, 240, 220)
PINK   = (244, 143, 160)
FISH   = (255, 138, 30)     # vivid goldfish orange
FISH_DK = (230, 102, 18)
GOLD   = (255, 199, 44)     # halo
GLASS  = (191, 232, 242)
WATER  = (74, 178, 214)
DROP   = (64, 160, 210)
WOOD   = (146, 92, 58)
WOOD_DK = (116, 70, 42)
WHITE  = (255, 255, 255)

buf = bytearray(SW * SH * 3)


def put(x, y, color):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        buf[i:i + 3] = bytes(color)


def fill_rect(x0, y0, x1, y1, color):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    x0, x1 = max(0, x0), min(SW, x1)
    row = bytes(color) * max(0, x1 - x0)
    for y in range(max(0, y0), min(SH, y1)):
        i = (y * SW + x0) * 3
        buf[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color, outline=None, ow=7):
    """Filled ellipse, optionally with a bold ink outline."""
    if outline is not None:
        ellipse(cx, cy, rx + ow, ry + ow, outline)
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    x0, x1 = max(0, int(cx - rx)), min(SW - 1, int(cx + rx))
    y0, y1 = max(0, int(cy - ry)), min(SH - 1, int(cy + ry))
    row_bytes = bytes(color)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        xa, xb = max(x0, int(cx - dx)), min(x1, int(cx + dx))
        i = (y * SW + xa) * 3
        n = xb - xa + 1
        buf[i:i + 3 * n] = row_bytes * n


def ring(cx, cy, rx, ry, color, width):
    """Ellipse outline only (halo, bowl rim)."""
    cx, cy, rx, ry, width = cx * SS, cy * SS, rx * SS, ry * SS, width * SS
    x0, x1 = max(0, int(cx - rx - width)), min(SW - 1, int(cx + rx + width))
    y0, y1 = max(0, int(cy - ry - width)), min(SH - 1, int(cy + ry + width))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
            if abs(d - 1.0) * min(rx, ry) <= width / 2:
                put(x, y, color)


def polygon(points, color, outline=None, ow=7):
    """Filled polygon via scanline spans, optional thick outline."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(SH - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x_a, y_a = pts[i]
            x_b, y_b = pts[(i + 1) % n]
            if (y_a <= y < y_b) or (y_b <= y < y_a):
                xs.append(x_a + (y - y_a) * (x_b - x_a) / (y_b - y_a))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            xa, xb = max(0, int(xs[i])), min(SW - 1, int(xs[i + 1]))
            if xb >= xa:
                j = (y * SW + xa) * 3
                buf[j:j + 3 * (xb - xa + 1)] = bytes(color) * (xb - xa + 1)
    if outline is not None:
        for i in range(n):
            x_a, y_a = points[i]
            x_b, y_b = points[(i + 1) % n]
            capsule(x_a, y_a, x_b, y_b, ow, outline)


def capsule(x0, y0, x1, y1, width, color):
    """Thick round-capped line segment."""
    x0, y0, x1, y1, width = x0 * SS, y0 * SS, x1 * SS, y1 * SS, width * SS
    r = width / 2
    xa, xb = int(min(x0, x1) - r), int(max(x0, x1) + r)
    ya, yb = int(min(y0, y1) - r), int(max(y0, y1) + r)
    dx, dy = x1 - x0, y1 - y0
    length2 = dx * dx + dy * dy or 1.0
    for y in range(max(0, ya), min(SH - 1, yb) + 1):
        for x in range(max(0, xa), min(SW - 1, xb) + 1):
            t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / length2))
            px, py = x0 + t * dx, y0 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                put(x, y, color)


def arc(cx, cy, r, a0, a1, width, color):
    """Circular arc stroke; angles in degrees, 0 = east, going clockwise."""
    steps = max(24, int(abs(a1 - a0) * 2))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + r * math.cos(a), cy + r * math.sin(a))
        if prev is not None:
            capsule(prev[0], prev[1], p[0], p[1], width, color)
        prev = p


def drop(cx, cy, s):
    """A water droplet: circle with a pointed top."""
    polygon([(cx, cy - 1.7 * s), (cx - 0.72 * s, cy + 0.25 * s),
             (cx + 0.72 * s, cy + 0.25 * s)], DROP)
    ellipse(cx, cy + 0.3 * s, 0.78 * s, 0.78 * s, DROP)
    ellipse(cx - 0.25 * s, cy + 0.05 * s, 0.2 * s, 0.3 * s, WHITE)


# ---------------------------------------------------------------- scene
def background():
    fill_rect(0, 0, W, 712, WALL)
    fill_rect(0, 712, W, H, FLOOR)
    fill_rect(0, 700, W, 716, INK)                    # skirting line
    ellipse(648, 452, 352, 372, ARCH)                 # stage arch
    ring(648, 452, 352, 372, (238, 205, 150), 10)
    ellipse(612, 892, 392, 96, RUG, outline=INK, ow=6)
    ellipse(612, 892, 322, 70, RUG_IN)
    ellipse(612, 892, 240, 46, RUG)


def fishbowl():
    """The empty bowl on its stand -- where the fish used to live."""
    # stand
    fill_rect(84, 648, 348, 682, WOOD)
    fill_rect(84, 648, 348, 660, WOOD_DK)
    polygon([(104, 682), (140, 682), (128, 880), (96, 880)], WOOD, INK, 5)
    polygon([(292, 682), (328, 682), (336, 880), (304, 880)], WOOD, INK, 5)
    fill_rect(96, 856, 336, 880, WOOD_DK)
    # bowl glass
    ellipse(216, 520, 138, 130, GLASS, outline=INK, ow=7)
    # remaining water, sloshing low -- fish is gone
    ellipse(216, 576, 118, 74, WATER)
    ellipse(150, 512, 66, 20, WATER)
    ellipse(282, 512, 66, 20, WATER)
    fill_rect(98, 470, 334, 514, GLASS)               # level the water top
    ellipse(150, 512, 66, 20, WATER)                  # redraw slosh humps
    ellipse(282, 512, 66, 20, WATER)
    ring(216, 520, 138, 130, INK, 13)
    # rim
    ellipse(216, 404, 104, 26, GLASS, outline=INK, ow=6)
    ellipse(216, 404, 82, 16, WATER)
    # bubbles + glass highlight
    for bx, by, br in [(168, 560, 10), (196, 592, 7), (258, 552, 8)]:
        ring(bx, by, br, br, WHITE, 4)
    arc(216, 520, 108, 130, 205, 13, WHITE)
    # splash drops escaping the bowl toward the cat
    drop(372, 430, 13)
    drop(420, 372, 10)
    drop(360, 520, 9)


def cat_body():
    # haunches + pear body
    ellipse(452, 812, 104, 118, CAT, outline=INK, ow=7)
    ellipse(844, 812, 104, 118, CAT, outline=INK, ow=7)
    ellipse(648, 700, 232, 252, CAT, outline=INK, ow=7)
    ellipse(648, 744, 138, 184, CREAM)                # belly
    # tail wrapped neatly around the base in front, cream tip -- the pose
    # of a cat who has definitely been sitting here, doing nothing, all day
    pts = []
    for i in range(41):
        a = math.radians(-14 + i * (196 / 40))
        pts.append((648 + 296 * math.cos(a), 836 + 104 * math.sin(a)))
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        capsule(x0, y0, x1, y1, 60, INK)
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        capsule(x0, y0, x1, y1, 44, CAT)
    capsule(pts[8][0], pts[8][1], pts[11][0], pts[11][1], 44, CAT_DK)
    capsule(pts[33][0], pts[33][1], pts[36][0], pts[36][1], 44, CAT_DK)
    capsule(pts[37][0], pts[37][1], pts[40][0], pts[40][1], 44, CREAM)
    # front legs pressed together in prayer-like innocence
    capsule(612, 700, 606, 884, 66, INK)
    capsule(684, 700, 690, 884, 66, INK)
    capsule(612, 700, 606, 884, 50, CAT)
    capsule(684, 700, 690, 884, 50, CAT)
    ellipse(604, 902, 52, 34, CREAM, outline=INK, ow=6)   # paws, side by side
    ellipse(692, 902, 52, 34, CREAM, outline=INK, ow=6)
    capsule(588, 884, 588, 912, 6, INK)               # toe lines
    capsule(620, 884, 620, 912, 6, INK)
    capsule(676, 884, 676, 912, 6, INK)
    capsule(708, 884, 708, 912, 6, INK)
    # hind feet peeking out
    ellipse(470, 918, 72, 32, CAT, outline=INK, ow=6)
    ellipse(826, 918, 72, 32, CAT, outline=INK, ow=6)


def cat_head():
    # ears, splayed wide so their tips clear the fish parked between them
    polygon([(492, 348), (446, 152), (624, 262)], CAT, INK, 7)
    polygon([(804, 348), (850, 152), (672, 262)], CAT, INK, 7)
    polygon([(500, 312), (478, 198), (578, 268)], PINK)
    polygon([(796, 312), (818, 198), (718, 268)], PINK)
    # head
    ellipse(648, 408, 196, 178, CAT, outline=INK, ow=7)
    # serene closed eyes -- downward arcs, a little too calm
    arc(566, 398, 40, 15, 165, 13, INK)
    arc(730, 398, 40, 15, 165, 13, INK)
    # cream muzzle, pink nose, tiny contented mouth
    ellipse(648, 492, 104, 66, CREAM)
    polygon([(626, 462), (670, 462), (648, 488)], PINK, INK, 5)
    arc(624, 492, 24, 0, 130, 8, INK)
    arc(672, 492, 24, 50, 180, 8, INK)
    # blush cheeks
    ellipse(512, 478, 34, 20, PINK)
    ellipse(784, 478, 34, 20, PINK)
    # whiskers
    for (x0, y0, x1, y1) in [(540, 478, 424, 452), (542, 502, 430, 504),
                             (756, 478, 872, 452), (754, 502, 866, 504)]:
        capsule(x0, y0, x1, y1, 7, INK)


def fish_on_head():
    """THE clue: the goldfish, alive and dripping, parked on the cat's head."""
    cx, cy, rx, ry, tilt = 648, 196, 158, 76, math.radians(-9)
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)

    def rot(x, y):
        return (cx + x * cos_t - y * sin_t, cy + x * sin_t + y * cos_t)

    # tail fin (left, behind body)
    tail = [rot(-128, 0), rot(-216, -72), rot(-196, 0), rot(-216, 72)]
    polygon(tail, FISH_DK, INK, 7)
    # top + bottom fins
    polygon([rot(-30, -62), rot(46, -104), rot(88, -54)], FISH_DK, INK, 6)
    polygon([rot(-6, 64), rot(52, 104), rot(92, 52)], FISH_DK, INK, 6)
    # body: rotated ellipse rasterised in its own bounding box
    for layer, (grow, color) in enumerate([(8, INK), (0, FISH)]):
        ex, ey = rx + grow, ry + grow
        span = int(math.hypot(ex, ey)) + 4
        for y in range(cy - span, cy + span + 1):
            for x in range(cx - span, cx + span + 1):
                dx, dy = x - cx, y - cy
                u = dx * cos_t + dy * sin_t
                v = -dx * sin_t + dy * cos_t
                if (u / ex) ** 2 + (v / ey) ** 2 <= 1.0:
                    c = color
                    if layer == 1 and -70 < u < -38:
                        c = FISH_DK          # one bold stripe
                    if layer == 1 and 6 < u < 30:
                        c = FISH_DK
                    for yy in range(SS):
                        for xx in range(SS):
                            put(x * SS + xx, y * SS + yy, c)
    # gill curve, side fin
    gx, gy = rot(66, 0)
    arc(gx, gy, 52, 100, 260, 9, FISH_DK)
    fin = [rot(34, 14), rot(-16, 58), rot(58, 56)]
    polygon(fin, FISH_DK, INK, 5)
    # eye staring at the viewer + shocked O mouth
    ex, ey = rot(104, -22)
    ellipse(ex, ey, 27, 27, WHITE, outline=INK, ow=5)
    ellipse(ex + 3, ey + 2, 13, 13, INK)
    ellipse(ex + 8, ey - 4, 5, 5, WHITE)
    mx, my = rot(146, 22)
    ellipse(mx, my, 15, 19, (146, 52, 30), outline=INK, ow=5)
    # drips falling off the fish onto the saint below
    drop(512, 300, 12)
    drop(792, 286, 12)
    drop(648, 306, 10)


def halo():
    # a proper open ring, floating over cat and fish alike: both are saints
    ellipse(648, 72, 142, 38, GOLD, outline=INK, ow=6)
    ellipse(648, 72, 96, 19, ARCH, outline=INK, ow=5)
    for sx, sy, s in [(478, 66, 17), (820, 60, 13)]:
        polygon([(sx, sy - s), (sx + s * 0.32, sy - s * 0.32),
                 (sx + s, sy), (sx + s * 0.32, sy + s * 0.32),
                 (sx, sy + s), (sx - s * 0.32, sy + s * 0.32),
                 (sx - s, sy), (sx - s * 0.32, sy - s * 0.32)], GOLD)


def puddle():
    # the drip trail's end, under the bowl -- not under the cat, of course
    ellipse(300, 952, 108, 22, DROP, outline=INK, ow=5)
    ellipse(268, 946, 40, 9, WHITE)


def render():
    background()
    fishbowl()
    cat_body()
    cat_head()
    fish_on_head()
    halo()
    puddle()


# ---------------------------------------------------------------- PNG out
def downsample():
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            j = (y * W + x) * 3
            n = SS * SS
            out[j], out[j + 1], out[j + 2] = r // n, g // n, b // n
    return out


def chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    render()
    out_dir = "/output" if os.path.isdir("/output") else "."
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
