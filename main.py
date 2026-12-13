"""Draw one funny picture: a cat acting perfectly innocent beside the evidence.

Renders a flat-vector scene with a tiny software rasteriser (supersampled
scanline polygon fill) and writes it to $MAKEFUN_OUTPUT_DIR/entry.png.
Standard library only, fully deterministic.
"""
import math
import os
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor
W = SIZE * SS

# ---------------------------------------------------------------- palette
WALL = (245, 230, 206)
FLOOR = (232, 207, 170)
FLOOR_LINE = (214, 186, 146)
CAT = (233, 138, 60)
CAT_DARK = (198, 100, 36)
CREAM = (252, 240, 224)
INK = (74, 44, 26)
PINK = (240, 160, 160)
GOLD = (246, 200, 76)
GOLD_LIGHT = (255, 233, 150)
POT = (200, 106, 69)
POT_DARK = (166, 78, 48)
SOIL = (96, 72, 52)
SOIL_DARK = (72, 53, 38)
LEAF = (106, 168, 90)
PETAL = (238, 110, 140)
PETAL_CORE = (250, 214, 90)
SHADOW = (216, 190, 152)


# ---------------------------------------------------------------- raster
class Canvas:
    def __init__(self, color):
        self.rows = [bytearray(bytes(color) * W) for _ in range(W)]

    def _span(self, row, x0, x1, color):
        if x1 <= x0:
            return
        x0 = max(0, int(x0))
        x1 = min(W, int(x1))
        if x1 > x0:
            row[x0 * 3:x1 * 3] = bytes(color) * (x1 - x0)

    def poly(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        n = len(pts)
        ys = [p[1] for p in pts]
        ymin = max(0, int(math.floor(min(ys))))
        ymax = min(W - 1, int(math.ceil(max(ys))))
        for y in range(ymin, ymax + 1):
            yc = y + 0.5
            xs = []
            j = n - 1
            for i in range(n):
                yi = pts[i][1]
                yj = pts[j][1]
                if (yi <= yc < yj) or (yj <= yc < yi):
                    xi = pts[i][0]
                    xj = pts[j][0]
                    xs.append(xi + (yc - yi) * (xj - xi) / (yj - yi))
                j = i
            xs.sort()
            row = self.rows[y]
            for k in range(0, len(xs) - 1, 2):
                self._span(row, xs[k], xs[k + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, steps=160):
        c, s = math.cos(rot), math.sin(rot)
        pts = []
        for i in range(steps):
            a = 2 * math.pi * i / steps
            x = rx * math.cos(a)
            y = ry * math.sin(a)
            pts.append((cx + x * c - y * s, cy + x * s + y * c))
        self.poly(pts, color)

    def circle(self, cx, cy, r, color, steps=120):
        self.ellipse(cx, cy, r, r, color, 0.0, steps)

    def capsule(self, p0, p1, r, color, steps=64):
        x0, y0 = p0
        x1, y1 = p1
        a = math.atan2(y1 - y0, x1 - x0)
        pts = []
        for i in range(steps // 2 + 1):
            t = a + math.pi / 2 + math.pi * i / (steps // 2)
            pts.append((x0 + r * math.cos(t), y0 + r * math.sin(t)))
        for i in range(steps // 2 + 1):
            t = a - math.pi / 2 + math.pi * i / (steps // 2)
            pts.append((x1 + r * math.cos(t), y1 + r * math.sin(t)))
        self.poly(pts, color)

    def ring(self, cx, cy, rx, ry, thick, color, steps=160):
        outer, inner = [], []
        for i in range(steps):
            a = 2 * math.pi * i / steps
            outer.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
            inner.append((cx + (rx - thick) * math.cos(a), cy + (ry - thick) * math.sin(a)))
        self.poly(outer + inner[::-1], color)

    def png(self):
        # box-downsample SSxSS and encode
        out = bytearray()
        rows = self.rows
        n = SS * SS
        for y in range(SIZE):
            out.append(0)
            base = y * SS
            for x in range(SIZE):
                r = g = b = 0
                for dy in range(SS):
                    row = rows[base + dy]
                    o = x * SS * 3
                    for dx in range(SS):
                        r += row[o]
                        g += row[o + 1]
                        b += row[o + 2]
                        o += 3
                out += bytes((r // n, g // n, b // n))
        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))
        ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(out), 9)) + chunk(b"IEND", b""))


# ---------------------------------------------------------------- shapes
def paw(cv, x, y, angle, scale, color):
    """One muddy pawprint: a big pad and four toes."""
    c, s = math.cos(angle), math.sin(angle)
    def put(dx, dy, rx, ry):
        px, py = x + (dx * c - dy * s), y + (dx * s + dy * c)
        cv.ellipse(px, py, rx * scale, ry * scale, color, rot=angle)
    put(0, 10, 16, 13)
    for dx, dy, r in ((-15, -10, 6), (-5, -17, 6.5), (6, -17, 6.5), (16, -9, 6)):
        put(dx, dy, r, r * 1.15)


def blob(cx, cy, pts, color, cv):
    cv.poly([(cx + x, cy + y) for x, y in pts], color)


def main():
    cv = Canvas(WALL)
    # wall / floor
    cv.poly([(0, 780), (W, 780), (W, W), (0, W)], FLOOR)
    cv.poly([(0, 780), (W, 780), (W, 794), (0, 794)], FLOOR_LINE)

    # soft shadows
    cv.ellipse(700, 836, 250, 38, SHADOW)
    cv.ellipse(290, 812, 150, 26, SHADOW)

    # halo, floating above the cat's head
    cv.ring(690, 178, 104, 26, 16, GOLD)
    cv.ring(690, 178, 92, 19, 5, GOLD_LIGHT)

    # ---- the tipped flower pot, left
    ang = math.radians(70)
    c, s = math.cos(ang), math.sin(ang)
    def tp(x, y):
        return (340 + x * c - y * s, 720 + x * s + y * c)
    cv.poly([tp(*p) for p in [(-88, 0), (88, 0), (62, 150), (-62, 150)]], POT)
    cv.poly([tp(*p) for p in [(-98, -8), (98, -8), (88, 18), (-88, 18)]], POT_DARK)
    cv.ellipse(*tp(0, 4), 80, 22, SOIL_DARK, rot=ang)
    # soil spilling out of the mouth
    blob(430, 790, [(-52, -6), (-14, -34), (44, -30), (96, -4), (86, 30), (30, 44), (-24, 34)], SOIL, cv)
    blob(485, 818, [(0, -14), (44, -18), (70, 4), (44, 24), (4, 18)], SOIL_DARK, cv)
    for dx, dy in ((18, -18), (58, 2), (96, 20), (34, 26), (-6, 4)):
        cv.circle(430 + dx, 790 + dy, 6, SOIL_DARK)
    # crushed flower, knocked off the plant
    cv.capsule((400, 872), (466, 858), 6, LEAF)
    for i in range(5):
        a = 2 * math.pi * i / 5
        cv.circle(482 + 17 * math.cos(a), 852 + 17 * math.sin(a), 12, PETAL)
    cv.circle(482, 852, 8, PETAL_CORE)

    # ---- pawprint trail from the soil to the cat's paws
    for i, (x, y, sc) in enumerate(((468, 838, 0.85), (520, 866, 0.95), (572, 842, 1.0),
                                   (622, 868, 1.05), (662, 844, 1.15))):
        paw(cv, x, y, math.radians(-12 + i * 6), sc, SOIL)

    # ---- cat
    # tail
    cv.capsule((832, 780), (912, 700), 30, CAT)
    cv.capsule((912, 700), (900, 600), 27, CAT)
    cv.capsule((900, 600), (952, 548), 22, CAT)
    # body
    cv.ellipse(700, 670, 158, 158, CAT)
    cv.ellipse(700, 740, 128, 96, CAT)
    # chest
    cv.ellipse(700, 700, 88, 136, CREAM)
    # front legs
    cv.capsule((652, 700), (644, 800), 36, CAT)
    cv.capsule((754, 700), (762, 800), 36, CAT)
    # paws
    cv.ellipse(642, 806, 44, 26, CREAM)
    cv.ellipse(764, 806, 44, 26, CREAM)
    # muddy paw, the giveaway on the cat itself
    cv.ellipse(764, 806, 38, 22, SOIL)

    # head
    cv.circle(690, 400, 152, CAT)
    cv.ellipse(690, 440, 150, 120, CAT)
    # ears
    cv.poly([(560, 330), (668, 262), (590, 168)], CAT)
    cv.poly([(820, 330), (712, 262), (790, 168)], CAT)
    cv.poly([(586, 306), (652, 272), (600, 212)], PINK)
    cv.poly([(794, 306), (728, 272), (780, 212)], PINK)
    # muzzle
    cv.ellipse(646, 468, 54, 40, CREAM)
    cv.ellipse(734, 468, 54, 40, CREAM)
    # eyes: wide, round and oh so innocent
    for ex in (632, 748):
        cv.ellipse(ex, 392, 30, 36, INK)
        cv.circle(ex + 10, 378, 11, CREAM)
        cv.circle(ex - 9, 402, 5, CREAM)
    # nose
    cv.poly([(678, 448), (702, 448), (690, 462)], PINK)
    # mouth
    cv.capsule((690, 462), (672, 482), 5, INK)
    cv.capsule((690, 462), (708, 482), 5, INK)
    # whiskers
    for dy in (-6, 10, 26):
        cv.capsule((584, 470 + dy), (490, 456 + dy * 1.4), 4, INK)
        cv.capsule((796, 470 + dy), (890, 456 + dy * 1.4), 4, INK)
    # forehead stripes
    for dx in (-30, 0, 30):
        cv.capsule((690 + dx, 278), (690 + dx * 0.8, 318), 7, CAT_DARK)

    # ---- output
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    data = cv.png()
    with open(os.path.join(out_dir, "entry.png"), "wb") as fh:
        fh.write(data)


if __name__ == "__main__":
    main()
