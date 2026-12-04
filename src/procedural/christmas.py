"""True-color (RGB888) Christmas candle scene with dynamic candlelight.

Places the live oscillating flame atop a subsurface-lit red holiday pillar
candle with melted cream wax drips, a brass saucer, evergreen holly boughs
with ruby berries, sub-pixel anti-aliased falling snow that catches warm
golden glints near the flame, and optional accumulating/melting snowdrifts
illuminated by the dancing candlelight.
"""

import array

import dynamics
import lighting

BASE_Y = 20.8
H_SCALE = 0.68
W_SCALE = 0.72

_SIN = dynamics._SIN
_SIN_SCALE = dynamics._SIN_SCALE

# Evergreen foliage sprite: (x, y, base_shade 0..4)
_HOLLY = (
    # Left bough
    (11, 28, 3), (11, 29, 2), (11, 30, 1),
    (10, 27, 3), (10, 28, 2), (10, 30, 1), (10, 31, 0),
    (9, 27, 4), (9, 29, 2), (9, 30, 2), (9, 31, 1),
    (8, 26, 3), (8, 27, 3), (8, 28, 2), (8, 30, 1), (8, 31, 0),
    (7, 27, 3), (7, 28, 2), (7, 29, 2), (7, 30, 1), (7, 31, 0),
    (6, 28, 3), (6, 29, 2), (6, 30, 1), (6, 31, 0),
    (5, 28, 2), (5, 29, 2), (5, 31, 0),
    (4, 29, 2), (4, 30, 1), (4, 31, 0),
    (3, 30, 1), (3, 31, 0),
    (2, 31, 0),
    # Right bough
    (20, 28, 3), (20, 29, 2), (20, 30, 1),
    (21, 27, 3), (21, 28, 2), (21, 30, 1), (21, 31, 0),
    (22, 27, 4), (22, 29, 2), (22, 30, 2), (22, 31, 1),
    (23, 26, 3), (23, 27, 3), (23, 28, 2), (23, 30, 1), (23, 31, 0),
    (24, 27, 3), (24, 28, 2), (24, 29, 2), (24, 30, 1), (24, 31, 0),
    (25, 28, 3), (25, 29, 2), (25, 30, 1), (25, 31, 0),
    (26, 28, 2), (26, 29, 2), (26, 31, 0),
    (27, 29, 2), (27, 30, 1), (27, 31, 0),
    (28, 30, 1), (28, 31, 0),
    (29, 31, 0),
)

# Holly berries: (x, y, highlight_flag)
_BERRIES = (
    (9, 28, 1), (10, 29, 0), (8, 29, 0),
    (22, 28, 1), (21, 29, 0), (23, 29, 0),
    (5, 30, 0), (26, 30, 0),
)

# Melted wax drips on the red pillar: (x, y, brightness 0.5..1.0)
_DRIPS = (
    (13, 21, 0.84), (14, 21, 0.96), (15, 21, 1.00), (16, 21, 1.00), (17, 21, 0.96), (18, 21, 0.84),
    (13, 22, 0.78), (14, 22, 0.68), (17, 22, 0.78), (18, 22, 0.68),
    (13, 23, 0.72), (17, 23, 0.66),
    (13, 24, 0.60),
)

# Horizontal cylindrical shading curve for candle x = 12..19
_CYL = (0.34, 0.58, 0.82, 0.98, 0.98, 0.82, 0.58, 0.34)

# Maximum snow depth per column (pixels from bottom row 31 upward).
_MAX_DEPTH = array.array("f", [
    8.5, 8.5, 8.2, 7.8, 7.4, 7.0, 6.6, 6.2,
    5.6, 4.8, 3.6, 2.2, 0.0, 0.0, 0.0, 0.0,
    0.0, 0.0, 0.0, 0.0, 2.2, 3.6, 4.8, 5.6,
    6.2, 6.6, 7.0, 7.4, 7.8, 8.2, 8.5, 8.5,
])

# Radiant warmth factor per column (higher near the candle -> melts first).
_HEAT = array.array("f", [
    0.42, 0.44, 0.46, 0.49, 0.52, 0.56, 0.62, 0.70,
    0.82, 0.96, 1.15, 1.38, 1.60, 1.60, 1.60, 1.60,
    1.60, 1.60, 1.60, 1.60, 1.38, 1.15, 0.96, 0.82,
    0.70, 0.62, 0.56, 0.52, 0.49, 0.46, 0.44, 0.42,
])


def _put(buf, x, y, r, g, b):
    o = (y << 7) + (x << 2)
    buf[o] = 255 if b > 255 else (0 if b < 0 else b)
    buf[o + 1] = 255 if g > 255 else (0 if g < 0 else g)
    buf[o + 2] = 255 if r > 255 else (0 if r < 0 else r)


def _add(buf, x, y, r, g, b):
    o = (y << 7) + (x << 2)
    nb = buf[o] + b
    ng = buf[o + 1] + g
    nr = buf[o + 2] + r
    buf[o] = 255 if nb > 255 else nb
    buf[o + 1] = 255 if ng > 255 else ng
    buf[o + 2] = 255 if nr > 255 else nr


def _blend(buf, x, y, r, g, b, alpha):
    o = (y << 7) + (x << 2)
    inv = 255 - alpha
    buf[o] = (buf[o] * inv + b * alpha) >> 8
    buf[o + 1] = (buf[o + 1] * inv + g * alpha) >> 8
    buf[o + 2] = (buf[o + 2] * inv + r * alpha) >> 8


_MAX_FLAKES = 20


class Scene:
    def __init__(self, seed):
        self.rng = dynamics.Rng(seed ^ 0x1225C0DE)
        self.flakes = []
        i = 0
        while i < _MAX_FLAKES:
            # 3 depth layers: distant (slow/dim), mid, foreground (bright/faster).
            layer = i % 3
            if layer == 0:
                vy = self.rng.uniform(1.8, 2.6)
                bri = self.rng.uniform(0.38, 0.54)
                wind_k = 0.65
            elif layer == 1:
                vy = self.rng.uniform(2.7, 3.8)
                bri = self.rng.uniform(0.58, 0.76)
                wind_k = 0.92
            else:
                vy = self.rng.uniform(3.9, 5.0)
                bri = self.rng.uniform(0.80, 0.98)
                wind_k = 1.15
            # Start first 12 flakes already gently distributed in mid-air;
            # rest wait staggered above the top edge so nothing pops in.
            if i < 12:
                y = self.rng.uniform(0.5, 27.5)
                alive = 1
                wait = 0.0
                alpha = 1.0
            else:
                y = -1.2
                alive = 0
                wait = self.rng.uniform(0.3, 3.2)
                alpha = 0.0
            self.flakes.append([
                self.rng.uniform(0.5, 30.5),   # 0: x
                y,                             # 1: y
                vy,                            # 2: fall speed (px/s)
                self.rng.uniform(0.0, 6.283),  # 3: sway & shimmer phase
                bri,                           # 4: base brightness
                wind_k,                        # 5: parallax wind factor
                alpha,                         # 6: smooth visibility 0..1
                alive,                         # 7: 0=waiting offscreen, 1=falling
                wait,                          # 8: respawn delay (s)
            ])
            i += 1
        self.snow = array.array("f", [0.0] * 32)
        self.snow_tmp = array.array("f", [0.0] * 32)
        self.melting = False
        self.warmth = 0.0
        self.phase_t = 0.0

    def reset_snow(self):
        i = 0
        while i < 32:
            self.snow[i] = 0.0
            i += 1
        self.melting = False
        self.warmth = 0.0
        self.phase_t = 0.0

    def _deposit(self, col, amount):
        snow = self.snow
        if col < 0 or col >= 32:
            return
        for dx, w in ((-2, 0.14), (-1, 0.28), (0, 0.44), (1, 0.28), (2, 0.14)):
            c = col + dx
            if 0 <= c < 32 and _MAX_DEPTH[c] > 0.0:
                v = snow[c] + amount * w
                cap = _MAX_DEPTH[c]
                if v > cap:
                    v = cap
                snow[c] = v

    def step(self, state, dt=dynamics.DT, accumulate=False):
        wind = state.wind * 1.6 + state.breeze * 6.8 + state.gust_sign * state.gust * 9.5
        t = state.t
        sin_lut = _SIN
        scale = _SIN_SCALE
        snow = self.snow

        if not accumulate:
            target_n = 12
        elif self.melting and state.lit:
            target_n = 7
        else:
            target_n = 18

        # Count currently falling flakes so transitions between snow intensities
        # happen organically at the top edge instead of popping flakes mid-air.
        alive_n = 0
        i = 0
        while i < _MAX_FLAKES:
            if self.flakes[i][7]:
                alive_n += 1
            i += 1

        i = 0
        while i < _MAX_FLAKES:
            f = self.flakes[i]
            if f[7] == 0:
                # Waiting offscreen above the top edge.
                if alive_n < target_n:
                    f[8] -= dt
                    if f[8] <= 0.0:
                        f[0] = self.rng.uniform(0.5, 30.5)
                        f[1] = -1.2
                        f[3] = self.rng.uniform(0.0, 6.283)
                        f[6] = 0.0
                        f[7] = 1
                        alive_n += 1
                i += 1
                continue

            sway = sin_lut[int((t * 1.15 + f[3]) * scale) & 255] * (1.25 * f[5])
            nx = f[0] + (wind * f[5] + sway) * dt
            # Wrap completely offscreen (-1.5 .. 32.5) so flakes never teleport at edges.
            if nx < -1.5:
                nx += 34.0
            elif nx >= 32.5:
                nx -= 34.0
            f[0] = nx
            ny = f[1] + f[2] * dt
            f[1] = ny

            col = int(nx + 0.5)
            if col < 0:
                col = 0
            elif col > 31:
                col = 31
            surface = 31.2 - (snow[col] if accumulate else 0.0)

            # Smooth visibility envelope: gentle fade-in from top, soft edge fade
            # at left/right boundaries, soft settle fade into snowdrift/ground,
            # and subtle ice-crystal tumble shimmer.
            a_top = (ny + 1.2) * 0.28
            if a_top < 0.0:
                a_top = 0.0
            elif a_top > 1.0:
                a_top = 1.0

            a_bot = (surface - ny) * 0.45
            if a_bot < 0.0:
                a_bot = 0.0
            elif a_bot > 1.0:
                a_bot = 1.0

            a_edge = 1.0
            if nx < 1.0:
                a_edge = (nx + 1.2) * 0.45
                if a_edge < 0.0:
                    a_edge = 0.0
                elif a_edge > 1.0:
                    a_edge = 1.0
            elif nx > 30.0:
                a_edge = (32.2 - nx) * 0.45
                if a_edge < 0.0:
                    a_edge = 0.0
                elif a_edge > 1.0:
                    a_edge = 1.0

            shimmer = 0.88 + 0.12 * sin_lut[int((t * 2.1 + f[3] * 1.7) * scale) & 255]
            f[6] = a_top * a_bot * a_edge * shimmer

            if ny >= surface:
                if accumulate and (not self.melting or not state.lit):
                    if _MAX_DEPTH[col] > 0.0:
                        self._deposit(col, 1.85)
                f[7] = 0
                f[6] = 0.0
                f[8] = self.rng.uniform(0.15, 1.4)
                alive_n -= 1
            i += 1

        if not accumulate:
            return

        self.phase_t += dt

        peak = 0.0
        avg_outer = 0.0
        x = 0
        while x < 32:
            v = snow[x]
            if v > peak:
                peak = v
            if x < 10 or x > 21:
                avg_outer += v
            x += 1
        avg_outer *= 0.05

        if state.lit:
            if not self.melting:
                self.warmth = 0.08
                if avg_outer >= 3.8 or (peak >= 6.4 and self.phase_t > 14.0):
                    self.melting = True
                    self.phase_t = 0.0
            else:
                self.warmth += dt * 0.22
                if self.warmth > 1.0:
                    self.warmth = 1.0
                if peak <= 0.12:
                    self.melting = False
                    self.warmth = 0.0
                    self.phase_t = 0.0
        else:
            self.melting = False
            self.warmth -= dt * 0.5
            if self.warmth < 0.0:
                self.warmth = 0.0

        if self.warmth > 0.01:
            # Flame surges radiate extra warmth that visibly helps melt nearby snow.
            surge_boost = 1.0 + (state.surge * 1.5 if state.surge > 0.0 else 0.0)
            base_rate = (0.78 if self.melting else 0.07) * self.warmth * surge_boost * dt
            x = 0
            while x < 32:
                v = snow[x]
                if v > 0.0:
                    v -= base_rate * _HEAT[x]
                    if v < 0.0:
                        v = 0.0
                    snow[x] = v
                x += 1

        tmp = self.snow_tmp
        x = 0
        while x < 32:
            if _MAX_DEPTH[x] <= 0.0:
                tmp[x] = 0.0
            else:
                c = snow[x]
                l = snow[x - 1] if (x > 0 and _MAX_DEPTH[x - 1] > 0.0) else c
                r = snow[x + 1] if (x < 31 and _MAX_DEPTH[x + 1] > 0.0) else c
                v = c + ((l + r - 2.0 * c) * 0.035)
                if v < 0.0:
                    v = 0.0
                elif v > _MAX_DEPTH[x]:
                    v = _MAX_DEPTH[x]
                tmp[x] = v
            x += 1
        x = 0
        while x < 32:
            snow[x] = tmp[x]
            x += 1

    def draw(self, buf, params, lx, ly, power, accumulate=False):
        lmap = lighting.LIGHT_MAP
        pow_q8 = int(power * 256.0 + 0.5)
        if pow_q8 < 0:
            pow_q8 = 0
        elif pow_q8 > 290:
            pow_q8 = 290

        # 1. Full 2x2 bilinear sub-pixel falling snowflakes with smooth fade-in,
        #    edge fade, settle fade, warm golden candlelight glints, and soft
        #    dissolve behind the bright flame core (zero blinking or snapping).
        i = 0
        while i < _MAX_FLAKES:
            f = self.flakes[i]
            if f[7] and f[6] > 0.02:
                fx = f[0]
                fy = f[1]
                x0 = int(fx) if fx >= 0.0 else int(fx) - 1
                y0 = int(fy) if fy >= 0.0 else int(fy) - 1
                if x0 >= -1 and x0 <= 31 and y0 >= -1 and y0 <= 30:
                    wx1 = int((fx - x0) * 256.0)
                    wy1 = int((fy - y0) * 256.0)
                    wx0 = 256 - wx1
                    wy0 = 256 - wy1

                    lx_i = x0 if x0 >= 0 else 0
                    if lx_i > 31:
                        lx_i = 31
                    ly_i = y0 if y0 >= 0 else 0
                    if ly_i > 31:
                        ly_i = 31
                    g_q8 = lmap[(ly_i << 5) + lx_i]
                    bri_q8 = int(f[4] * f[6] * 256.0)
                    sr = ((148 + ((108 * g_q8) >> 8)) * bri_q8) >> 8
                    sg = ((182 + ((48 * g_q8) >> 8)) * bri_q8) >> 8
                    sb = ((232 - ((44 * g_q8) >> 8)) * bri_q8) >> 8

                    # 2x2 bilinear splat with smooth flame-core occlusion ramp.
                    dy = 0
                    while dy < 2:
                        py = y0 + dy
                        if 0 <= py < 31:
                            wy = wy0 if dy == 0 else wy1
                            row = py << 7
                            dx = 0
                            while dx < 2:
                                px = x0 + dx
                                if 0 <= px < 32:
                                    w = ((wx0 if dx == 0 else wx1) * wy) >> 8
                                    if w > 3:
                                        o = row + (px << 2)
                                        bg_r = buf[o + 2]
                                        if bg_r < 154:
                                            if bg_r > 58:
                                                w = (w * (154 - bg_r)) // 96
                                            nb = buf[o] + ((sb * w) >> 8)
                                            ng = buf[o + 1] + ((sg * w) >> 8)
                                            nr = bg_r + ((sr * w) >> 8)
                                            buf[o] = 255 if nb > 255 else nb
                                            buf[o + 1] = 255 if ng > 255 else ng
                                            buf[o + 2] = 255 if nr > 255 else nr
                                dx += 1
                        dy += 1
            i += 1

        # 2. Subsurface-lit red wax pillar candle (x = 12..19, y = 21..30).
        lean_q8 = int(params.lean * 64.0) if params.lit else 0
        cyl_q8 = (87, 148, 210, 251, 251, 210, 148, 87)
        y = 21
        while y <= 30:
            sss_q8 = (((256 - (y - 21) * 56) * pow_q8) >> 8) if y <= 25 else 0
            row = y << 7
            lrow = y << 5
            x = 12
            while x <= 19:
                if y == 21 and (x == 12 or x == 19):
                    x += 1
                    continue
                cq = cyl_q8[x - 12]
                dx = ((x << 8) - 3968) - lean_q8
                if dx < 0:
                    dx = -dx
                dir_q8 = 256 - ((dx * 36) >> 8)
                if dir_q8 < 115:
                    dir_q8 = 115
                lq = lmap[lrow + x]
                sh = (((cq * dir_q8) >> 8) * (77 + ((200 * lq) >> 8))) >> 8
                sss_c = (sss_q8 * cq) >> 8
                r = 34 + ((210 * sh) >> 8) + ((72 * sss_c) >> 8)
                g = 5 + ((24 * sh) >> 8) + ((78 * sss_c) >> 8)
                b = 12 + ((10 * sh) >> 8) + ((12 * sss_q8) >> 8)
                o = row + (x << 2)
                buf[o] = 255 if b > 255 else b
                buf[o + 1] = 255 if g > 255 else g
                buf[o + 2] = 255 if r > 255 else r
                x += 1
            y += 1

        # 3. Melted cream wax drips catching warm candlelight.
        for x, y, sh in _DRIPS:
            lq = lmap[(y << 5) + x]
            v = int(sh * (82 + ((184 * lq) >> 8)))
            r = 42 + ((215 * v) >> 8)
            g = 38 + ((190 * v) >> 8)
            b = 44 + ((148 * v) >> 8) - ((18 * lq) >> 8)
            o = (y << 7) + (x << 2)
            buf[o] = 0 if b < 0 else (255 if b > 255 else b)
            buf[o + 1] = 255 if g > 255 else g
            buf[o + 2] = 255 if r > 255 else r

        # 4. Brass saucer under the candle (y = 31) with dancing specular glint.
        spec_x = 3968 + ((lean_q8 * 358) >> 8)
        row31 = 31 << 7
        lrow31 = 31 << 5
        x = 10
        while x <= 21:
            lq = lmap[lrow31 + x]
            d = (x << 8) - spec_x
            if d < 0:
                d = -d
            sp = 256 - ((d * 72) >> 8)
            sp = ((sp * pow_q8) >> 8) if sp > 0 else 0
            r = 52 + ((120 * lq) >> 8) + ((85 * sp) >> 8)
            g = 34 + ((86 * lq) >> 8) + ((75 * sp) >> 8)
            b = 12 + ((16 * lq) >> 8) + ((30 * sp) >> 8)
            o = row31 + (x << 2)
            buf[o] = 255 if b > 255 else b
            buf[o + 1] = 255 if g > 255 else g
            buf[o + 2] = 255 if r > 255 else r
            x += 1

        # 5. Evergreen holly boughs catching warm side-light.
        for x, y, sh in _HOLLY:
            lq = lmap[(y << 5) + x]
            base = 64 + sh * 49
            r = 4 + ((((38 * base) >> 8) * lq) >> 8) + ((22 * lq) >> 8)
            g = 20 + ((((96 * base) >> 8) * (115 + ((166 * lq) >> 8))) >> 8)
            b = 12 + ((((24 * base) >> 8) * (192 - ((64 * lq) >> 8))) >> 8)
            o = (y << 7) + (x << 2)
            buf[o] = 255 if b > 255 else b
            buf[o + 1] = 255 if g > 255 else g
            buf[o + 2] = 255 if r > 255 else r

        # 6. Ruby holly berries with subtle warm twinkle.
        tw = ((90 * pow_q8) >> 8) if params.brightness > 0.88 else 0
        for x, y, bright in _BERRIES:
            lq = lmap[(y << 5) + x]
            t_b = tw if bright else 0
            r = 85 + ((150 * lq) >> 8) + ((40 * t_b) >> 8)
            g = 8 + ((26 * lq) >> 8) + ((65 * t_b) >> 8)
            b = 18 + ((14 * lq) >> 8) + ((45 * t_b) >> 8)
            o = (y << 7) + (x << 2)
            buf[o] = 255 if b > 255 else b
            buf[o + 1] = 255 if g > 255 else g
            buf[o + 2] = 255 if r > 255 else r

        # 7. Candlelit accumulating/melting snowdrifts.
        if accumulate:
            snow = self.snow
            x = 0
            while x < 32:
                h = snow[x]
                if h > 0.06:
                    full = int(h)
                    frac = h - full
                    k = 0
                    while k < full:
                        yy = 31 - k
                        if yy < 0:
                            break
                        depth_from_top = full - 1 - k
                        surf = 256 if depth_from_top == 0 else (200 if depth_from_top <= 2 else 144)
                        lq = lmap[(yy << 5) + x]
                        ls = (lq * surf) >> 8
                        r = (((76 + ((80 * surf) >> 8)) * (108 + ((90 * lq) >> 8))) >> 8) + ((145 * ls) >> 8)
                        g = (((102 + ((86 * surf) >> 8)) * (118 + ((64 * lq) >> 8))) >> 8) + ((82 * ls) >> 8)
                        b = (((148 + ((72 * surf) >> 8)) * (141 - ((26 * lq) >> 8))) >> 8) + ((18 * ls) >> 8)
                        o = (yy << 7) + (x << 2)
                        buf[o] = 255 if b > 255 else b
                        buf[o + 1] = 255 if g > 255 else g
                        buf[o + 2] = 255 if r > 255 else r
                        k += 1
                    top_y = 31 - full
                    if top_y >= 0 and frac > 0.06:
                        lq = lmap[(top_y << 5) + x]
                        r = ((150 * (108 + ((90 * lq) >> 8))) >> 8) + ((155 * lq) >> 8)
                        g = ((182 * (118 + ((64 * lq) >> 8))) >> 8) + ((90 * lq) >> 8)
                        b = ((218 * (141 - ((26 * lq) >> 8))) >> 8) + ((20 * lq) >> 8)
                        if r > 255:
                            r = 255
                        if g > 255:
                            g = 255
                        if b > 255:
                            b = 255
                        alpha = int(frac * 255.0)
                        if alpha > 255:
                            alpha = 255
                        inv = 255 - alpha
                        o = (top_y << 7) + (x << 2)
                        buf[o] = (buf[o] * inv + b * alpha) >> 8
                        buf[o + 1] = (buf[o + 1] * inv + g * alpha) >> 8
                        buf[o + 2] = (buf[o + 2] * inv + r * alpha) >> 8
                x += 1
