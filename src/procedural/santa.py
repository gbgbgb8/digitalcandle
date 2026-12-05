"""Cosmic Santa views for Cosmic Unicorn (Original + Deluxe 24-bit styled).

Based on Cosmic Santa by GeoffW on the Pimoroni Forums:
https://forums.pimoroni.com/t/cosmic-santa/23552

Encodes the exact 124x31 sleigh + 3 reindeer parade (both prancing leg poses)
in 1,442 bytes of RLE flash data, streamed directly with zero extra RAM:
  - santa-classic: faithful original pixel art & palette (blink bug fixed)
  - santa-deluxe:  midnight twilight sky, crescent moon, twinkling stars,
                   Rudolph's pulsing ruby nose glow, warm sleigh lantern halo,
                   shaded 24-bit crimson/gold/caramel sprite, magic stardust
                   trail, silky 2x2 bilinear snow, and parallax moonlit hills.
"""

import dynamics

try:
    import micropython as _mp
except ImportError:
    _mp = None

if _mp is None:
    _ON_DEVICE = False
else:
    micropython = _mp
    _ON_DEVICE = True

_SPR_W = 124
_SPR_H = 31
_SIN = dynamics._SIN
_SIN_SCALE = dynamics._SIN_SCALE

# Exact RLE-encoded 124x31 sprite data for pose A (stride 1) and pose B (stride 2).
# Each byte: high nibble = pen index (0..9), low nibble = run_length - 1 (0..15).
_POSE_A = (
    b'e\x02P\x0f\x0f\x0f\x0f\x0f\x0f\x0f\x01e\x01pP0\x0f\x0f\x0f\x0f\x0f\x0f\x0f\x00\x80\x00e\x00P1\x0f\x0f'
    b'\x0f\x0f\x0f\x0f\x0f\x01e\x00P1\x0f\x0f\x0f\x0f\x0f\x0f\x0f\x03dS\x0f\x0f\x0f\x0f\x0f\x0f\x0e\x04csP\x0f'
    b'\x0f\x02 \x07 \x0f\x04 \x07 \x0f\x04 \x07 \x02\x04dsP\na\x0f\x01 \x01 \x07 \x01 \x0e'
    b' \x01 \x07 \x01 \x0e \x01 \x07 \x01 \x04a\x90au\x08c\x0f\x01 \x00 \x07 \x00 \x0f'
    b'\x00 \x00 \x07 \x00 \x0f\x00 \x00 \x07 \x00 \x00\x04`\x92`u\x07e\x0f\x00 \x01 \x00 '
    b'\x01 \x00 \x01 \x0f\x00 \x01 \x00 \x01 \x00 \x01 \x0f\x00 \x01 \x00 \x01 \x00 \x01 '
    b'\x00\x04a\x90av\x06e\x0f\x01"\x00 \x01 \x00"\x0f\x02"\x00 \x01 \x00"\x0f\x02"\x00 \x01'
    b' \x00"\x01\x04dv\x04c\x01a\x0f\x04 \x03 \x0f\x08 \x03 \x0f\x08 \x03 \x04\x04ev\x02d'
    b'\x01a\x0f\x04 \x03 \x0f\x08 \x03 \x0f\x08 \x03 \x04\x04fu\x01e\x01`\x0f\x06 1 \x0f\n'
    b' 1 \x0f\n 1 \x05\x04oc\x02\x80\x0f\x063\x0f\n3\x0f\n3\x05\x04oc\x0f\t0\x001'
    b'\x000\x0f\x080\x001\x000\x0f\x080\x001\x000\x04\x04n\x90c\x0f\t5\x0f\x085\x0f\x085\x04\x04'
    b'm\x92b\r5\x051a1\x0c5\x051a1\x0c5\x051a1\x04\x05m\x90b\n9 6a1'
    b'\x089 6a1\x089 6a1\x04\x05oa\t0\x017 4@3@\x070\x017 4@'
    b'3@\x070\x017 4@3@\x04\x05e\x90j\x0c3$5@1@\x0b3$5@1@\x0b3'
    b'$5@1@\x05\x05d\x92i\x0c#3 6A\x0c#3 6A\x0c#3 6A\x06\x06d\x90'
    b'i\x04q\x02#7 7\t#7 7\t#7 7\x07\x07mp\x04r!\x037/#\x027/'
    b'#\x027 6\x08\x07mp\x04p\x00q\x056 5\x0f\x006 5\x0f\x006 5\t\x07pk\x00'
    b'p\x04p\x01p\x062A\x050@\x0f\x012A\x050@\x0f\x012A\x050@\t\x07pk\x00p\x04'
    b'p\t1A\x060@\x0f\x011A\x060@\x0f\x011A\x060@\t\x07p\x0cp\x04p\t1A\x06'
    b'0@\x0f\x011A\x060@\x0f\x011A\x060@\t\x06q\x0cq\x02q\t1A\x060@\x0f\x011'
    b'A\x060@\x0f\x011A\x060@\t\x06q\x0cq\x02q\n1A\x050@\x0f\x021A\x050@\x0f'
    b'\x021A\x050@\t\x00\x7fz\x0b1A\x050@\x0f\x021A\x050@\x0f\x021A\x050@\t\x00'
    b'\x7fy\x0c#\x05!\x0f\x02#\x05!\x0f\x02#\x05!\t'
)

_POSE_B = (
    b'e\x02P\x0f\x0f\x0f\x0f\x0f\x0f\x0f\x01e\x01pP0\x0f\x0f\x0f\x0f\x0f\x0f\x0f\x00\x80\x00e\x00P1\x0f\x0f'
    b'\x0f\x0f\x0f\x0f\x0f\x01e\x00P1\x0f\x0f\x0f\x0f\x0f\x0f\x0f\x03dS\x0f\x0f\x0f\x0f\x0f\x0f\x0e\x04csP\x0f'
    b'\x0f\x02 \x07 \x0f\x04 \x07 \x0f\x04 \x07 \x02\x04dsP\na\x0f\x01 \x01 \x07 \x01 \x0e'
    b' \x01 \x07 \x01 \x0e \x01 \x07 \x01 \x04a\x90au\x08c\x0f\x01 \x00 \x07 \x00 \x0f'
    b'\x00 \x00 \x07 \x00 \x0f\x00 \x00 \x07 \x00 \x00\x04`\x92`u\x07e\x0f\x00 \x01 \x00 '
    b'\x01 \x00 \x01 \x0f\x00 \x01 \x00 \x01 \x00 \x01 \x0f\x00 \x01 \x00 \x01 \x00 \x01 '
    b'\x00\x04a\x90av\x06e\x0f\x01"\x00 \x01 \x00"\x0f\x02"\x00 \x01 \x00"\x0f\x02"\x00 \x01'
    b' \x00"\x01\x04dv\x04c\x01a\x0f\x04 \x03 \x0f\x08 \x03 \x0f\x08 \x03 \x04\x04ev\x02d'
    b'\x01a\x0f\x04 \x03 \x0f\x08 \x03 \x0f\x08 \x03 \x04\x04fu\x01e\x01`\x0f\x06 1 \x0f\n'
    b' 1 \x0f\n 1 \x05\x04oc\x02\x80\x0f\x063\x0f\n3\x0f\n3\x05\x04oc\x0f\t0\x001'
    b'\x000\x0f\x080\x001\x000\x0f\x080\x001\x000\x04\x04n\x90c\x0f\t5\x0f\x085\x0f\x085\x04\x04'
    b'm\x92b\r5\x051a1\x0c5\x051a1\x0c5\x051a1\x04\x05m\x90b\n9 6a1'
    b'\x089 6a1\x089 6a1\x04\x05oa\t0\x017 4@3@\x070\x017 4@'
    b'3@\x070\x017 4@3@\x04\x05e\x90j\x0c3$5@1@\x0b3$5@1@\x0b3'
    b'$5@1@\x05\x05d\x92i\x0c#3 6A\x0c#3 6A\x0c#3 6A\x06\x06d\x90'
    b'i\x04q\x02#7 7\t#7 7\t#7 7\x07\x07mp\x04r!\x037/#\x027/'
    b'#\x027 6\x08\x07mp\x04p\x00q\x056 5\x0f\x006 5\x0f\x006 5\t\x07pk\x00'
    b'p\x04p\x01p\x062A\x050\x0f\x022A\x050\x0f\x022A\x050\n\x07pk\x00p\x04p\t1'
    b'\x01A\x040B\x00@\r1\x01A\x040B\x00@\r1\x01A\x040B\x00@\x05\x07p\x0cp\x04p'
    b'\t1\x02A\x030\x02A\r1\x02A\x030\x02A\r1\x02A\x030\x02A\x05\x06q\x0cq\x02q\t'
    b'1\x02!\x030\x03 \r1\x02!\x030\x03 \r1\x02!\x030\x03 \x05\x06q\x0cq\x02q\n1'
    b'\x070\x0f\x031\x070\x0f\x031\x070\n\x00\x7fz\x0b1\x070\x0f\x031\x070\x0f\x031\x070\n\x00'
    b'\x7fy\x0c!\x07!\x0f\x02!\x07!\x0f\x02!\x07!\t'
)

# Faithful original palette from cosmicsanta.txt (R, G, B)
_ORIG_PAL = (
    (0, 0, 32),      # 0: night
    (0, 0, 0),       # 1: black
    (150, 75, 0),    # 2: brown (antlers, harness, hooves)
    (200, 125, 0),   # 3: lbrown (reindeer body)
    (100, 100, 0),   # 4: mbrown (reindeer collar/legs)
    (255, 255, 255), # 5: white (Santa beard/trim)
    (255, 0, 0),     # 6: red (sleigh, Santa, noses)
    (0, 255, 0),     # 7: green (sack, sleigh runners)
    (0, 0, 255),     # 8: blue (sleigh accents)
    (255, 255, 0),   # 9: yellow (sleigh stars)
)

# Twinkling background stars for Deluxe mode: (x, y, phase, brightness)
_STARS = (
    (2, 11, 0.2, 0.72), (11, 2, 1.1, 0.95), (16, 5, 2.4, 0.65),
    (22, 1, 0.8, 0.88), (27, 4, 3.6, 0.92), (30, 9, 4.9, 0.70),
    (14, 10, 5.5, 0.58), (24, 12, 1.9, 0.78), (8, 15, 3.1, 0.52),
    (19, 8, 4.2, 0.82), (29, 15, 0.5, 0.60), (1, 17, 2.8, 0.55),
    (13, 1, 4.7, 0.62), (25, 6, 1.4, 0.68),
)

# Warm ivory crescent moon pixels in upper-left sky: (x, y, brightness 0..255)
_MOON = (
    (4, 2, 150), (5, 2, 235), (6, 2, 185),
    (3, 3, 215), (4, 3, 255),
    (3, 4, 235), (4, 4, 240),
    (3, 5, 215), (4, 5, 255),
    (4, 6, 165), (5, 6, 235), (6, 6, 175),
)


def _sky_py(buf, rud_on, rx16, ry16, r_amp, lan_on, lx16, ly16):
    y = 0
    while y < 32:
        base_r = 1 + (y >> 4)
        base_g = 3 + ((y * 5) >> 5)
        base_b = 14 + ((y * 22) >> 5)
        row = y << 7
        dy_r = (y << 4) - ry16
        dy_r2 = (dy_r * dy_r) >> 8
        dy_l = (y << 4) - ly16
        dy_l2 = (dy_l * dy_l) >> 8
        x = 0
        while x < 32:
            r = base_r
            g = base_g
            b = base_b
            if rud_on:
                dx = (x << 4) - rx16
                d2 = ((dx * dx) >> 8) + dy_r2
                if d2 < 100:
                    t = 100 - d2
                    k = (t * t * r_amp) >> 14
                    r += k
                    g += k >> 3
                    b += k >> 4
            if lan_on:
                dx = (x << 4) - lx16
                d2 = ((dx * dx) >> 8) + dy_l2
                if d2 < 128:
                    t = 128 - d2
                    k = (t * t * 62) >> 14
                    r += k
                    g += (k * 165) >> 8
                    b += (k * 48) >> 8
            o = row + (x << 2)
            buf[o] = 255 if b > 255 else b
            buf[o + 1] = 255 if g > 255 else g
            buf[o + 2] = 255 if r > 255 else r
            buf[o + 3] = 0
            x += 1
        y += 1


if _ON_DEVICE:

    @micropython.viper
    def _sky_fast(
        buf: ptr8,
        rud_on: int, rx16: int, ry16: int, r_amp: int,
        lan_on: int, lx16: int, ly16: int,
    ):
        y = 0
        while y < 32:
            base_r = 1 + (y >> 4)
            base_g = 3 + ((y * 5) >> 5)
            base_b = 14 + ((y * 22) >> 5)
            row = y << 7
            dy_r = (y << 4) - ry16
            dy_r2 = (dy_r * dy_r) >> 8
            dy_l = (y << 4) - ly16
            dy_l2 = (dy_l * dy_l) >> 8
            x = 0
            while x < 32:
                r = base_r
                g = base_g
                b = base_b
                if rud_on != 0:
                    dx = (x << 4) - rx16
                    d2 = ((dx * dx) >> 8) + dy_r2
                    if d2 < 100:
                        t = 100 - d2
                        k = (t * t * r_amp) >> 14
                        r += k
                        g += k >> 3
                        b += k >> 4
                if lan_on != 0:
                    dx = (x << 4) - lx16
                    d2 = ((dx * dx) >> 8) + dy_l2
                    if d2 < 128:
                        t = 128 - d2
                        k = (t * t * 62) >> 14
                        r += k
                        g += (k * 165) >> 8
                        b += (k * 48) >> 8
                if b > 255:
                    b = 255
                if g > 255:
                    g = 255
                if r > 255:
                    r = 255
                o = row + (x << 2)
                buf[o] = b
                buf[o + 1] = g
                buf[o + 2] = r
                buf[o + 3] = 0
                x += 1
            y += 1


class Scene:
    def __init__(self, seed):
        self.rng = dynamics.Rng(seed ^ 0x5A17AC1A)

        self.x = -126.0       # sprite left edge in screen coords (-126 .. +34)
        self.stride_t = 0.0
        self.pose = 0
        self.stride_edge = False
        self.t = 0.0
        self.hill_x = 0.0

        # Silky 2x2 bilinear snow flakes for Deluxe mode
        self.flakes = []
        i = 0
        while i < 16:
            layer = i % 3
            if layer == 0:
                vy, bri, wk = self.rng.uniform(2.2, 3.2), self.rng.uniform(0.36, 0.52), 0.65
            elif layer == 1:
                vy, bri, wk = self.rng.uniform(3.3, 4.4), self.rng.uniform(0.56, 0.74), 0.95
            else:
                vy, bri, wk = self.rng.uniform(4.5, 5.8), self.rng.uniform(0.78, 0.96), 1.25
            self.flakes.append([
                self.rng.uniform(0.0, 31.0),
                self.rng.uniform(0.0, 26.0),
                vy,
                self.rng.uniform(0.0, 6.283),
                bri,
                wk,
            ])
            i += 1

        # Twinkling magic stardust particles trailing behind Santa's sleigh
        self.dust = []
        i = 0
        while i < 14:
            self.dust.append([0.0, 0.0, 0.0, 0.0, 0.0])  # x, y, vx, vy, life (0..1)
            i += 1
        self.dust_timer = 0.0

    def reset(self):
        self.x = -124.0
        self.stride_t = 0.0
        self.pose = 0

    def step(self, dt=dynamics.DT, boost=False, deluxe=True):
        self.t += dt
        speed = 26.0 if boost else 15.5
        self.x += speed * dt
        if self.x > 36.0:
            self.x = -126.0

        # Prancing leg stride toggle (~3.2 steps/sec, faster on boost)
        self.stride_t += dt * (4.8 if boost else 3.0)
        new_pose = int(self.stride_t) & 1
        self.stride_edge = (new_pose != self.pose)
        self.pose = new_pose

        if not deluxe:
            return

        self.hill_x += (4.5 if boost else 2.6) * dt

        # Step silky flight snow (drifts gently leftward against sleigh motion)
        sin_lut = _SIN
        scale = _SIN_SCALE
        t = self.t
        wind = -7.5 if boost else -4.2
        i = 0
        while i < len(self.flakes):
            f = self.flakes[i]
            sway = sin_lut[int((t * 1.4 + f[3]) * scale) & 255] * 1.1
            nx = f[0] + (wind * f[5] + sway) * dt
            if nx < -1.2:
                nx += 33.4
            elif nx >= 32.2:
                nx -= 33.4
            ny = f[1] + f[2] * dt
            if ny >= 29.0:
                ny = -1.0
                nx = self.rng.uniform(0.0, 31.5)
            f[0] = nx
            f[1] = ny
            i += 1

        # Spawn magic stardust behind Santa's sleigh runners when sleigh is on screen
        self.dust_timer -= dt * (2.2 if boost else 1.0)
        sleigh_tail_x = self.x + 2.0
        if self.dust_timer <= 0.0 and -2.0 <= sleigh_tail_x <= 32.0:
            self.dust_timer = self.rng.uniform(0.06, 0.14)
            for p in self.dust:
                if p[4] <= 0.0:
                    p[0] = sleigh_tail_x + self.rng.uniform(-1.0, 2.0)
                    p[1] = self.rng.uniform(16.0, 27.0)
                    p[2] = self.rng.uniform(-4.5, -1.5)
                    p[3] = self.rng.uniform(-0.8, 1.6)
                    p[4] = 1.0
                    break

        for p in self.dust:
            if p[4] > 0.0:
                p[0] += p[2] * dt
                p[1] += p[3] * dt
                p[4] -= dt * 0.85
                if p[4] < 0.0:
                    p[4] = 0.0

    def draw(self, buf, deluxe=True):
        if deluxe:
            self._draw_deluxe(buf)
        else:
            self._draw_classic(buf)

    def _draw_classic(self, buf):
        # Faithful cosmicsanta.txt look: night (0,0,32) + white snow line at y=31.
        i = 0
        while i < 4096:
            buf[i] = 32
            buf[i + 1] = 0
            buf[i + 2] = 0
            buf[i + 3] = 0
            i += 4

        # White snow line along row 31
        row31 = 31 << 7
        x = 0
        while x < 32:
            o = row31 + (x << 2)
            buf[o] = 255
            buf[o + 1] = 255
            buf[o + 2] = 255
            x += 1

        # Stream RLE directly (zero extra RAM, skips transparent runs in O(1)).
        rle = _POSE_A if self.pose == 0 else _POSE_B
        pal = _ORIG_PAL
        ox = int(self.x)
        y = 0
        sx = 0
        drow = 0
        for b in rle:
            c = b >> 4
            n = (b & 0x0F) + 1
            if c != 0:
                px0 = ox + sx
                px1 = px0 + n
                if px1 > 0 and px0 < 32:
                    if px0 < 0:
                        px0 = 0
                    if px1 > 32:
                        px1 = 32
                    cr, cg, cb = pal[c]
                    px = px0
                    while px < px1:
                        o = drow + (px << 2)
                        buf[o] = cb
                        buf[o + 1] = cg
                        buf[o + 2] = cr
                        px += 1
            sx += n
            if sx >= _SPR_W:
                sx -= _SPR_W
                y += 1
                drow = y << 7

    def _draw_deluxe(self, buf):
        sin_lut = _SIN
        scale = _SIN_SCALE
        t = self.t
        ox = int(self.x)
        # Gentle buoyant hover bob as the sleigh flies over the snow hills
        bob = sin_lut[int(t * 2.2 * scale) & 255]
        y_off = -2 if bob < -0.35 else (-1 if bob < 0.45 else 0)

        # Rudolph's pulsing ruby nose position & Santa's warm sleigh lantern position
        rud_x = self.x + 115.5
        rud_y = 16.5 + y_off
        rud_pulse = 0.85 + 0.15 * sin_lut[int(t * 5.2 * scale) & 255]
        lan_x = self.x + 18.0
        lan_y = 11.0 + y_off

        rud_on = (-10.0 <= rud_x <= 42.0)
        lan_on = (-12.0 <= lan_x <= 44.0)

        # 1. Midnight-indigo winter twilight sky + Rudolph ruby halo + sleigh glow.
        rx16 = int(rud_x * 16.0)
        ry16 = int(rud_y * 16.0)
        r_amp = int(238.0 * rud_pulse)
        lx16 = int(lan_x * 16.0)
        ly16 = int(lan_y * 16.0)
        if _ON_DEVICE:
            _sky_fast(buf, 1 if rud_on else 0, rx16, ry16, r_amp, 1 if lan_on else 0, lx16, ly16)
        else:
            _sky_py(buf, 1 if rud_on else 0, rx16, ry16, r_amp, 1 if lan_on else 0, lx16, ly16)

        # 2. Twinkling winter stars.
        for sx, sy, ph, bri in _STARS:
            tw = 0.55 + 0.45 * sin_lut[int((t * 1.9 + ph) * scale) & 255]
            v = int(bri * tw * 175.0)
            o = (sy << 7) + (sx << 2)
            nr = buf[o + 2] + ((v * 235) >> 8)
            ng = buf[o + 1] + ((v * 242) >> 8)
            nb = buf[o] + v
            buf[o] = 255 if nb > 255 else nb
            buf[o + 1] = 255 if ng > 255 else ng
            buf[o + 2] = 255 if nr > 255 else nr

        # 3. Warm ivory crescent moon in upper-left sky.
        for mx, my, mv in _MOON:
            o = (my << 7) + (mx << 2)
            buf[o + 2] = (mv * 245) >> 8
            buf[o + 1] = (mv * 238) >> 8
            buf[o] = (mv * 205) >> 8

        # 4. Parallax moonlit snowy hills at the bottom (rows 27..31).
        hx = self.hill_x
        x = 0
        while x < 32:
            h = 2.6 + 1.15 * sin_lut[int((x * 0.22 + hx * 0.45) * scale) & 255] + 0.55 * sin_lut[int((x * 0.48 + hx * 0.85) * scale) & 255]
            top_y = int(32.0 - h)
            if top_y < 27:
                top_y = 27
            y = top_y
            while y < 32:
                crest = 1 if y == top_y else 0
                r = 118 if crest else 78
                g = 144 if crest else 102
                b = 188 if crest else 148
                # Subtle ruby/warm moonlight bounce when Rudolph or sleigh passes above
                if rud_on:
                    dx = x - rud_x
                    if -10.0 < dx < 10.0:
                        k = int((1.0 - abs(dx) * 0.1) * 52.0 * rud_pulse)
                        r += k
                        g += k >> 3
                if lan_on:
                    dx = x - lan_x
                    if -12.0 < dx < 12.0:
                        k = int((1.0 - abs(dx) / 12.0) * 34.0)
                        r += k
                        g += (k * 175) >> 8
                o = (y << 7) + (x << 2)
                buf[o] = 255 if b > 255 else b
                buf[o + 1] = 255 if g > 255 else g
                buf[o + 2] = 255 if r > 255 else r
                y += 1
            x += 1

        # 5. Silky 2x2 bilinear falling snow catching Rudolph & sleigh glow.
        for f in self.flakes:
            fx, fy = f[0], f[1]
            x0 = int(fx) if fx >= 0.0 else int(fx) - 1
            y0 = int(fy) if fy >= 0.0 else int(fy) - 1
            if -1 <= x0 <= 31 and -1 <= y0 <= 29:
                wx1 = int((fx - x0) * 256.0)
                wy1 = int((fy - y0) * 256.0)
                wx0 = 256 - wx1
                wy0 = 256 - wy1
                bri_q8 = int(f[4] * 210.0)
                sr = (160 * bri_q8) >> 8
                sg = (188 * bri_q8) >> 8
                sb = (232 * bri_q8) >> 8
                if rud_on:
                    dx = fx - rud_x
                    dy = fy - rud_y
                    d2 = dx * dx + dy * dy
                    if d2 < 81.0:
                        g_r = int((1.0 - d2 / 81.0) * 115.0 * rud_pulse)
                        sr += g_r
                        sg += g_r >> 2
                dy = 0
                while dy < 2:
                    py = y0 + dy
                    if 0 <= py < 30:
                        wy = wy0 if dy == 0 else wy1
                        row = py << 7
                        dx = 0
                        while dx < 2:
                            px = x0 + dx
                            if 0 <= px < 32:
                                w = ((wx0 if dx == 0 else wx1) * wy) >> 8
                                if w > 4:
                                    o = row + (px << 2)
                                    nb = buf[o] + ((sb * w) >> 8)
                                    ng = buf[o + 1] + ((sg * w) >> 8)
                                    nr = buf[o + 2] + ((sr * w) >> 8)
                                    buf[o] = 255 if nb > 255 else nb
                                    buf[o + 1] = 255 if ng > 255 else ng
                                    buf[o + 2] = 255 if nr > 255 else nr
                            dx += 1
                    dy += 1

        # 6. Twinkling golden-white magic stardust trail behind Santa's sleigh.
        for p in self.dust:
            if p[4] > 0.05:
                px = int(p[0])
                py = int(p[1])
                if 0 <= px < 32 and 0 <= py < 30:
                    tw = 0.6 + 0.4 * sin_lut[int((t * 14.0 + px * 1.7) * scale) & 255]
                    v = int(p[4] * tw * 230.0)
                    o = (py << 7) + (px << 2)
                    nr = buf[o + 2] + v
                    ng = buf[o + 1] + ((v * 215) >> 8)
                    nb = buf[o] + ((v * 110) >> 8)
                    buf[o] = 255 if nb > 255 else nb
                    buf[o + 1] = 255 if ng > 255 else ng
                    buf[o + 2] = 255 if nr > 255 else nr

        # 7. Shaded 24-bit Santa sleigh + 3 reindeer sprite (zero-RAM RLE stream)!
        rle = _POSE_A if self.pose == 0 else _POSE_B
        star_tw = int(20.0 * sin_lut[int(t * 7.5 * scale) & 255])
        rud_g = int(42 + 48 * rud_pulse)
        rud_b = int(28 + 34 * rud_pulse)
        y = 0
        sx = 0
        for byte_v in rle:
            c = byte_v >> 4
            n = (byte_v & 0x0F) + 1
            if c != 0:
                dy = y + y_off
                if 0 <= dy < 32:
                    px0 = ox + sx
                    px1 = px0 + n
                    if px1 > 0 and px0 < 32:
                        if px0 < 0:
                            px0 = 0
                        if px1 > 32:
                            px1 = 32
                        shade = 264 - (y * 3)
                        if c == 2:      # antlers / harness -> warm chestnut
                            r, g, b = 128, 66, 26
                        elif c == 3:    # reindeer body -> warm shaded caramel
                            r = (212 * shade) >> 8
                            g = (132 * shade) >> 8
                            b = (52 * shade) >> 8
                        elif c == 4:    # reindeer trim/back legs -> deep bronze-umber
                            r = (140 * shade) >> 8
                            g = (88 * shade) >> 8
                            b = (32 * shade) >> 8
                        elif c == 5:    # Santa beard / fluffy fur trim -> warm snow-cream
                            r, g, b = 248, 240, 228
                        elif c == 6:    # red: sleigh vs Rudolph's glowing nose vs trailing noses
                            if sx >= 110:
                                r, g, b = 255, rud_g, rud_b
                            elif sx >= 48:
                                r, g, b = 155, 36, 26
                            else:
                                r = (225 * shade) >> 8
                                g = (24 * shade) >> 8
                                b = (32 * shade) >> 8
                        elif c == 7:    # green: toy sack (upper) vs gilded gold runners (lower)
                            if y >= 20:
                                r, g, b = 238, 188, 52
                            else:
                                r = (28 * shade) >> 8
                                g = (148 * shade) >> 8
                                b = (62 * shade) >> 8
                        elif c == 8:    # blue sleigh accents -> soft royal frost blue
                            r, g, b = 68, 132, 235
                        else:           # 9: yellow sleigh stars -> twinkling warm gold
                            r = 255
                            g = 225 + star_tw
                            b = 115 + star_tw
                        if r > 255:
                            r = 255
                        if g > 255:
                            g = 255
                        if b > 255:
                            b = 255
                        drow = dy << 7
                        px = px0
                        while px < px1:
                            o = drow + (px << 2)
                            buf[o] = b
                            buf[o + 1] = g
                            buf[o + 2] = r
                            px += 1
            sx += n
            if sx >= _SPR_W:
                sx -= _SPR_W
                y += 1
