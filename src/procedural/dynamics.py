"""Stand-in for CANDLE-1's dynamics.

The published model card describes eight damped oscillators in a whitened
latent space, plus wind and liveliness that wander on their own. The real
frequencies, coupling, and whitening are not released yet. This module is a
smooth, non-repeating substitute with the same shape: eight driven oscillators,
a slow wind, a slow liveliness, and a temperament seed.

Also tracks blow-out, glowing ember cooldown, rising smoke wisp, and relight
flare when the user holds/taps the blow button.

When firmware/ lands, replace State.step with the published update and keep
the rest of the renderer.
"""

import array
import math

DT = 1.0 / 60.0
BLOW_SNUFF_S = 0.85
SMOKE_DURATION_S = 6.0

EVENT_NONE = 0
EVENT_FLICKER = 1
EVENT_SURGE = 2
EVENT_BREEZE = 3
EVENT_HUSH = 4

_SIN_N = 256
_SIN_SCALE = _SIN_N / (2.0 * math.pi)
_SIN = array.array("f", [math.sin(i * 2.0 * math.pi / _SIN_N) for i in range(_SIN_N)])


def fast_sin(x):
    return _SIN[int(x * _SIN_SCALE) & 255]


class Rng:
    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF
        if self.s == 0:
            self.s = 1

    def u32(self):
        x = self.s
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.s = x & 0xFFFFFFFF
        return self.s

    def unit(self):
        return (self.u32() & 0xFFFFFF) / 16777216.0

    def uniform(self, lo, hi):
        return lo + (hi - lo) * self.unit()


def seed_from_bytes(data):
    """FNV-1a over the Pico's unique id, so each board has its own resting pose."""
    n = 2166136261
    for b in data:
        n ^= b
        n = (n * 16777619) & 0xFFFFFFFF
    if n == 0:
        n = 1
    return n


class Oscillator:
    def __init__(self, rng):
        self.omega = rng.uniform(1.8, 6.5)
        self.w2 = self.omega * self.omega
        self.damp2w = 2.0 * rng.uniform(0.18, 0.42) * self.omega
        self.rest = rng.uniform(-0.2, 0.2)
        self.phase = rng.uniform(0.0, 6.2831853)
        self.phase2 = self.phase * 1.61803
        self.drive_freq = self.omega * rng.uniform(0.41, 0.79)
        self.drive_freq2 = self.drive_freq * 2.39996
        self.drive_amp = rng.uniform(0.35, 0.85)
        self.drive_amp2 = self.drive_amp * 0.28
        self.x = self.rest
        self.v = 0.0

    def step(self, t, dt, energy):
        sin_lut = _SIN
        scale = _SIN_SCALE
        drive = (
            sin_lut[int((t * self.drive_freq + self.phase) * scale) & 255] * self.drive_amp
            + sin_lut[int((t * self.drive_freq2 + self.phase2) * scale) & 255] * self.drive_amp2
        )
        target = self.rest + drive * energy
        accel = self.w2 * (target - self.x) - self.damp2w * self.v
        v = self.v + accel * dt
        x = self.x + v * dt
        if x > 1.8:
            x = 1.8
            if v > 0.0:
                v = 0.0
        elif x < -1.8:
            x = -1.8
            if v < 0.0:
                v = 0.0
        self.x = x
        self.v = v


class State:
    def __init__(self, seed, event_seed=None):
        self.seed = seed & 0xFFFFFFFF
        rng = Rng(self.seed)
        es = (self.seed ^ 0x51A7F00D) if event_seed is None else (event_seed & 0xFFFFFFFF)
        self.rng = Rng(es)
        self.osc = [Oscillator(rng) for _ in range(8)]
        self.t = rng.uniform(40.0, 90.0)
        self.wind_phase = rng.uniform(0.0, 6.2831853)
        self.live_phase = rng.uniform(0.0, 6.2831853)
        self.gust = 0.0
        self.gust_sign = 1.0 if rng.unit() >= 0.5 else -1.0
        self.wind = 0.0
        self.liveliness = 1.0

        # Lifelike occasional candle character events (flicker, surge, breeze, hush).
        self.event_kind = EVENT_NONE
        self.event_age = 0.0
        self.event_dur = 0.0
        self.event_amp = 0.0
        self.event_dir = 1.0
        self.event_freq = 12.0
        self.next_event_in = 999.0  # disabled during boot warm-up

        self.surge = 0.0
        self.flicker_pulse = 0.0
        self.breeze = 0.0
        self.calm = 0.0

        self.lit = True
        self.ignite = 1.0
        self.blow_time = 0.0
        self.need_release = False
        self.ember = 0.0
        self.smoke_age = SMOKE_DURATION_S
        self.smoke_dir = self.gust_sign

        # Let the springs leave their resting pose before the first frame.
        n = 0
        while n < 180:
            self.step(False, DT)
            n += 1

        # First character moment arrives naturally a few seconds after boot.
        self.next_event_in = self.rng.uniform(2.5, 5.0)

    def _start_event(self):
        r = self.rng.unit()
        if r < 0.34:
            # Quick real-candle sputter / double-wink flicker.
            self.event_kind = EVENT_FLICKER
            self.event_dur = self.rng.uniform(0.85, 1.55)
            self.event_amp = self.rng.uniform(0.65, 1.05)
            self.event_freq = self.rng.uniform(13.0, 21.0)
        elif r < 0.64:
            # Passing room breeze / winter draft (leans flame & sweeps snow).
            self.event_kind = EVENT_BREEZE
            self.event_dur = self.rng.uniform(1.8, 3.4)
            self.event_amp = self.rng.uniform(0.55, 1.15)
            self.event_dir = 1.0 if self.rng.unit() >= 0.5 else -1.0
            self.event_freq = self.rng.uniform(6.0, 10.0)
        elif r < 0.88:
            # Wax-pool drink: flame grows tall, bright, and warm, then settles.
            self.event_kind = EVENT_SURGE
            self.event_dur = self.rng.uniform(2.8, 4.8)
            self.event_amp = self.rng.uniform(0.65, 1.05)
            self.event_freq = self.rng.uniform(3.5, 5.5)
        else:
            # Brief hushed still-air spell so the active moments stand out.
            self.event_kind = EVENT_HUSH
            self.event_dur = self.rng.uniform(2.6, 4.4)
            self.event_amp = self.rng.uniform(0.65, 1.0)
        self.event_age = 0.0

    def _step_events(self, dt):
        target_surge = 0.0
        target_flicker = 0.0
        target_breeze = 0.0
        target_calm = 0.0

        if self.event_kind == EVENT_NONE:
            self.next_event_in -= dt
            if self.next_event_in <= 0.0:
                self._start_event()
        else:
            self.event_age += dt
            u = self.event_age / self.event_dur
            if u >= 1.0:
                self.event_kind = EVENT_NONE
                self.next_event_in = self.rng.uniform(4.0, 10.5)
            else:
                sin_lut = _SIN
                scale = _SIN_SCALE
                # Smooth bell envelope: sin(pi * u).
                env = sin_lut[int(u * 128.0) & 255]
                if env < 0.0:
                    env = 0.0
                amp = self.event_amp

                if self.event_kind == EVENT_FLICKER:
                    # Sharp dip-and-rebound sputter (quick attack, decaying flutter).
                    env_f = env * (1.15 - 0.5 * u)
                    osc1 = sin_lut[int(self.event_age * self.event_freq * scale) & 255]
                    osc2 = sin_lut[int(self.event_age * (self.event_freq * 1.73) * scale) & 255]
                    wave = osc1 * 0.65 + osc2 * 0.35
                    target_flicker = wave * env_f * amp * 0.72
                    # Slight height duck on the dips, small pop on the rebounds.
                    target_surge = (wave * 0.22 - 0.08) * env_f * amp

                elif self.event_kind == EVENT_BREEZE:
                    # Quick gust arrival with a softer trailing tail.
                    if u < 0.28:
                        b_env = sin_lut[int((u / 0.28) * 64.0) & 255]
                    else:
                        rem = (1.0 - u) / 0.72
                        b_env = rem * rem
                    ripple = 1.0 + 0.24 * sin_lut[int(self.event_age * self.event_freq * scale) & 255]
                    target_breeze = self.event_dir * b_env * ripple * amp
                    target_flicker = b_env * 0.32 * amp * sin_lut[int(self.event_age * 14.0 * scale) & 255]
                    target_surge = -0.14 * b_env * amp

                elif self.event_kind == EVENT_SURGE:
                    # Slow, warm growth into a tall bright flame, then graceful settle.
                    s_env = env * env
                    shimmer = 1.0 + 0.10 * sin_lut[int(self.event_age * self.event_freq * scale) & 255]
                    target_surge = 0.32 * s_env * shimmer * amp
                    target_flicker = 0.14 * s_env * amp

                elif self.event_kind == EVENT_HUSH:
                    target_calm = env * amp

        # Smoothly follow targets so transitions never pop.
        k_fast = 14.0 * dt
        if k_fast > 1.0:
            k_fast = 1.0
        k_med = 5.5 * dt
        if k_med > 1.0:
            k_med = 1.0
        k_slow = 3.2 * dt
        if k_slow > 1.0:
            k_slow = 1.0

        self.flicker_pulse += (target_flicker - self.flicker_pulse) * k_fast
        self.breeze += (target_breeze - self.breeze) * k_med
        self.surge += (target_surge - self.surge) * k_slow
        self.calm += (target_calm - self.calm) * k_slow

    def snuff(self):
        self.lit = False
        self.ignite = 0.0
        self.blow_time = 0.0
        self.ember = 1.0
        self.smoke_age = 0.0
        self.smoke_dir = self.gust_sign
        self.gust = 0.0

    def relight(self):
        self.lit = True
        self.ignite = 0.04
        self.blow_time = 0.0
        self.ember = 0.0
        self.smoke_age = SMOKE_DURATION_S
        self.gust = 0.0

    def step(self, blowing, dt=DT):
        self.t += dt

        if not blowing:
            self.need_release = False

        if self.lit:
            if blowing and not self.need_release:
                self.blow_time += dt
                self.gust += 3.0 * dt
                if self.gust > 1.55:
                    self.gust = 1.55
                if self.blow_time >= BLOW_SNUFF_S:
                    self.snuff()
                    self.need_release = True
            else:
                self.blow_time -= dt * 2.2
                if self.blow_time < 0.0:
                    self.blow_time = 0.0
                self.gust -= self.gust * 2.8 * dt
                if self.gust < 0.001:
                    self.gust = 0.0
            if self.lit and self.ignite < 1.0:
                self.ignite += dt * 1.65
                if self.ignite > 1.0:
                    self.ignite = 1.0
        else:
            if blowing and not self.need_release:
                self.relight()
                self.need_release = True
            else:
                if self.ember > 0.0:
                    self.ember -= dt * 0.42
                    if self.ember < 0.0:
                        self.ember = 0.0
                if self.smoke_age < SMOKE_DURATION_S:
                    self.smoke_age += dt

        self._step_events(dt)

        sin_lut = _SIN
        scale = _SIN_SCALE
        t = self.t
        wp = self.wind_phase
        self.wind = (
            sin_lut[int((t * 0.23 + wp) * scale) & 255] * 0.65
            + sin_lut[int((t * 0.067 + wp * 1.3) * scale) & 255] * 0.35
        )
        base_live = 0.84 + 0.2 * sin_lut[int((t * 0.09 + self.live_phase) * scale) & 255]
        # Hushed spells calm the oscillators; breezes and flickers wake them up.
        self.liveliness = base_live * (1.0 - 0.48 * self.calm) + abs(self.breeze) * 0.22
        energy = self.liveliness
        for osc in self.osc:
            osc.step(t, dt, energy)
        return self
