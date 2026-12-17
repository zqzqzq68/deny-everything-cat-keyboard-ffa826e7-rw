#!/usr/bin/env python3
"""Deny Everything: The Cat on the Keyboard.

Writes /output/entry.png (1024x1024): a huge orange tabby caught sitting
on an oversized keyboard, one paw still planted on the keys, the other
raised in denial, wide innocent eyes, while the monitor behind glows with
the gibberish it just typed -- already sent.  Pure standard library:
a tiny supersampled rasteriser plus a hand-drawn 5x7 bitmap font.
"""
import math
import os
import struct
import zlib

SS = 2                 # supersampling factor for anti-aliased edges
W = H = 1024
CW, CH = W * SS, H * SS
px = bytearray(CW * CH * 3)

# palette (r, g, b)
INK = (38, 30, 46)
WALL_TOP = (24, 42, 74)
WALL_BOT = (46, 78, 116)
DESK = (122, 78, 52)
DESK_D = (94, 58, 38)
MONITOR = (30, 32, 44)
SCREEN = (196, 240, 255)
SCREEN_BAR = (120, 200, 240)
GIB = (28, 70, 110)
STAMP = (214, 40, 48)
FUR = (245, 156, 58)
FUR_D = (214, 110, 32)
FUR_L = (255, 190, 96)
CREAM = (255, 238, 205)
PINK = (250, 150, 160)
PINK_D = (232, 104, 122)
WHITE = (255, 255, 255)
KEY = (232, 234, 240)
KEY_D = (196, 200, 214)
KEY_HOT = (255, 92, 84)
KB_BODY = (52, 56, 78)
BUBBLE = (255, 252, 240)
GOLD = (255, 205, 64)


def _span(y, x0, x1, col):
    if y < 0 or y >= CH:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    x0, y0 = int(x * SS), int(y * SS)
    x1, y1 = int((x + w) * SS) - 1, int((y + h) * SS) - 1
    for yy in range(y0, y1 + 1):
        _span(yy, x0, x1, col)


def rrect(x, y, w, h, r, col):
    """Rounded rectangle."""
    for yy in range(int(y * SS), int((y + h) * SS)):
        cy = yy / SS
        dy = max(y + r - cy, cy - (y + h - r), 0.0)
        inset = r - math.sqrt(max(r * r - dy * dy, 0.0)) if dy else 0.0
        _span(yy, int((x + inset) * SS), int((x + w - inset) * SS) - 1, col)


def ellipse(cx, cy, rx, ry, col):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = (yy / SS - cy) / ry
        if abs(t) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col)


def poly(points, col):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        cy = yy / SS
        xs = []
        for i in range(n):
            x1, yy1 = points[i]
            x2, yy2 = points[(i + 1) % n]
            if (yy1 <= cy < yy2) or (yy2 <= cy < yy1):
                xs.append(x1 + (cy - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col)


def line(x1, y1, x2, y2, w, col):
    """Thick round-capped segment."""
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS / 2))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, w / 2, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


# 5x7 bitmap font, rows top to bottom, '#' = ink
FONT = {
    'A': ".###./#...#/#...#/#####/#...#/#...#/#...#",
    'B': "####./#...#/#...#/####./#...#/#...#/####.",
    'C': ".####/#..../#..../#..../#..../#..../.####",
    'D': "####./#...#/#...#/#...#/#...#/#...#/####.",
    'E': "#####/#..../#..../####./#..../#..../#####",
    'F': "#####/#..../#..../####./#..../#..../#....",
    'G': ".####/#..../#..../#.###/#...#/#...#/.###.",
    'H': "#...#/#...#/#...#/#####/#...#/#...#/#...#",
    'I': "#####/..#../..#../..#../..#../..#../#####",
    'J': "..###/...#./...#./...#./...#./#..#./.##..",
    'K': "#...#/#..#./#.#../##.../#.#../#..#./#...#",
    'L': "#..../#..../#..../#..../#..../#..../#####",
    'M': "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#",
    'N': "#...#/##..#/#.#.#/#..##/#...#/#...#/#...#",
    'O': ".###./#...#/#...#/#...#/#...#/#...#/.###.",
    'P': "####./#...#/#...#/####./#..../#..../#....",
    'Q': ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#",
    'R': "####./#...#/#...#/####./#.#../#..#./#...#",
    'S': ".####/#..../#..../.###./....#/....#/####.",
    'T': "#####/..#../..#../..#../..#../..#../..#..",
    'U': "#...#/#...#/#...#/#...#/#...#/#...#/.###.",
    'V': "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
    'W': "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#",
    'X': "#...#/.#.#./..#../..#../..#../.#.#./#...#",
    'Y': "#...#/#...#/.#.#./..#../..#../..#../..#..",
    'Z': "#####/....#/...#./..#../.#.../#..../#####",
    '0': ".###./#..##/#.#.#/##..#/#...#/#...#/.###.",
    '1': "..#../.##../..#../..#../..#../..#../#####",
    '2': ".###./#...#/....#/...#./..#../.#.../#####",
    '3': "#####/...#./..#../...#./....#/#...#/.###.",
    '4': "...#./..##./.#.#./#..#/#####/...#./...#.",
    '5': "#####/#..../####./....#/....#/#...#/.###.",
    '6': ".###./#..../#..../####./#...#/#...#/.###.",
    '7': "#####/....#/...#./..#../..#../..#../..#..",
    '8': ".###./#...#/#...#/.###./#...#/#...#/.###.",
    '9': ".###./#...#/#...#/.####/....#/....#/.###.",
    '!': "..#../..#../..#../..#../..#../...../..#..",
    '?': ".###./#...#/....#/...#./..#../...../..#..",
    "'": "..#../..#../.#.../...../...../...../.....",
    '.': "...../...../...../...../...../...../..#..",
    ':': "...../..#../...../...../...../..#../.....",
    ';': "...../..#../...../...../...../..#../.#...",
    '-': "...../...../...../#####/...../...../.....",
    ' ': "...../...../...../...../...../...../.....",
}


def text(x, y, s, scale, col):
    """Draw text with top-left at (x, y); glyph cell is 6*scale wide."""
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[' ']).split('/')
        for row, line_s in enumerate(glyph):
            for c_i, c in enumerate(line_s):
                if c == '#':
                    rect(cx + c_i * scale, y + row * scale, scale, scale, col)
        cx += 6 * scale
    return cx - x


def text_w(s, scale):
    return len(s) * 6 * scale - scale


def background():
    # wall: vertical gradient
    for yy in range(CH):
        t = yy / CH
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        _span(yy, 0, CW - 1, col)
    # soft glow behind the monitor
    for r, col in ((470, (58, 96, 140)), (400, (70, 112, 158)),
                   (330, (86, 130, 176))):
        ellipse(360, 300, r, r * 0.72, col)
    # desk
    rect(0, 800, W, 224, DESK)
    rect(0, 800, W, 14, DESK_D)
    for i in range(6):
        line(0, 852 + i * 32, W, 852 + i * 32, 3, DESK_D)


def monitor():
    # stand
    poly([(300, 560), (420, 560), (452, 668), (268, 668)], MONITOR)
    ellipse(360, 672, 150, 20, MONITOR)
    # frame + screen
    rrect(52, 64, 616, 512, 28, MONITOR)
    rrect(76, 88, 568, 464, 16, SCREEN)
    # window bar with three dots
    rrect(76, 88, 568, 58, 16, SCREEN_BAR)
    rect(76, 124, 568, 22, SCREEN_BAR)
    for i, col in enumerate((STAMP, GOLD, (84, 200, 110))):
        ellipse(112 + i * 44, 117, 13, 13, col)
    text(252, 100, "MAIL", 5, (20, 60, 96))
    # the gibberish the cat typed, big and legible
    lines = ["ASDFGHJKL;", "QWERTYUIOP", "ZXCVBNM,,,", "ASDF ASDF!!"]
    for i, s in enumerate(lines):
        text(104, 166 + i * 68, s, 9, GIB)
    # blinking cursor block after the last line
    rect(104 + text_w(lines[-1], 9) + 16, 166 + 3 * 68, 34, 62, GIB)
    # red SENT stamp, the twist: it already went out
    sx, sy = 96, 460
    rrect(sx, sy, 208, 72, 12, STAMP)
    rrect(sx + 8, sy + 8, 192, 56, 8, (255, 236, 232))
    text(sx + 18, sy + 15, "SENT!", 6, STAMP)


def keyboard():
    # perspective body across the foreground
    poly([(36, 1024), (120, 806), (904, 806), (988, 1024)], KB_BODY)
    poly([(36, 1024), (120, 806), (904, 806), (988, 1024)], KB_BODY)
    rows = [
        ("QWERTYUIOP", 824, 40),
        ("ASDFGHJKL", 880, 46),
        ("ZXCVBNM", 942, 52),
    ]
    for letters, y, kh in rows:
        n = len(letters)
        kw = 74
        total = n * kw + (n - 1) * 10
        x = (W - total) / 2
        for i, ch in enumerate(letters):
            kx = x + i * (kw + 10)
            hot = ch in "ASDF" and y == 880
            rrect(kx, y + 5, kw, kh, 10, KEY_D)
            rrect(kx, y, kw, kh, 10, KEY_HOT if hot else KEY)
            tw = text_w(ch, 4)
            text(kx + (kw - tw) / 2, y + (kh - 28) / 2, ch, 4,
                 WHITE if hot else (70, 76, 96))
    # spacebar, half hidden under the cat
    rrect(330, 1002, 364, 20, 9, KEY)


def bubble():
    # speech bubble top-right: the denial, in two words
    rrect(688, 52, 306, 118, 34, INK)
    rrect(696, 60, 290, 102, 28, BUBBLE)
    poly([(760, 162), (816, 162), (726, 226)], INK)
    poly([(768, 158), (808, 158), (738, 210)], BUBBLE)
    s = "NOT ME!"
    text(841 - text_w(s, 7) / 2, 88, s, 7, INK)


def flying_letters():
    # letters bursting off the keys under the planted paw
    for ch, x, y, s, col in (
            ("A", 196, 742, 7, GOLD), ("S", 268, 700, 6, WHITE),
            ("D", 150, 668, 5, (140, 220, 255)), ("F", 330, 748, 5, GOLD),
            ("!", 238, 618, 6, STAMP)):
        text(x, y, ch, s, col)
    for x, y in ((180, 800), (300, 800), (128, 724), (356, 700)):
        ellipse(x, y, 7, 7, GOLD)


def cat():
    cx = 640  # cat centre x; head is the biggest thing in frame
    # tail curling up the right side, striped
    arc(880, 830, 96, 150, -1.5, 1.9, 58, INK)
    arc(880, 830, 96, 150, -1.5, 1.9, 44, FUR)
    for a in (-1.1, -0.5, 0.15, 0.8, 1.45):
        x = 880 + 96 * math.cos(a)
        y = 830 + 150 * math.sin(a)
        line(x - 16, y, x + 16, y, 13, FUR_D)
    ellipse(887, 684, 25, 29, FUR_L)  # pale tail tip

    # body sitting squarely on the keyboard
    ellipse(cx, 856, 222, 196, INK)
    ellipse(cx, 850, 210, 186, FUR)
    ellipse(cx, 884, 150, 138, CREAM)          # belly
    for dx in (-196, 196):                      # haunch stripes
        for dy in (-40, 16, 72):
            line(cx + dx - 26, 836 + dy, cx + dx + 26, 822 + dy, 15, FUR_D)
    # back feet splayed on the desk edge of the keyboard
    for dx in (-238, 238):
        ellipse(cx + dx, 992, 72, 34, INK)
        ellipse(cx + dx, 986, 64, 28, FUR)
        for t in (-30, 0, 30):
            line(cx + dx + t, 968, cx + dx + t, 990, 6, INK)

    # raised left paw: the universal "not me" gesture
    line(cx - 196, 760, cx - 300, 560, 86, INK)
    line(cx - 196, 760, cx - 300, 560, 70, FUR)
    ellipse(cx - 306, 520, 62, 72, INK)
    ellipse(cx - 306, 514, 54, 64, FUR)
    ellipse(cx - 306, 536, 27, 24, PINK)        # main pad
    for dx, dy in ((-38, -34), (-13, -48), (13, -48), (38, -34)):
        ellipse(cx - 306 + dx, 514 + dy, 12, 15, PINK)

    # planted right paw, still mashing the home row
    line(cx + 150, 800, 486, 890, 88, INK)
    line(cx + 150, 800, 486, 890, 72, FUR)
    ellipse(462, 908, 86, 50, INK)
    ellipse(462, 902, 78, 43, FUR)
    for t in (-44, -15, 15, 44):                # toes over the keys
        ellipse(462 + t, 934, 17, 20, FUR)
        line(462 + t, 918, 462 + t, 944, 6, INK)

    # ears, flat-back guilty triangles
    for sgn in (-1, 1):
        ex = cx + sgn * 168
        poly([(ex - 86, 392), (ex + sgn * 30, 196), (ex + 96, 356)], INK)
        poly([(ex - 72, 384), (ex + sgn * 26, 222), (ex + 80, 350)], FUR)
        poly([(ex - 38, 368), (ex + sgn * 18, 262), (ex + 48, 344)], PINK)

    # head: huge, close-up, carries the gag
    ellipse(cx, 486, 262, 228, INK)
    ellipse(cx, 478, 250, 216, FUR)
    ellipse(cx - 118, 592, 108, 82, CREAM)      # muzzle cheeks
    ellipse(cx + 118, 592, 108, 82, CREAM)
    ellipse(cx, 560, 96, 92, CREAM)
    # forehead tabby stripes
    for dx, dy in ((-84, 0), (-28, -14), (28, -14), (84, 0)):
        line(cx + dx, 292 + dy, cx + dx * 0.82, 356 + dy, 17, FUR_D)
    for sgn in (-1, 1):                          # cheek stripes
        for dy in (0, 44):
            line(cx + sgn * 238, 512 + dy, cx + sgn * 178, 528 + dy,
                 14, FUR_D)

    # raised innocent eyebrows
    arc(cx - 104, 408, 62, 40, math.pi * 1.12, math.pi * 1.88, 15, INK)
    arc(cx + 104, 408, 62, 40, math.pi * 1.12, math.pi * 1.88, 15, INK)

    # enormous wide eyes, pupils slid sideways toward the screen
    for sgn in (-1, 1):
        ex = cx + sgn * 104
        ellipse(ex, 472, 72, 84, INK)
        ellipse(ex, 472, 64, 76, WHITE)
        ellipse(ex - 22, 462, 34, 44, (70, 160, 90))   # iris
        ellipse(ex - 22, 462, 19, 30, INK)             # pupil
        ellipse(ex - 34, 438, 12, 12, WHITE)           # sparkle
        ellipse(ex - 8, 486, 6, 6, WHITE)
        arc(ex, 462, 66, 78, math.pi * 1.08, math.pi * 1.92, 13, INK)

    # nose, tiny denying 'o' mouth, blush, whiskers
    poly([(cx - 26, 566), (cx + 26, 566), (cx, 594)], PINK_D)
    ellipse(cx, 640, 21, 27, INK)
    ellipse(cx, 646, 12, 16, (150, 52, 64))
    for sgn in (-1, 1):
        ellipse(cx + sgn * 196, 596, 42, 24, PINK)
        for dy, tilt in ((-26, -14), (0, 0), (26, 14)):
            line(cx + sgn * 120, 586 + dy, cx + sgn * 300, 586 + dy + tilt,
                 6, WHITE)


def write_png(path):
    # box-downsample the supersampled canvas
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += px[i]
                    g += px[i + 1]
                    b += px[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    background()
    monitor()
    keyboard()
    cat()
    bubble()
    flying_letters()
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
