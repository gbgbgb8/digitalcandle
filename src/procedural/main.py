"""Cosmic Unicorn entry point (true-color RGB888 lighting edition).

Copy the modules in this directory to the board root (see tools/flash.sh).
On boot the board runs this file.

Buttons
    Brightness +/-   panel brightness
    Volume +/-       speaker volume
    A                candle: tap/hold to blow, hold >0.85 s to snuff, tap to relight.
                     santa: hold for turbo flight + extra stardust.
    B                cycle classic flame modes: smooth -> 9x16 smooth -> 9x16 blocks.
    C                cycle themes: Christmas snowdrift -> Christmas -> Santa Deluxe ->
                     Santa Original -> Classic.
    D                toggle gentle soundscape (off by default).
"""

import gc
import machine
import os
import time

from cosmic import CosmicUnicorn
from picographics import PicoGraphics, DISPLAY_COSMIC_UNICORN, PEN_RGB888

import christmas
import dynamics
import flame
import santa
import sound

# 200 MHz matches the Pimoroni examples. Set it before the display PIO starts
# so the bitstream timing is computed at the clock we actually run.
machine.freq(200_000_000)

TARGET_MS = 16
BRIGHTNESS = 0.45
MODE_NAMES = ("smooth", "9x16-smooth", "9x16-blocks")

THEME_CLASSIC = 0
THEME_XMAS = 1
THEME_XMAS_DRIFT = 2
THEME_SANTA_DELUXE = 3
THEME_SANTA_CLASSIC = 4
THEME_NAMES = ("classic", "christmas", "christmas-drift", "santa-deluxe", "santa-classic")


def run():
    cu = CosmicUnicorn()
    graphics = PicoGraphics(DISPLAY_COSMIC_UNICORN, pen_type=PEN_RGB888)
    cu.set_brightness(BRIGHTNESS)

    seed = dynamics.seed_from_bytes(machine.unique_id())
    event_seed = dynamics.seed_from_bytes(os.urandom(4)) ^ seed
    state = dynamics.State(seed, event_seed=event_seed)
    renderer = flame.Renderer()
    params = flame.Params()
    xmas_scene = christmas.Scene(seed)
    santa_scene = santa.Scene(seed)
    audio = sound.Soundscape(cu, event_seed)
    fb = memoryview(graphics)

    print("digitalcandle temperament", "%08x" % seed)
    gc.collect()
    print("free", gc.mem_free())

    mode = flame.MODE_SMOOTH
    theme = THEME_XMAS_DRIFT
    b_was = False
    c_was = False
    d_was = False
    last_b = time.ticks_ms()
    last_c = last_b
    last_d = last_b
    frames = 0
    window_ms = 0
    t_prev = time.ticks_ms()

    while True:
        now = time.ticks_ms()
        btn_a = cu.is_pressed(CosmicUnicorn.SWITCH_A)

        if theme == THEME_SANTA_DELUXE or theme == THEME_SANTA_CLASSIC:
            deluxe = (theme == THEME_SANTA_DELUXE)
            santa_scene.step(boost=btn_a, deluxe=deluxe)
            frame = renderer.rgb
            santa_scene.draw(frame, deluxe=deluxe)
            fb[:] = frame
            cu.update(graphics)
            audio.step_santa(santa_scene, boost=btn_a)
        else:
            state.step(btn_a)
            flame.interpret(state, params)

            if theme != THEME_CLASSIC:
                accum = (theme == THEME_XMAS_DRIFT)
                xmas_scene.step(state, accumulate=accum)
                frame = renderer.render(
                    params,
                    flame.MODE_SMOOTH,
                    base_y=christmas.BASE_Y,
                    h_scale=christmas.H_SCALE,
                    w_scale=christmas.W_SCALE,
                    night_sky=True,
                )
                xmas_scene.draw(
                    frame, params,
                    renderer.light_x, renderer.light_y, renderer.light_power,
                    accumulate=accum,
                )
            else:
                frame = renderer.render(params, mode, night_sky=False)

            fb[:] = frame
            cu.update(graphics)

            audio.step(
                state,
                is_xmas=(theme != THEME_CLASSIC),
                melting=(theme == THEME_XMAS_DRIFT and xmas_scene.melting),
            )

        if cu.is_pressed(CosmicUnicorn.SWITCH_BRIGHTNESS_UP):
            cu.adjust_brightness(0.01)
        if cu.is_pressed(CosmicUnicorn.SWITCH_BRIGHTNESS_DOWN):
            cu.adjust_brightness(-0.01)
        if cu.is_pressed(CosmicUnicorn.SWITCH_VOLUME_UP):
            audio.adjust_volume(0.02)
        if cu.is_pressed(CosmicUnicorn.SWITCH_VOLUME_DOWN):
            audio.adjust_volume(-0.02)

        b_now = cu.is_pressed(CosmicUnicorn.SWITCH_B)
        if b_now and not b_was and time.ticks_diff(now, last_b) > 220:
            theme = THEME_CLASSIC
            mode = (mode + 1) % 3
            last_b = now
            print("mode", MODE_NAMES[mode])
        b_was = b_now

        c_now = cu.is_pressed(CosmicUnicorn.SWITCH_C)
        if c_now and not c_was and time.ticks_diff(now, last_c) > 220:
            if theme == THEME_XMAS_DRIFT:
                theme = THEME_XMAS
            elif theme == THEME_XMAS:
                theme = THEME_SANTA_DELUXE
                santa_scene.reset()
            elif theme == THEME_SANTA_DELUXE:
                theme = THEME_SANTA_CLASSIC
                santa_scene.reset()
            elif theme == THEME_SANTA_CLASSIC:
                theme = THEME_CLASSIC
            else:
                theme = THEME_XMAS_DRIFT
                xmas_scene.reset_snow()
            last_c = now
            print("theme", THEME_NAMES[theme])
        c_was = c_now

        d_now = cu.is_pressed(CosmicUnicorn.SWITCH_D)
        if d_now and not d_was and time.ticks_diff(now, last_d) > 220:
            on = audio.toggle()
            last_d = now
            print("sound", "on" if on else "off", "vol %.2f" % audio.volume)
        d_was = d_now

        elapsed = time.ticks_diff(time.ticks_ms(), now)
        remain = TARGET_MS - elapsed
        if remain > 1:
            time.sleep_ms(remain)
        else:
            time.sleep_ms(1)

        frames += 1
        window_ms += time.ticks_diff(time.ticks_ms(), t_prev)
        t_prev = time.ticks_ms()
        if frames == 120:
            gc.collect()
            avg = window_ms / 120.0
            if avg < 1:
                avg = 1
            print("fps %.1f  free %d" % (1000.0 / avg, gc.mem_free()))
            frames = 0
            window_ms = 0


if __name__ == "__main__":
    run()
