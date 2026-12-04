"""True-color (RGB888) lighting, warm flame LUTs, and atmospheric backdrop.

Cosmic Unicorn PEN_RGB888 framebuffer layout is 32x32x4 bytes, little-endian
[B, G, R, 0] per pixel. Running in 24-bit color lets us blend warm breathing
candlelight smoothly over a midnight winter sky, onto snowdrifts, holly, wax,
and anti-aliased falling snowflakes with zero palette banding.
"""

import math

import palette

try:
    import micropython as _mp
except ImportError:
    _mp = None

if _mp is None:
    _ON_DEVICE = False
else:
    micropython = _mp
    _ON_DEVICE = True

# Full 256-step warm candle RGB lookup tables.
WARM_R = bytearray(256)
WARM_G = bytearray(256)
WARM_B = bytearray(256)

# Radial falloff LUT indexed by d^2 >> 1 (0..255 -> 255..0).
_HALO = bytearray(256)

for _i in range(256):
    _r, _g, _b = palette.color_at(_i / 255.0)
    WARM_R[_i] = _r
    WARM_G[_i] = _g
    WARM_B[_i] = _b
    # Smooth inverse-square + gentle tail so light wraps naturally into the sky.
    _d2 = _i * 2.0
    _h = 1.0 / (1.0 + _d2 / 58.0)
    _h *= math.exp(-_d2 / 420.0)
    _HALO[_i] = int(_h * 255.0 + 0.5)


def _fill_backdrop_py(buf, lmap, halo, lx_q8, ly_q8, power_q8, night_sky):
    y = 0
    while y < 32:
        dy = ((y << 8) + 128 - ly_q8) >> 5
        dy2 = dy * dy
        if night_sky != 0:
            sky_r = 2 + (y >> 4)
            sky_g = 4 + (y >> 3)
            sky_b = 13 + ((y * 12) >> 5)
        else:
            sky_r = 0
            sky_g = 0
            sky_b = 0
        row = y << 7
        lrow = y << 5
        x = 0
        while x < 32:
            dx = ((x << 8) + 128 - lx_q8) >> 5
            idx = (dx * dx + dy2) >> 7
            if idx > 255:
                idx = 255
            h = (halo[idx] * power_q8) >> 8
            lmap[lrow + x] = 255 if h > 255 else h
            if night_sky != 0:
                r = sky_r + ((h * 96) >> 8)
                g = sky_g + ((h * 34) >> 8)
                b = sky_b + ((h * 6) >> 8)
            else:
                r = (h * 46) >> 8
                g = (h * 14) >> 8
                b = (h * 2) >> 8
            if r > 255:
                r = 255
            if g > 255:
                g = 255
            if b > 255:
                b = 255
            o = row + (x << 2)
            buf[o] = b
            buf[o + 1] = g
            buf[o + 2] = r
            buf[o + 3] = 0
            x += 1
        y += 1


if _ON_DEVICE:

    @micropython.viper
    def _fill_backdrop_fast(
        buf: ptr8, lmap: ptr8, halo: ptr8,
        lx_q8: int, ly_q8: int, power_q8: int, night_sky: int,
    ):
        y = 0
        while y < 32:
            dy = ((y << 8) + 128 - ly_q8) >> 5
            dy2 = dy * dy
            if night_sky != 0:
                sky_r = 2 + (y >> 4)
                sky_g = 4 + (y >> 3)
                sky_b = 13 + ((y * 12) >> 5)
            else:
                sky_r = 0
                sky_g = 0
                sky_b = 0
            row = y << 7
            lrow = y << 5
            x = 0
            while x < 32:
                dx = ((x << 8) + 128 - lx_q8) >> 5
                idx = (dx * dx + dy2) >> 7
                if idx > 255:
                    idx = 255
                h = (int(halo[idx]) * power_q8) >> 8
                lmap[lrow + x] = 255 if h > 255 else h
                if night_sky != 0:
                    r = sky_r + ((h * 96) >> 8)
                    g = sky_g + ((h * 34) >> 8)
                    b = sky_b + ((h * 6) >> 8)
                else:
                    r = (h * 46) >> 8
                    g = (h * 14) >> 8
                    b = (h * 2) >> 8
                if r > 255:
                    r = 255
                if g > 255:
                    g = 255
                if b > 255:
                    b = 255
                o = row + (x << 2)
                buf[o] = b
                buf[o + 1] = g
                buf[o + 2] = r
                buf[o + 3] = 0
                x += 1
            y += 1


LIGHT_MAP = bytearray(1024)


def fill_backdrop(buf, lx, ly, power, night_sky=False):
    """Fill RGB888 buffer with twilight sky + breathing radial candlelight halo."""
    lx_q8 = int(lx * 256.0 + 0.5)
    ly_q8 = int(ly * 256.0 + 0.5)
    p_q8 = int(power * 256.0 + 0.5)
    if p_q8 < 0:
        p_q8 = 0
    elif p_q8 > 320:
        p_q8 = 320
    ns = 1 if night_sky else 0
    if _ON_DEVICE:
        _fill_backdrop_fast(buf, LIGHT_MAP, _HALO, lx_q8, ly_q8, p_q8, ns)
    else:
        _fill_backdrop_py(buf, LIGHT_MAP, _HALO, lx_q8, ly_q8, p_q8, ns)


def light_at(x, y, lx, ly, power):
    """Return 0..1 warm candlelight intensity at (x, y) from flame (lx, ly)."""
    if power <= 0.01:
        return 0.0
    dx = x - lx
    dy = y - ly
    idx = int((dx * dx + dy * dy) * 0.5)
    if idx < 0:
        idx = 0
    elif idx > 255:
        idx = 255
    v = (_HALO[idx] * power) / 255.0
    return 1.0 if v > 1.0 else v
