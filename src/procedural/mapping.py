"""Map a 9×16 intensity field onto the 32×32 Cosmic Unicorn.

CANDLE-1 emits 144 amber intensities, 9 wide and 16 tall. We scale that by
2 into an 18×32 block and center it (7 black columns on each side). Row 0 is
the top of the flame. Confirm that orientation against the published
framebuffer when the firmware drops; flip here if their buffer is bottom-up.

Supports two upscalers into the warm palette (0..palette.WARM_MAX):
    paint_blocks  crisp 2×2 nearest-neighbor cells
    paint_smooth  bilinear interpolation across the centered 18×32 strip
"""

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

WIDTH = 32
HEIGHT = 32
COLS = 9
ROWS = 16
SCALE = 2
ORIGIN_X = (WIDTH - COLS * SCALE) // 2
ORIGIN_Y = 0
PIXELS = WIDTH * HEIGHT
CELLS = COLS * ROWS
WARM_MAX = palette.WARM_MAX
BLUE_START = palette.BLUE_START
SMOKE_START = palette.SMOKE_START

# Lookup table mapping any 0..255 P8 palette index back to a 0..255 warm
# intensity so 9x16 downsampling stays branch-free and fast.
_PIX_TO_INT = bytearray(256)
for _i in range(256):
    if _i <= WARM_MAX:
        _PIX_TO_INT[_i] = (_i * 255) // WARM_MAX
    elif _i < SMOKE_START:
        _PIX_TO_INT[_i] = ((_i - BLUE_START + 1) * 48) // palette.BLUE_COUNT
    else:
        _PIX_TO_INT[_i] = 0


def from_unit(values, levels):
    """Copy 144 unit-interval intensities into a 0..255 level buffer."""
    i = 0
    while i < CELLS:
        v = values[i]
        if v < 0.0:
            v = 0.0
        elif v > 1.0:
            v = 1.0
        levels[i] = int(v * 255.0 + 0.5)
        i += 1


def _sample_blocks_py(src, levels, lut):
    i = 0
    r = 0
    while r < ROWS:
        y = ORIGIN_Y + r * SCALE
        c = 0
        while c < COLS:
            x = ORIGIN_X + c * SCALE
            o = y * WIDTH + x
            a = lut[src[o]]
            b = lut[src[o + 1]]
            d = lut[src[o + WIDTH]]
            e = lut[src[o + WIDTH + 1]]
            m = a
            if b > m:
                m = b
            if d > m:
                m = d
            if e > m:
                m = e
            levels[i] = m
            i += 1
            c += 1
        r += 1


def _paint_blocks_py(levels, dst):
    i = 0
    r = 0
    while r < ROWS:
        y = ORIGIN_Y + r * SCALE
        c = 0
        while c < COLS:
            v = (levels[i] * WARM_MAX) // 255
            x = ORIGIN_X + c * SCALE
            o = y * WIDTH + x
            dst[o] = v
            dst[o + 1] = v
            o2 = o + WIDTH
            dst[o2] = v
            dst[o2 + 1] = v
            i += 1
            c += 1
        r += 1


def _paint_smooth_py(levels, dst):
    # Map 18×32 pixels across the 9×16 cell centers using 8.8 fixed-point
    # bilinear interpolation, then scale 0..255 intensity into 0..WARM_MAX.
    out_w = COLS * SCALE
    out_h = ROWS * SCALE
    y = 0
    while y < out_h:
        sy = (y << 7) - 64
        if sy < 0:
            sy = 0
        elif sy > (ROWS - 1) << 8:
            sy = (ROWS - 1) << 8
        y0 = sy >> 8
        fy = sy & 255
        y1 = y0 + 1
        if y1 >= ROWS:
            y1 = ROWS - 1
        r0 = y0 * COLS
        r1 = y1 * COLS
        row = (ORIGIN_Y + y) * WIDTH + ORIGIN_X

        x = 0
        while x < out_w:
            sx = (x << 7) - 64
            if sx < 0:
                sx = 0
            elif sx > (COLS - 1) << 8:
                sx = (COLS - 1) << 8
            x0 = sx >> 8
            fx = sx & 255
            x1 = x0 + 1
            if x1 >= COLS:
                x1 = COLS - 1

            v00 = levels[r0 + x0]
            v10 = levels[r0 + x1]
            v01 = levels[r1 + x0]
            v11 = levels[r1 + x1]

            top = v00 + (((v10 - v00) * fx) >> 8)
            bot = v01 + (((v11 - v01) * fx) >> 8)
            val = top + (((bot - top) * fy) >> 8)
            dst[row + x] = (val * WARM_MAX) // 255
            x += 1
        y += 1


if _ON_DEVICE:

    @micropython.viper
    def _sample_blocks_fast(src: ptr8, levels: ptr8, lut: ptr8):
        i = 0
        r = 0
        while r < 16:
            y = r << 1
            c = 0
            while c < 9:
                o = (y << 5) + 7 + (c << 1)
                a = int(lut[int(src[o])])
                b = int(lut[int(src[o + 1])])
                d = int(lut[int(src[o + 32])])
                e = int(lut[int(src[o + 33])])
                m = a
                if b > m:
                    m = b
                if d > m:
                    m = d
                if e > m:
                    m = e
                levels[i] = m
                i += 1
                c += 1
            r += 1

    @micropython.viper
    def _paint_blocks_fast(levels: ptr8, dst: ptr8):
        i = 0
        r = 0
        while r < 16:
            y = r << 1
            c = 0
            while c < 9:
                v = (int(levels[i]) * 196) // 255
                o = (y << 5) + 7 + (c << 1)
                dst[o] = v
                dst[o + 1] = v
                dst[o + 32] = v
                dst[o + 33] = v
                i += 1
                c += 1
            r += 1

    @micropython.viper
    def _paint_smooth_fast(levels: ptr8, dst: ptr8):
        y = 0
        while y < 32:
            sy = (y << 7) - 64
            if sy < 0:
                sy = 0
            elif sy > 3840:
                sy = 3840
            y0 = sy >> 8
            fy = sy & 255
            y1 = y0 + 1
            if y1 >= 16:
                y1 = 15
            r0 = y0 * 9
            r1 = y1 * 9
            row = (y << 5) + 7

            x = 0
            while x < 18:
                sx = (x << 7) - 64
                if sx < 0:
                    sx = 0
                elif sx > 2048:
                    sx = 2048
                x0 = sx >> 8
                fx = sx & 255
                x1 = x0 + 1
                if x1 >= 9:
                    x1 = 8

                v00 = int(levels[r0 + x0])
                v10 = int(levels[r0 + x1])
                v01 = int(levels[r1 + x0])
                v11 = int(levels[r1 + x1])

                top = v00 + (((v10 - v00) * fx) >> 8)
                bot = v01 + (((v11 - v01) * fx) >> 8)
                val = top + (((bot - top) * fy) >> 8)
                dst[row + x] = (val * 196) // 255
                x += 1
            y += 1


def sample_blocks(src, levels):
    """Max-sample each 2×2 cell of a 32×32 frame into 144 warm intensities."""
    if _ON_DEVICE:
        _sample_blocks_fast(src, levels, _PIX_TO_INT)
    else:
        _sample_blocks_py(src, levels, _PIX_TO_INT)


def paint_blocks(levels, dst):
    """Expand 144 intensities into centered 2×2 warm blocks. dst must be cleared."""
    if _ON_DEVICE:
        _paint_blocks_fast(levels, dst)
    else:
        _paint_blocks_py(levels, dst)


def paint_smooth(levels, dst):
    """Bilinearly upscale 144 intensities into the centered 18×32 warm strip."""
    if _ON_DEVICE:
        _paint_smooth_fast(levels, dst)
    else:
        _paint_smooth_py(levels, dst)


def sample_blocks_rgb(src_rgb, levels):
    """Max-sample each 2×2 cell of an RGB888 frame into 144 warm intensities."""
    i = 0
    r = 0
    while r < ROWS:
        y = ORIGIN_Y + r * SCALE
        c = 0
        while c < COLS:
            x = ORIGIN_X + c * SCALE
            m = 0
            for dy in (0, 1):
                row = (y + dy) << 7
                for dx in (0, 1):
                    o = row + ((x + dx) << 2)
                    # Warm flame luminance: weighted toward R/G so night sky stays dark.
                    val = (src_rgb[o + 2] * 3 + src_rgb[o + 1]) >> 2
                    if val > m:
                        m = val
            levels[i] = m
            i += 1
            c += 1
        r += 1


def paint_blocks_rgb(levels, dst_rgb, wr, wg, wb):
    """Expand 144 intensities into centered 2×2 RGB888 blocks."""
    i = 0
    r = 0
    while r < ROWS:
        y = ORIGIN_Y + r * SCALE
        c = 0
        while c < COLS:
            v = levels[i]
            cr = wr[v]
            cg = wg[v]
            cb = wb[v]
            x = ORIGIN_X + c * SCALE
            for dy in (0, 1):
                row = (y + dy) << 7
                for dx in (0, 1):
                    o = row + ((x + dx) << 2)
                    dst_rgb[o] = cb
                    dst_rgb[o + 1] = cg
                    dst_rgb[o + 2] = cr
                    dst_rgb[o + 3] = 0
            i += 1
            c += 1
        r += 1


def _paint_smooth_rgb_py(levels, dst_rgb, wr, wg, wb):
    out_w = COLS * SCALE
    out_h = ROWS * SCALE
    y = 0
    while y < out_h:
        sy = (y << 7) - 64
        if sy < 0:
            sy = 0
        elif sy > (ROWS - 1) << 8:
            sy = (ROWS - 1) << 8
        y0 = sy >> 8
        fy = sy & 255
        y1 = y0 + 1
        if y1 >= ROWS:
            y1 = ROWS - 1
        r0 = y0 * COLS
        r1 = y1 * COLS
        row = (ORIGIN_Y + y) << 7

        x = 0
        while x < out_w:
            sx = (x << 7) - 64
            if sx < 0:
                sx = 0
            elif sx > (COLS - 1) << 8:
                sx = (COLS - 1) << 8
            x0 = sx >> 8
            fx = sx & 255
            x1 = x0 + 1
            if x1 >= COLS:
                x1 = COLS - 1

            v00 = levels[r0 + x0]
            v10 = levels[r0 + x1]
            v01 = levels[r1 + x0]
            v11 = levels[r1 + x1]

            top = v00 + (((v10 - v00) * fx) >> 8)
            bot = v01 + (((v11 - v01) * fx) >> 8)
            val = top + (((bot - top) * fy) >> 8)
            o = row + ((ORIGIN_X + x) << 2)
            dst_rgb[o] = wb[val]
            dst_rgb[o + 1] = wg[val]
            dst_rgb[o + 2] = wr[val]
            dst_rgb[o + 3] = 0
            x += 1
        y += 1


if _ON_DEVICE:

    @micropython.viper
    def _paint_smooth_rgb_fast(levels: ptr8, dst_rgb: ptr8, wr: ptr8, wg: ptr8, wb: ptr8):
        y = 0
        while y < 32:
            sy = (y << 7) - 64
            if sy < 0:
                sy = 0
            elif sy > 3840:
                sy = 3840
            y0 = sy >> 8
            fy = sy & 255
            y1 = y0 + 1
            if y1 >= 16:
                y1 = 15
            r0 = y0 * 9
            r1 = y1 * 9
            row = y << 7

            x = 0
            while x < 18:
                sx = (x << 7) - 64
                if sx < 0:
                    sx = 0
                elif sx > 2048:
                    sx = 2048
                x0 = sx >> 8
                fx = sx & 255
                x1 = x0 + 1
                if x1 >= 9:
                    x1 = 8

                v00 = int(levels[r0 + x0])
                v10 = int(levels[r0 + x1])
                v01 = int(levels[r1 + x0])
                v11 = int(levels[r1 + x1])

                top = v00 + (((v10 - v00) * fx) >> 8)
                bot = v01 + (((v11 - v01) * fx) >> 8)
                val = top + (((bot - top) * fy) >> 8)
                o = row + ((7 + x) << 2)
                dst_rgb[o] = int(wb[val])
                dst_rgb[o + 1] = int(wg[val])
                dst_rgb[o + 2] = int(wr[val])
                dst_rgb[o + 3] = 0
                x += 1
            y += 1


def paint_smooth_rgb(levels, dst_rgb, wr, wg, wb):
    """Bilinearly upscale 144 intensities into a centered 18×32 RGB888 strip."""
    if _ON_DEVICE:
        _paint_smooth_rgb_fast(levels, dst_rgb, wr, wg, wb)
    else:
        _paint_smooth_rgb_py(levels, dst_rgb, wr, wg, wb)
