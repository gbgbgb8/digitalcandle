"""Gentle Christmas candle soundscape for the Cosmic Unicorn's onboard speaker.

Uses 4 hardware synth channels (zero-overhead PIO/DMA audio):
  ch 0: soft warm wick / hearth crackle (NOISE)
  ch 1: airy winter breeze, user blow, and snuff puff (NOISE)
  ch 2: delicate winter celesta / snow-chime fundamental (SINE)
  ch 3: soft octave shimmer paired with the chime (TRIANGLE)

Off by default. Press D to toggle sound on/off; use VOL +/- to adjust volume.
"""

import dynamics

try:
    from cosmic import Channel
except ImportError:
    Channel = None

# Warm C-major pentatonic / maj7 winter-night chime notes (Hz).
_CHIMES = (
    523,   # C5
    587,   # D5
    659,   # E5
    784,   # G5
    880,   # A5
    988,   # B5
    1047,  # C6
    1175,  # D6
)


class Soundscape:
    def __init__(self, cu, seed):
        self.cu = cu
        self.rng = dynamics.Rng(seed ^ 0xA0D1050D)
        self.enabled = False
        self.volume = 0.45

        self.ch_crackle = None
        self.ch_wind = None
        self.ch_chime = None
        self.ch_shimmer = None

        self.wind_active = False
        self.next_crackle = 1.2
        self.next_chime = 4.0
        self.pending_note = 0
        self.pending_delay = 0.0
        self.pending_vol = 0.20

        self.prev_lit = True
        self.prev_event = dynamics.EVENT_NONE
        self.prev_melting = False

        if cu is not None and Channel is not None:
            self.ch_crackle = cu.synth_channel(0)
            self.ch_wind = cu.synth_channel(1)
            self.ch_chime = cu.synth_channel(2)
            self.ch_shimmer = cu.synth_channel(3)
            cu.set_volume(self.volume)
            cu.stop_playing()

    def _configure(self):
        if self.ch_crackle is None:
            return
        self.ch_crackle.configure(
            waveforms=Channel.NOISE,
            attack=0.002,
            decay=0.024,
            sustain=0.0,
            release=0.015,
            volume=0.22,
        )
        self.ch_wind.configure(
            waveforms=Channel.NOISE,
            attack=0.28,
            decay=0.35,
            sustain=0.55,
            release=0.65,
            volume=0.18,
        )
        self.ch_chime.configure(
            waveforms=Channel.SINE,
            attack=0.014,
            decay=0.80,
            sustain=0.0,
            release=0.95,
            volume=0.22,
        )
        self.ch_shimmer.configure(
            waveforms=Channel.TRIANGLE,
            attack=0.025,
            decay=0.45,
            sustain=0.0,
            release=0.65,
            volume=0.08,
        )

    def set_enabled(self, on):
        on = bool(on)
        if on == self.enabled:
            return
        self.enabled = on
        if self.cu is None or self.ch_crackle is None:
            return
        if on:
            self._configure()
            self.cu.set_volume(self.volume)
            self.cu.play_synth()
            self.wind_active = False
            self.next_crackle = self.rng.uniform(0.6, 1.8)
            self.next_chime = self.rng.uniform(3.5, 7.0)
            # Soft welcoming chime so you hear sound is active.
            self._play_chime(784, 0.22)
        else:
            self.ch_crackle.trigger_release()
            self.ch_wind.trigger_release()
            self.ch_chime.trigger_release()
            self.ch_shimmer.trigger_release()
            self.wind_active = False
            self.pending_note = 0
            self.cu.stop_playing()

    def toggle(self):
        self.set_enabled(not self.enabled)
        return self.enabled

    def adjust_volume(self, delta):
        v = self.volume + delta
        if v < 0.0:
            v = 0.0
        elif v > 1.0:
            v = 1.0
        self.volume = v
        if self.cu is not None:
            self.cu.set_volume(v)
        return v

    def _play_crackle(self, freq, decay, vol):
        ch = self.ch_crackle
        if ch is None:
            return
        ch.frequency(int(freq))
        ch.decay_duration(decay)
        ch.volume(vol)
        ch.trigger_attack()

    def _play_chime(self, freq, vol=0.20):
        ch = self.ch_chime
        sh = self.ch_shimmer
        if ch is None:
            return
        ch.frequency(int(freq))
        ch.volume(vol)
        ch.trigger_attack()
        if sh is not None:
            sh.frequency(int(freq * 2))
            sh.volume(vol * 0.34)
            sh.trigger_attack()

    def _queue_note(self, freq, delay, vol=0.18):
        self.pending_note = int(freq)
        self.pending_delay = delay
        self.pending_vol = vol

    def step(self, state, dt=dynamics.DT, is_xmas=True, melting=False):
        lit = state.lit
        ev = state.event_kind

        if not self.enabled or self.ch_crackle is None:
            self.prev_lit = lit
            self.prev_event = ev
            self.prev_melting = melting
            return

        # Delayed second note for gentle 2-note chimes.
        if self.pending_note > 0:
            self.pending_delay -= dt
            if self.pending_delay <= 0.0:
                self._play_chime(self.pending_note, self.pending_vol)
                self.pending_note = 0

        # 1. Snuff out & relight transitions.
        if self.prev_lit and not lit:
            # Soft breathy puff when snuffed out.
            self._play_crackle(340, 0.14, 0.30)
            if is_xmas:
                self._play_chime(659, 0.16)
                self._queue_note(523, 0.24, 0.14)
        elif not self.prev_lit and lit:
            # Cozy match-strike / wick catch on relight.
            self._play_crackle(920, 0.10, 0.34)
            if is_xmas:
                self._play_chime(523, 0.18)
                self._queue_note(784, 0.22, 0.20)

        # 2. Character event accents.
        if ev != self.prev_event and lit:
            if ev == dynamics.EVENT_FLICKER:
                self._play_crackle(self.rng.uniform(240.0, 440.0), 0.028, 0.26)
                self.next_crackle = self.rng.uniform(0.14, 0.32)
            elif ev == dynamics.EVENT_SURGE:
                self._play_crackle(210, 0.036, 0.20)
                if is_xmas:
                    self._play_chime(880, 0.18)
                    self._queue_note(1047, 0.26, 0.15)

        # 3. Snowdrift phase cues (melt begins / fresh snowfall resumes).
        if is_xmas and lit and melting != self.prev_melting:
            if melting:
                # Warm gentle descending crystalline pair.
                self._play_chime(988, 0.17)
                self._queue_note(784, 0.28, 0.15)
            else:
                # Soft rising snowfall sparkle.
                self._play_chime(659, 0.16)
                self._queue_note(1047, 0.28, 0.16)

        # 4. Occasional cozy wick / hearth crackle while lit.
        if lit:
            self.next_crackle -= dt
            if self.next_crackle <= 0.0:
                if ev == dynamics.EVENT_FLICKER:
                    freq = self.rng.uniform(220.0, 460.0)
                    dec = self.rng.uniform(0.016, 0.034)
                    vol = self.rng.uniform(0.16, 0.26)
                    self.next_crackle = self.rng.uniform(0.16, 0.45)
                else:
                    freq = self.rng.uniform(170.0, 360.0)
                    dec = self.rng.uniform(0.014, 0.032)
                    vol = self.rng.uniform(0.10, 0.20)
                    self.next_crackle = self.rng.uniform(1.0, 3.6)
                self._play_crackle(freq, dec, vol)

        # 5. Soft airy winter breeze / user blow on channel 1.
        breeze_abs = -state.breeze if state.breeze < 0.0 else state.breeze
        wind_lvl = breeze_abs * 0.65 + state.gust * 0.85
        if wind_lvl > 1.0:
            wind_lvl = 1.0
        if wind_lvl > 0.14:
            self.ch_wind.frequency(int(150 + wind_lvl * 340))
            self.ch_wind.volume(0.05 + wind_lvl * 0.28)
            if not self.wind_active:
                self.ch_wind.trigger_attack()
                self.wind_active = True
        elif self.wind_active:
            self.ch_wind.trigger_release()
            self.wind_active = False

        # 6. Sparse peaceful winter-night celesta sparkles (Christmas modes).
        if is_xmas and lit:
            self.next_chime -= dt
            if self.next_chime <= 0.0:
                idx = self.rng.u32() & 7
                self._play_chime(_CHIMES[idx], self.rng.uniform(0.13, 0.21))
                self.next_chime = self.rng.uniform(5.5, 11.5)

        self.prev_lit = lit
        self.prev_event = ev
        self.prev_melting = melting

    def step_santa(self, santa_scene, dt=dynamics.DT, boost=False):
        """Gentle sleigh bells & airy winter flight breeze for Santa views."""
        if not self.enabled or self.ch_crackle is None:
            return

        # Soft airy flight breeze on ch_wind.
        wind_lvl = 0.55 if boost else 0.24
        self.ch_wind.frequency(int(190 + wind_lvl * 280))
        self.ch_wind.volume(0.06 + wind_lvl * 0.22)
        if not self.wind_active:
            self.ch_wind.trigger_attack()
            self.wind_active = True

        # Delicate sleigh-bell jingle on reindeer prancing stride!
        if santa_scene.stride_edge:
            # High crisp bell shake + soft sparkle chime when on screen.
            on_screen = (-118.0 <= santa_scene.x <= 30.0)
            if on_screen:
                self._play_crackle(
                    self.rng.uniform(2200.0, 3400.0),
                    0.024 if boost else 0.032,
                    0.15 if boost else 0.10,
                )
                if (self.rng.u32() & 1) == 0:
                    bell_notes = (1047, 1175, 1319, 1568)
                    self._play_chime(bell_notes[self.rng.u32() & 3], 0.14 if boost else 0.10)
