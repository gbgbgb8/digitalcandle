"""True-color (RGB888) geometric candle renderer.

This is the interim flame from plan.md section 7: a teardrop whose height,
width, lean, and brightness come from the eight-oscillator stand-in, with a
smoothly blended translucent blue lower mantle, breathing radial ambient
candlelight, glowing wick ember, and alpha-blended curling smoke when blown
out. It is not the trained CANDLE-1 decoder.

Both scanline preparation and RGB888 pixel shading run in fixed-point integer
math so the viper versions render in ~1 ms on RP2040. Desktop preview runs
the exact same integer loops in Python.
"""

import array
import math

import dynamics
import lighting
import mapping

try:
    import micropython as _mp
except ImportError:
    _mp = None

if _mp is None:
    _ON_DEVICE = False
else:
    # @micropython.viper is a compiler form. The name has to be `micropython`.
    micropython = _mp
    _ON_DEVICE = True

WIDTH = 32
HEIGHT = 32
PIXELS = WIDTH * HEIGHT
RGB_BYTES = PIXELS * 4
HW_MIN = 0.55
SKIP_RI = 230
BASE_Y = 31.6
CENTER_X = 15.5

MODE_SMOOTH = 0
MODE_9X16_SMOOTH = 1
MODE_9X16_BLOCKS = 2

_SIN = dynamics._SIN
_SIN_SCALE = dynamics._SIN_SCALE
_SIN_Q = array.array("H", [int((_SIN[i] + 1.0) * 256.0 + 0.5) for i in range(256)])

_WARM_R = lighting.WARM_R
_WARM_G = lighting.WARM_G
_WARM_B = lighting.WARM_B

_BODY = bytearray(256)
_CORE = bytearray(256)
_GLOW = bytearray(256)
_BLUE = bytearray(256)


def _curves(r):
    if r < 0.0:
        r = 0.0
    edge = 1.0 - r
    if edge < 0.0:
        edge = 0.0
    body = math.sqrt(edge)
    core_lin = 1.0 - r * 1.55
    if core_lin < 0.0:
        core_lin = 0.0
    core = core_lin * core_lin
    glow = 0.0
    if r > 0.82:
        g = 1.0 - (r - 0.82) / 0.85
        if g > 0.0:
            glow = g * g
    # Translucent blue mantle hugs the outer lower shell of the flame.
    blue = 0.0
    if r < 1.38:
        d = (r - 0.82) / 0.42
        shell = math.exp(-d * d)
        cup = 0.36 * (1.0 - r / 1.38)
        blue = shell if shell > cup else cup
    return body, core, glow, blue


def _build_luts():
    i = 0
    while i < 256:
        body, core, glow, blue = _curves(i / 128.0)
        _BODY[i] = int(min(1.0, max(0.0, body)) * 255.0 + 0.5)
        _CORE[i] = int(min(1.0, max(0.0, core)) * 255.0 + 0.5)
        _GLOW[i] = int(min(1.0, max(0.0, glow)) * 255.0 + 0.5)
        _BLUE[i] = int(min(1.0, max(0.0, blue)) * 255.0 + 0.5)
        i += 1


_build_luts()

_STEPS = 64
_PROF_Q = array.array("H", [0] * _STEPS)
_HOT_Q = array.array("H", [0] * _STEPS)
_LIFT_Q = array.array("H", [0] * _STEPS)


def _build_profile():
    i = 0
    last = _STEPS - 1
    while i < _STEPS:
        t = i / last
        taper = math.sqrt(1.0 - t)
        bulb = math.sin(math.pi * (t ** 0.62))
        _PROF_Q[i] = int(taper * (0.46 + 0.54 * bulb) * 256.0 + 0.5)
        d = (t - 0.40) / 0.18
        _HOT_Q[i] = int(math.exp(-d * d) * 256.0 + 0.5)
        _LIFT_Q[i] = int((t ** 1.15) * 256.0 + 0.5)
        i += 1


_build_profile()


def _clamp(v, lo, hi):
    if v < lo:
        return lo
    if v > hi:
        return hi
    return v


class Params:
    def __init__(self):
        self.height = 24.0
        self.width = 5.6
        self.lean = 0.0
        self.brightness = 1.0
        self.flicker = 0.0
        self.wobble = 0.0
        self.asym = 0.0
        self.phase = 0.0
        self.warmth = 0
        self.lit = True
        self.ignite = 1.0
        self.ember = 0.0
        self.smoke_age = dynamics.SMOKE_DURATION_S
        self.smoke_dir = 1.0
        self.wind = 0.0
        self.t = 0.0


def interpret(state, p):
    """Map oscillator outputs and character events onto flame controls. Reuses `p`."""
    live = state.liveliness
    gust = state.gust
    breeze = state.breeze
    breeze_abs = -breeze if breeze < 0.0 else breeze
    surge = state.surge
    fp = state.flicker_pulse
    o = state.osc

    p.lit = state.lit
    p.ignite = state.ignite
    p.ember = state.ember
    p.smoke_age = state.smoke_age
    p.smoke_dir = state.smoke_dir
    p.wind = state.wind + breeze * 1.6
    p.t = state.t

    # Relight flare: climbs from a small wick bead, briefly overshoots, settles.
    ig = state.ignite
    if ig < 1.0:
        flare = ig * (1.30 - 0.30 * ig)
        h_scale = 0.28 + 0.72 * flare
        w_scale = 0.48 + 0.52 * flare
        b_scale = 0.55 + 0.45 * flare
    else:
        h_scale = 1.0
        w_scale = 1.0
        b_scale = 1.0

    h = (24.0 + o[0].x * 2.3 * live) * h_scale
    h *= 1.0 + surge + fp * 0.24
    h *= 1.0 - 0.34 * gust
    p.height = _clamp(h, 6.0 if ig < 1.0 else 13.5, 31.0)

    w = (6.30 + o[1].x * 0.48) * w_scale
    w *= 1.0 + surge * 0.22 + breeze_abs * 0.08 - state.calm * 0.05
    w *= 1.0 + 0.16 * gust
    p.width = _clamp(w, 2.5 if ig < 1.0 else 5.0, 8.4)

    lean = o[2].x * 1.15 * live + state.wind * 2.0 + breeze * 2.55
    lean += state.gust_sign * gust * 3.8
    p.lean = _clamp(lean, -4.8, 4.8)

    bri = (0.93 + o[3].x * 0.06 + surge * 0.14 + fp * 0.26) * b_scale
    p.brightness = _clamp(bri, 0.38, 1.08)
    p.flicker = _clamp(o[4].x * live + gust * 0.75 + breeze_abs * 0.55 + fp * 0.95, -1.8, 1.8)
    p.wobble = o[5].x * 0.85 * live + breeze * 0.35
    p.asym = _clamp(o[6].x * 0.22 + breeze * 0.10, -0.42, 0.42)
    p.phase = state.t * 2.7 + o[7].x
    p.warmth = int(_clamp(o[7].x * 8.0 + surge * 10.0 + fp * 7.0, -14.0, 14.0))
    return p


class Renderer:
    def __init__(self):
        self.rgb = bytearray(RGB_BYTES)
        self.levels = bytearray(mapping.CELLS)
        self.cfg = array.array("i", [0] * 11)
        # Per-row uint16s: [cx, inv_l, inv_r] * 32 -> 96 uint16s
        self.geo = array.array("H", [0] * (HEIGHT * 3))
        # Per-row uint8s: [bq, cq, gq, wick, blue, x0, x1, pad] * 32 -> 256 bytes
        self.rows = bytearray(HEIGHT * 8)
        self.light_x = CENTER_X
        self.light_y = 20.0
        self.light_power = 1.0

    def render(
        self, params, mode=MODE_SMOOTH,
        base_y=BASE_Y, h_scale=1.0, w_scale=1.0, night_sky=False,
    ):
        # Compute live light source position & breathing power for ambient glow.
        if params.lit:
            eff_h = params.height * h_scale
            lx = CENTER_X + params.lean * w_scale * 0.45
            ly = base_y - eff_h * 0.42
            power = params.brightness * (0.90 + 0.11 * params.flicker)
            if params.ignite < 1.0:
                power *= 0.35 + 0.65 * params.ignite
            if power < 0.25:
                power = 0.25
            elif power > 1.28:
                power = 1.28
        else:
            lx = CENTER_X
            ly = base_y - 1.5
            power = params.ember * 0.28

        self.light_x = lx
        self.light_y = ly
        self.light_power = power

        # Fill ambient glow / winter twilight backdrop (or clear for 9x16 modes).
        if mode == MODE_SMOOTH:
            lighting.fill_backdrop(self.rgb, lx, ly, power, night_sky=night_sky)
        else:
            lighting.fill_backdrop(self.rgb, lx, ly, 0.0, night_sky=False)

        if not params.lit:
            wick_y = int(base_y - 1.5)
            if wick_y > 30:
                wick_y = 30
            self._render_extinguished(params, wick_y)
            if mode == MODE_9X16_SMOOTH or mode == MODE_9X16_BLOCKS:
                self._apply_9x16(mode)
            return self.rgb

        self._prepare(params, base_y, h_scale, w_scale)
        warmth = params.warmth
        if warmth < -12:
            warmth = -12
        elif warmth > 12:
            warmth = 12

        if _ON_DEVICE:
            _render_rgb_fast(
                self.rgb, _WARM_R, _WARM_G, _WARM_B,
                _BODY, _CORE, _GLOW, _BLUE,
                self.geo, self.rows, warmth,
            )
        else:
            _render_rgb_py(
                self.rgb, _WARM_R, _WARM_G, _WARM_B,
                _BODY, _CORE, _GLOW, _BLUE,
                self.geo, self.rows, warmth,
            )

        if mode == MODE_9X16_SMOOTH or mode == MODE_9X16_BLOCKS:
            self._apply_9x16(mode)
        return self.rgb

    def _apply_9x16(self, mode):
        mapping.sample_blocks_rgb(self.rgb, self.levels)
        lighting.fill_backdrop(self.rgb, 0.0, 0.0, 0.0, night_sky=False)
        if mode == MODE_9X16_SMOOTH:
            mapping.paint_smooth_rgb(self.levels, self.rgb, _WARM_R, _WARM_G, _WARM_B)
        else:
            mapping.paint_blocks_rgb(self.levels, self.rgb, _WARM_R, _WARM_G, _WARM_B)

    def _pack_cfg(self, p, base_y=BASE_Y, h_scale=1.0, w_scale=1.0):
        c = self.cfg
        c[0] = int(4096.0 / (p.height * h_scale) + 0.5)
        c[1] = int(p.width * w_scale * 256.0 + 0.5)
        c[2] = int(p.flicker * 256.0)
        c[3] = int(p.brightness * 256.0 + 0.5)
        c[4] = int(p.phase * _SIN_SCALE)
        c[5] = int((p.phase * 2.0 + p.flicker) * _SIN_SCALE)
        c[6] = int(p.lean * w_scale * 256.0)
        c[7] = int(p.wobble * w_scale * 256.0)
        c[8] = int((1.0 + p.asym) * 256.0 + 0.5)
        c[9] = int((1.0 - p.asym) * 256.0 + 0.5)
        c[10] = int((base_y - 0.5) * 256.0 + 0.5)

    def _prepare(self, p, base_y=BASE_Y, h_scale=1.0, w_scale=1.0):
        self._pack_cfg(p, base_y, h_scale, w_scale)
        if _ON_DEVICE:
            _prepare_fast(self.cfg, _PROF_Q, _HOT_Q, _LIFT_Q, _SIN_Q, self.geo, self.rows)
        else:
            _prepare_py(self.cfg, _PROF_Q, _HOT_Q, _LIFT_Q, _SIN_Q, self.geo, self.rows)

    def _render_extinguished(self, p, wick_y=30):
        buf = self.rgb
        sin_lut = _SIN
        sin_scale = _SIN_SCALE
        age = p.smoke_age

        # Translucent alpha-blended curling smoke wisp.
        if age < dynamics.SMOKE_DURATION_S:
            head_y = (wick_y - 0.5) - age * 11.5
            tail_y = float(wick_y) if age < 1.2 else float(wick_y) - (age - 1.2) * 8.2
            global_fade = 1.0 - (age / dynamics.SMOKE_DURATION_S)
            if global_fade > 0.0 and tail_y > 0.0:
                y_top = int(head_y)
                if y_top < 0:
                    y_top = 0
                y_bot = int(tail_y)
                if y_bot > wick_y:
                    y_bot = wick_y
                y = y_top
                while y <= y_bot:
                    rise = float(wick_y) - y
                    span = tail_y - head_y
                    u = (tail_y - y) / span if span > 0.5 else 1.0
                    env = 1.0
                    if u < 0.20:
                        env = u / 0.20
                    elif u > 0.72:
                        env = (1.0 - u) / 0.28
                    if env < 0.0:
                        env = 0.0
                    curl = (
                        sin_lut[int((rise * 0.34 - p.t * 2.2) * sin_scale) & 255] * (0.45 + rise * 0.08)
                        + sin_lut[int((rise * 0.17 - p.t * 1.1) * sin_scale) & 255] * (0.30 + rise * 0.05)
                    )
                    drift = (p.smoke_dir * 0.11 + p.wind * 0.08) * rise
                    cx = 15.5 + curl + drift
                    half_w = 0.90 + rise * 0.085
                    strength = global_fade * env * (1.0 - rise * 0.022)
                    if strength > 0.02:
                        # Smoke catches faint warm amber glow near ember, cool silver-blue higher up.
                        warm_t = p.ember * (1.0 - rise * 0.14)
                        if warm_t < 0.0:
                            warm_t = 0.0
                        sr = int(115 + warm_t * 85)
                        sg = int(122 + warm_t * 18)
                        sb = int(146 - warm_t * 50)
                        x0 = int(cx - half_w - 1.0)
                        if x0 < 0:
                            x0 = 0
                        x1 = int(cx + half_w + 1.0)
                        if x1 > 31:
                            x1 = 31
                        row = y << 7
                        x = x0
                        while x <= x1:
                            d = abs(x - cx) / half_w
                            if d < 1.0:
                                a = int((1.0 - d * d) * strength * 195.0)
                                if a > 2:
                                    if a > 255:
                                        a = 255
                                    inv_a = 255 - a
                                    o = row + (x << 2)
                                    buf[o] = (buf[o] * inv_a + sb * a) >> 8
                                    buf[o + 1] = (buf[o + 1] * inv_a + sg * a) >> 8
                                    buf[o + 2] = (buf[o + 2] * inv_a + sr * a) >> 8
                            x += 1
                    y += 1

        # Glowing orange-red ember on the wick tip right after snuffing out.
        if p.ember > 0.01:
            pulse = 0.88 + 0.12 * sin_lut[int(p.t * 9.0 * sin_scale) & 255]
            e = p.ember * pulse
            hot_i = int(e * 135.0)
            dim_i = int(e * 62.0)
            if hot_i > 255:
                hot_i = 255
            if hot_i > 0:
                hr, hg, hb = _WARM_R[hot_i], _WARM_G[hot_i], _WARM_B[hot_i]
                dr, dg, db = _WARM_R[dim_i], _WARM_G[dim_i], _WARM_B[dim_i]
                row = wick_y << 7
                for x in (15, 16):
                    o = row + (x << 2)
                    buf[o] = hb
                    buf[o + 1] = hg
                    buf[o + 2] = hr
                if wick_y + 1 < 32:
                    r2 = (wick_y + 1) << 7
                    for x in (15, 16):
                        o = r2 + (x << 2)
                        buf[o] = db
                        buf[o + 1] = dg
                        buf[o + 2] = dr
                if dim_i > 6:
                    for x in (14, 17):
                        o = row + (x << 2)
                        r = buf[o + 2] + (dr >> 1)
                        g = buf[o + 1] + (dg >> 1)
                        b = buf[o] + (db >> 1)
                        buf[o] = 255 if b > 255 else b
                        buf[o + 1] = 255 if g > 255 else g
                        buf[o + 2] = 255 if r > 255 else r


def _prepare_py(cfg, prof_q, hot_q, lift_q, sin_q, geo, rows):
    inv_h = cfg[0]
    w_q8 = cfg[1]
    fl_q8 = cfg[2]
    bri_q8 = cfg[3]
    phase_idx = cfg[4]
    p2_idx = cfg[5]
    lean_q8 = cfg[6]
    wob_q8 = cfg[7]
    one_p_a = cfg[8]
    one_m_a = cfg[9]
    base_q8 = cfg[10]

    y = 0
    while y < 32:
        ro = y << 3
        rows[ro + 5] = 0
        rows[ro + 6] = 0
        ny = ((base_q8 - (y << 8)) * inv_h) >> 12
        if ny >= -36 and ny <= 270:
            s_rip = sin_q[(y * 69 + p2_idx) & 255] - 256
            rip_q8 = (s_rip * 12) >> 8
            hw_q8 = 141
            bq = 0
            cq = 0
            gq = 0
            wick = 0
            bl = 0
            draw = 0
            if ny < 0:
                shape_q8 = (118 * (256 + (fl_q8 >> 5))) >> 8
                shape_q8 = (shape_q8 * (256 + rip_q8)) >> 8
                hw_q8 = (((w_q8 * shape_q8) >> 8) * 184) >> 8
                if hw_q8 < 141:
                    hw_q8 = 141
                fade_q8 = ((36 + ny) * 256) // 36
                gq = (46 * bri_q8 * fade_q8) >> 16
                bq = (gq * 218) >> 8
                bl = (225 * fade_q8 * bri_q8) >> 16
                draw = 1
            elif ny > 256:
                fade_q8 = ((270 - ny) * 256) // 14
                if fade_q8 > 0:
                    hw_q8 = 179
                    gq = (15 * bri_q8 * fade_q8) >> 16
                    draw = 1
            else:
                ti = (ny * 63 + 128) >> 8
                if ti < 0:
                    ti = 0
                elif ti > 63:
                    ti = 63
                shape_q8 = prof_q[ti]
                fl_term = 256 + ((fl_q8 * (64 + ny)) // 2560)
                shape_q8 = (shape_q8 * fl_term) >> 8
                shape_q8 = (shape_q8 * (256 + rip_q8)) >> 8
                hw_q8 = (w_q8 * shape_q8) >> 8
                if hw_q8 < 141:
                    hw_q8 = 141
                bq = (200 * (256 - ((72 * ny) >> 8)) * bri_q8) >> 16
                cq = (184 * hot_q[ti] * bri_q8) >> 16
                gq = (46 * (256 - ((115 * ny) >> 8)) * bri_q8) >> 16
                if ny < 28:
                    wick = ((28 - ny) * 195) // 28
                if ny < 64:
                    bf = ((64 - ny) * 256) // 64
                    bl = ((((bf * bf) >> 8) * 246) >> 8) * bri_q8 >> 8
                draw = 1

            if draw != 0:
                if bq < 0:
                    bq = 0
                elif bq > 255:
                    bq = 255
                if cq < 0:
                    cq = 0
                elif cq > 255:
                    cq = 255
                if gq < 0:
                    gq = 0
                elif gq > 255:
                    gq = 255
                if bl < 0:
                    bl = 0
                elif bl > 255:
                    bl = 255

                if ny <= 0:
                    lift = 0
                elif ny >= 256:
                    lift = 256
                else:
                    lift = lift_q[(ny * 63 + 128) >> 8]

                wob = sin_q[(((ny * 293) >> 8) + phase_idx) & 255] - 256
                cxq = 3968 + (((lean_q8 + ((wob_q8 * wob) >> 8)) * lift) >> 8)
                if cxq < 0:
                    cxq = 0
                elif cxq > 65535:
                    cxq = 65535

                hw_r = (hw_q8 * one_p_a) >> 8
                hw_l = (hw_q8 * one_m_a) >> 8
                if hw_r < 141:
                    hw_r = 141
                if hw_l < 141:
                    hw_l = 141

                inv_l = 8388608 // hw_l
                if inv_l < 1:
                    inv_l = 1
                elif inv_l > 65535:
                    inv_l = 65535
                inv_r = 8388608 // hw_r
                if inv_r < 1:
                    inv_r = 1
                elif inv_r > 65535:
                    inv_r = 65535

                go = y * 3
                geo[go] = cxq
                geo[go + 1] = inv_l
                geo[go + 2] = inv_r

                x0 = (cxq - ((hw_l * 525) >> 8)) >> 8
                if x0 < 0:
                    x0 = 0
                x1 = ((cxq + ((hw_r * 525) >> 8)) >> 8) + 1
                if x1 > 32:
                    x1 = 32
                if x1 < x0:
                    x1 = x0

                rows[ro] = bq
                rows[ro + 1] = cq
                rows[ro + 2] = gq
                rows[ro + 3] = wick
                rows[ro + 4] = bl
                rows[ro + 5] = x0
                rows[ro + 6] = x1
        y += 1


def _render_rgb_py(buf, wr, wg, wb, body, core, glow, blue_lut, geo, rows, warmth):
    y = 0
    while y < 32:
        ro = y << 3
        x_start = rows[ro + 5]
        x_stop = rows[ro + 6]
        if x_stop > x_start:
            go = y * 3
            cxq = geo[go]
            il = geo[go + 1]
            ir = geo[go + 2]
            bb = rows[ro]
            cc = rows[ro + 1]
            gg = rows[ro + 2]
            wk = rows[ro + 3]
            bl = rows[ro + 4]
            row = y << 7
            x = x_start
            while x < x_stop:
                dx = (x << 8) - cxq
                if dx >= 0:
                    invq = ir
                else:
                    dx = -dx
                    invq = il
                ri = (dx * invq) >> 16
                if ri < SKIP_RI:
                    if ri > 255:
                        ri = 255
                    level = (body[ri] * bb + core[ri] * cc + glow[ri] * gg) >> 8
                    if wk != 0 and ri < 32:
                        dark = ((32 - ri) * wk) >> 6
                        keep = 255 - dark
                        if keep < 0:
                            keep = 0
                        level = (level * keep) >> 8
                    if warmth != 0 and level > 8:
                        level += warmth
                    if level < 0:
                        level = 0
                    elif level > 255:
                        level = 255

                    fr = wr[level]
                    fg = wg[level]
                    fb = wb[level]

                    # Smoothly blend translucent blue mantle into the warm flame base.
                    if bl != 0:
                        b_lvl = (blue_lut[ri] * bl) >> 8
                        if b_lvl > 8:
                            # Attenuate warm red slightly at outer blue rim; add rich indigo-cyan.
                            atten = 255 - ((b_lvl * 150) >> 8)
                            fr = ((fr * atten) >> 8) + ((b_lvl * 22) >> 8)
                            fg = ((fg * (255 - ((b_lvl * 60) >> 8))) >> 8) + ((b_lvl * 72) >> 8)
                            fb = fb + ((b_lvl * 230) >> 8)

                    # Additive blend over ambient halo so flame edges melt seamlessly.
                    o = row + (x << 2)
                    b_out = buf[o] + fb
                    g_out = buf[o + 1] + fg
                    r_out = buf[o + 2] + fr
                    buf[o] = 255 if b_out > 255 else b_out
                    buf[o + 1] = 255 if g_out > 255 else g_out
                    buf[o + 2] = 255 if r_out > 255 else r_out
                x += 1
        y += 1


if _ON_DEVICE:

    @micropython.viper
    def _prepare_fast(
        cfg: ptr32, prof_q: ptr16, hot_q: ptr16, lift_q: ptr16, sin_q: ptr16,
        geo: ptr16, rows: ptr8,
    ):
        inv_h = int(cfg[0])
        w_q8 = int(cfg[1])
        fl_q8 = int(cfg[2])
        bri_q8 = int(cfg[3])
        phase_idx = int(cfg[4])
        p2_idx = int(cfg[5])
        lean_q8 = int(cfg[6])
        wob_q8 = int(cfg[7])
        one_p_a = int(cfg[8])
        one_m_a = int(cfg[9])
        base_q8 = int(cfg[10])

        y = 0
        while y < 32:
            ro = y << 3
            rows[ro + 5] = 0
            rows[ro + 6] = 0
            ny = ((base_q8 - (y << 8)) * inv_h) >> 12
            if ny >= -36 and ny <= 270:
                s_rip = int(sin_q[(y * 69 + p2_idx) & 255]) - 256
                rip_q8 = (s_rip * 12) >> 8
                hw_q8 = 141
                bq = 0
                cq = 0
                gq = 0
                wick = 0
                bl = 0
                draw = 0
                if ny < 0:
                    shape_q8 = (118 * (256 + (fl_q8 >> 5))) >> 8
                    shape_q8 = (shape_q8 * (256 + rip_q8)) >> 8
                    hw_q8 = (((w_q8 * shape_q8) >> 8) * 184) >> 8
                    if hw_q8 < 141:
                        hw_q8 = 141
                    fade_q8 = ((36 + ny) * 256) // 36
                    gq = (46 * bri_q8 * fade_q8) >> 16
                    bq = (gq * 218) >> 8
                    bl = (225 * fade_q8 * bri_q8) >> 16
                    draw = 1
                elif ny > 256:
                    fade_q8 = ((270 - ny) * 256) // 14
                    if fade_q8 > 0:
                        hw_q8 = 179
                        gq = (15 * bri_q8 * fade_q8) >> 16
                        draw = 1
                else:
                    ti = (ny * 63 + 128) >> 8
                    if ti < 0:
                        ti = 0
                    elif ti > 63:
                        ti = 63
                    shape_q8 = int(prof_q[ti])
                    fl_term = 256 + ((fl_q8 * (64 + ny)) // 2560)
                    shape_q8 = (shape_q8 * fl_term) >> 8
                    shape_q8 = (shape_q8 * (256 + rip_q8)) >> 8
                    hw_q8 = (w_q8 * shape_q8) >> 8
                    if hw_q8 < 141:
                        hw_q8 = 141
                    bq = (200 * (256 - ((72 * ny) >> 8)) * bri_q8) >> 16
                    cq = (184 * int(hot_q[ti]) * bri_q8) >> 16
                    gq = (46 * (256 - ((115 * ny) >> 8)) * bri_q8) >> 16
                    if ny < 28:
                        wick = ((28 - ny) * 195) // 28
                    if ny < 64:
                        bf = ((64 - ny) * 256) // 64
                        bl = ((((bf * bf) >> 8) * 246) >> 8) * bri_q8 >> 8
                    draw = 1

                if draw != 0:
                    if bq < 0:
                        bq = 0
                    elif bq > 255:
                        bq = 255
                    if cq < 0:
                        cq = 0
                    elif cq > 255:
                        cq = 255
                    if gq < 0:
                        gq = 0
                    elif gq > 255:
                        gq = 255
                    if bl < 0:
                        bl = 0
                    elif bl > 255:
                        bl = 255

                    if ny <= 0:
                        lift = 0
                    elif ny >= 256:
                        lift = 256
                    else:
                        lift = int(lift_q[(ny * 63 + 128) >> 8])

                    wob = int(sin_q[(((ny * 293) >> 8) + phase_idx) & 255]) - 256
                    cxq = 3968 + (((lean_q8 + ((wob_q8 * wob) >> 8)) * lift) >> 8)
                    if cxq < 0:
                        cxq = 0
                    elif cxq > 65535:
                        cxq = 65535

                    hw_r = (hw_q8 * one_p_a) >> 8
                    hw_l = (hw_q8 * one_m_a) >> 8
                    if hw_r < 141:
                        hw_r = 141
                    if hw_l < 141:
                        hw_l = 141

                    inv_l = 8388608 // hw_l
                    if inv_l < 1:
                        inv_l = 1
                    elif inv_l > 65535:
                        inv_l = 65535
                    inv_r = 8388608 // hw_r
                    if inv_r < 1:
                        inv_r = 1
                    elif inv_r > 65535:
                        inv_r = 65535

                    go = y * 3
                    geo[go] = cxq
                    geo[go + 1] = inv_l
                    geo[go + 2] = inv_r

                    x0 = (cxq - ((hw_l * 525) >> 8)) >> 8
                    if x0 < 0:
                        x0 = 0
                    x1 = ((cxq + ((hw_r * 525) >> 8)) >> 8) + 1
                    if x1 > 32:
                        x1 = 32
                    if x1 < x0:
                        x1 = x0

                    rows[ro] = bq
                    rows[ro + 1] = cq
                    rows[ro + 2] = gq
                    rows[ro + 3] = wick
                    rows[ro + 4] = bl
                    rows[ro + 5] = x0
                    rows[ro + 6] = x1
            y += 1

    @micropython.viper
    def _render_rgb_fast(
        buf: ptr8, wr: ptr8, wg: ptr8, wb: ptr8,
        body: ptr8, core: ptr8, glow: ptr8, blue_lut: ptr8,
        geo: ptr16, rows: ptr8, warmth: int,
    ):
        y = 0
        while y < 32:
            ro = y << 3
            x_start = int(rows[ro + 5])
            x_stop = int(rows[ro + 6])
            if x_stop > x_start:
                go = y * 3
                cxq = int(geo[go])
                il = int(geo[go + 1])
                ir = int(geo[go + 2])
                bb = int(rows[ro])
                cc = int(rows[ro + 1])
                gg = int(rows[ro + 2])
                wk = int(rows[ro + 3])
                bl = int(rows[ro + 4])
                row = y << 7
                x = x_start
                while x < x_stop:
                    dx = (x << 8) - cxq
                    if dx >= 0:
                        invq = ir
                    else:
                        dx = 0 - dx
                        invq = il
                    ri = (dx * invq) >> 16
                    if ri < 230:
                        if ri > 255:
                            ri = 255
                        level = (int(body[ri]) * bb + int(core[ri]) * cc + int(glow[ri]) * gg) >> 8
                        if wk != 0 and ri < 32:
                            dark = ((32 - ri) * wk) >> 6
                            keep = 255 - dark
                            if keep < 0:
                                keep = 0
                            level = (level * keep) >> 8
                        if warmth != 0 and level > 8:
                            level += warmth
                        if level < 0:
                            level = 0
                        elif level > 255:
                            level = 255

                        fr = int(wr[level])
                        fg = int(wg[level])
                        fb = int(wb[level])

                        if bl != 0:
                            b_lvl = (int(blue_lut[ri]) * bl) >> 8
                            if b_lvl > 8:
                                atten = 255 - ((b_lvl * 150) >> 8)
                                fr = ((fr * atten) >> 8) + ((b_lvl * 22) >> 8)
                                fg = ((fg * (255 - ((b_lvl * 60) >> 8))) >> 8) + ((b_lvl * 72) >> 8)
                                fb = fb + ((b_lvl * 230) >> 8)

                        o = row + (x << 2)
                        b_out = int(buf[o]) + fb
                        g_out = int(buf[o + 1]) + fg
                        r_out = int(buf[o + 2]) + fr
                        if b_out > 255:
                            b_out = 255
                        if g_out > 255:
                            g_out = 255
                        if r_out > 255:
                            r_out = 255
                        buf[o] = b_out
                        buf[o + 1] = g_out
                        buf[o + 2] = r_out
                    x += 1
            y += 1


def compare(params):
    """Max absolute difference between Python and viper RGB pipelines. Device only."""
    if not _ON_DEVICE:
        return 0
    r_py = Renderer()
    r_fast = Renderer()
    r_py._pack_cfg(params)
    r_fast._pack_cfg(params)
    _prepare_py(r_py.cfg, _PROF_Q, _HOT_Q, _LIFT_Q, _SIN_Q, r_py.geo, r_py.rows)
    _prepare_fast(r_fast.cfg, _PROF_Q, _HOT_Q, _LIFT_Q, _SIN_Q, r_fast.geo, r_fast.rows)
    a = bytearray(RGB_BYTES)
    b = bytearray(RGB_BYTES)
    warmth = params.warmth
    _render_rgb_py(a, _WARM_R, _WARM_G, _WARM_B, _BODY, _CORE, _GLOW, _BLUE, r_py.geo, r_py.rows, warmth)
    _render_rgb_fast(b, _WARM_R, _WARM_G, _WARM_B, _BODY, _CORE, _GLOW, _BLUE, r_fast.geo, r_fast.rows, warmth)
    worst = 0
    i = 0
    while i < RGB_BYTES:
        d = a[i] - b[i]
        if d < 0:
            d = -d
        if d > worst:
            worst = d
        i += 1
    return worst
