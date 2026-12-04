"""Flame, blue-mantle, smoke, and Christmas scene palette for the Cosmic Unicorn.

P8 palette layout (256 unique entries):
    0         off / black
    1..196    warm candle ramp (deep ember -> ~1900 K amber -> yellow-white)
    197..214  translucent blue/violet lower flame mantle
    215..228  soft grey smoke wisp after snuffing out
    229..236  Christmas candle wax red (shadow -> lit crimson -> warm rim)
    237..240  melted wax drips (shadow -> lit cream)
    241..246  evergreen / holly foliage
    247..249  holly berries
    250..253  winter snowflakes
    254..255  brass candle saucer

The Cosmic Unicorn applies 14-bit gamma correction to these 8-bit codes, so
stops are authored perceptually. Every RGB triplet must be unique because
PicoGraphics create_pen() deduplicates identical colours.
"""

WARM_MAX = 196
BLUE_START = 197
BLUE_COUNT = 18
SMOKE_START = 215
SMOKE_COUNT = 14

XMAS_RED_START = 229
XMAS_CREAM_START = 237
XMAS_GREEN_START = 241
XMAS_BERRY_START = 247
XMAS_SNOW_START = 250
XMAS_GOLD_START = 254

WARM_STOPS = (
    (0.00, 0, 0, 0),
    (0.05, 22, 0, 0),
    (0.14, 96, 0, 0),
    (0.28, 186, 14, 0),
    (0.42, 244, 46, 0),
    (0.55, 255, 96, 0),
    (0.68, 255, 154, 12),
    (0.80, 255, 204, 48),
    (0.91, 255, 232, 112),
    (1.00, 255, 250, 206),
)

BLUE_STOPS = (
    (0.00, 2, 4, 24),
    (0.30, 8, 20, 92),
    (0.62, 18, 56, 178),
    (0.85, 42, 104, 235),
    (1.00, 82, 148, 255),
)

SMOKE_STOPS = (
    (0.00, 8, 8, 10),
    (0.40, 34, 34, 40),
    (0.75, 76, 75, 84),
    (1.00, 128, 125, 136),
)

XMAS_COLORS = (
    # 229..236: candle wax red (dark -> bright -> warm-lit rim)
    (52, 4, 8),
    (84, 6, 10),
    (122, 10, 14),
    (164, 14, 18),
    (204, 20, 22),
    (234, 30, 24),
    (252, 54, 28),
    (255, 92, 40),
    # 237..240: melted wax drips (shadow -> lit cream)
    (112, 92, 78),
    (168, 142, 118),
    (218, 194, 162),
    (255, 238, 206),
    # 241..246: evergreen / holly foliage
    (4, 24, 10),
    (8, 46, 16),
    (14, 72, 22),
    (22, 102, 28),
    (36, 132, 36),
    (68, 158, 48),
    # 247..249: holly berries
    (150, 8, 18),
    (226, 16, 26),
    (255, 96, 98),
    # 250..253: winter snowflakes
    (36, 52, 76),
    (84, 114, 150),
    (148, 182, 218),
    (220, 238, 255),
    # 254..255: brass saucer
    (138, 92, 18),
    (224, 174, 48),
)


def _lerp(a, b, t):
    return int(a + (b - a) * t + 0.5)


def _sample(stops, t):
    if t <= 0.0:
        return stops[0][1], stops[0][2], stops[0][3]
    if t >= 1.0:
        return stops[-1][1], stops[-1][2], stops[-1][3]
    i = 0
    last = len(stops) - 2
    while i < last and not (stops[i][0] <= t <= stops[i + 1][0]):
        i += 1
    a = stops[i]
    b = stops[i + 1]
    span = b[0] - a[0]
    u = 0.0 if span <= 0.0 else (t - a[0]) / span
    return _lerp(a[1], b[1], u), _lerp(a[2], b[2], u), _lerp(a[3], b[3], u)


def color_at(t):
    return _sample(WARM_STOPS, t)


def _unique(r, g, b, used):
    key = (r << 16) | (g << 8) | b
    guard = 0
    while key in used and guard < 32:
        if g < 255:
            g += 1
        elif b < 255:
            b += 1
        elif r > 0:
            r -= 1
        key = (r << 16) | (g << 8) | b
        guard += 1
    used.add(key)
    return r, g, b


def build():
    colors = []
    used = set()

    i = 0
    while i <= WARM_MAX:
        r, g, b = _sample(WARM_STOPS, i / float(WARM_MAX))
        colors.append(_unique(r, g, b, used))
        i += 1

    i = 0
    while i < BLUE_COUNT:
        r, g, b = _sample(BLUE_STOPS, i / float(BLUE_COUNT - 1))
        colors.append(_unique(r, g, b, used))
        i += 1

    i = 0
    while i < SMOKE_COUNT:
        r, g, b = _sample(SMOKE_STOPS, i / float(SMOKE_COUNT - 1))
        colors.append(_unique(r, g, b, used))
        i += 1

    for r, g, b in XMAS_COLORS:
        colors.append(_unique(r, g, b, used))

    return colors


def apply(graphics):
    """Install the palette as PicoGraphics P8 pens 0..255."""
    used = set()
    buf = bytearray(768)

    def put(idx, r, g, b):
        r, g, b = _unique(r, g, b, used)
        o = idx * 3
        buf[o] = r
        buf[o + 1] = g
        buf[o + 2] = b
        graphics.create_pen(r, g, b)

    idx = 0
    while idx <= WARM_MAX:
        r, g, b = _sample(WARM_STOPS, idx / float(WARM_MAX))
        put(idx, r, g, b)
        idx += 1

    i = 0
    while i < BLUE_COUNT:
        r, g, b = _sample(BLUE_STOPS, i / float(BLUE_COUNT - 1))
        put(idx, r, g, b)
        idx += 1
        i += 1

    i = 0
    while i < SMOKE_COUNT:
        r, g, b = _sample(SMOKE_STOPS, i / float(SMOKE_COUNT - 1))
        put(idx, r, g, b)
        idx += 1
        i += 1

    for r, g, b in XMAS_COLORS:
        put(idx, r, g, b)
        idx += 1

    i = 0
    while i < 256:
        o = i * 3
        graphics.update_pen(i, buf[o], buf[o + 1], buf[o + 2])
        i += 1


def write_csv(path, colors=None):
    if colors is None:
        colors = build()
    lines = ["index,r,g,b"]
    i = 0
    for r, g, b in colors:
        lines.append("%d,%d,%d,%d" % (i, r, g, b))
        i += 1
    data = "\n".join(lines) + "\n"
    with open(path, "w") as fh:
        fh.write(data)
