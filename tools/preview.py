"""Render the true-color RGB888 procedural candle to PNGs using the same loops as the board.

    python3 tools/preview.py
    python3 tools/preview.py --uid e661640843227a32
"""

import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src", "procedural"))

import christmas  # noqa: E402
import dynamics  # noqa: E402
import flame  # noqa: E402
import palette  # noqa: E402


def write_png(path, width, height, rgb):
    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    raw = bytearray()
    stride = width * 3
    y = 0
    while y < height:
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
        y += 1
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def scale_bgra(bgra, src_w, src_h, factor):
    out_w = src_w * factor
    out_h = src_h * factor
    rgb = bytearray(out_w * out_h * 3)
    y = 0
    while y < out_h:
        sy = y // factor
        x = 0
        while x < out_w:
            sx = x // factor
            so = (sy * src_w + sx) * 4
            do = (y * out_w + x) * 3
            rgb[do] = bgra[so + 2]      # R
            rgb[do + 1] = bgra[so + 1]  # G
            rgb[do + 2] = bgra[so]      # B
            x += 1
        y += 1
    return out_w, out_h, rgb


def sheet(frames, factor, gap):
    fw = 32 * factor
    fh = 32 * factor
    n = len(frames)
    width = n * fw + (n + 1) * gap
    height = fh + 2 * gap
    rgb = bytearray(width * height * 3)
    i = 0
    end = width * height
    while i < end:
        o = i * 3
        rgb[o] = 16
        rgb[o + 1] = 16
        rgb[o + 2] = 20
        i += 1
    for n_i, bgra in enumerate(frames):
        _, _, tile = scale_bgra(bgra, 32, 32, factor)
        ox = gap + n_i * (fw + gap)
        oy = gap
        y = 0
        while y < fh:
            x = 0
            while x < fw:
                s = (y * fw + x) * 3
                d = ((oy + y) * width + (ox + x)) * 3
                rgb[d] = tile[s]
                rgb[d + 1] = tile[s + 1]
                rgb[d + 2] = tile[s + 2]
                x += 1
            y += 1
    return width, height, rgb


def parse_uid(argv):
    seed = 0xC0FFEE
    i = 0
    while i < len(argv):
        if argv[i] == "--uid" and i + 1 < len(argv):
            seed = dynamics.seed_from_bytes(bytes.fromhex(argv[i + 1]))
            i += 2
        elif argv[i] == "--seed" and i + 1 < len(argv):
            seed = int(argv[i + 1], 0)
            i += 2
        else:
            i += 1
    return seed


def main():
    seed = parse_uid(sys.argv[1:])
    state = dynamics.State(seed)
    renderer = flame.Renderer()
    params = flame.Params()
    out_dir = os.path.join(ROOT, "notes", "preview")
    os.makedirs(out_dir, exist_ok=True)
    palette.write_csv(os.path.join(ROOT, "assets", "palette_1900k.csv"))

    # 1. Classic flame motion with smooth ambient aura & blended blue base.
    calm = []
    step_n = 0
    while step_n < 240:
        state.step(False)
        flame.interpret(state, params)
        if step_n % 30 == 0:
            calm.append(bytearray(renderer.render(params, flame.MODE_SMOOTH)))
        step_n += 1

    # 2. Classic 3 modes comparison.
    m0 = bytearray(renderer.render(params, flame.MODE_SMOOTH))
    m1 = bytearray(renderer.render(params, flame.MODE_9X16_SMOOTH))
    m2 = bytearray(renderer.render(params, flame.MODE_9X16_BLOCKS))

    # 3. Christmas candle: lit, gusting, blown out (moonlit + ember + smoke), relighting.
    x_state = dynamics.State(seed)
    x_scene = christmas.Scene(seed)
    xmas_frames = []
    for n in range(120):
        x_state.step(False)
        x_scene.step(x_state)
        if n in (20, 80):
            flame.interpret(x_state, params)
            f = renderer.render(
                params, flame.MODE_SMOOTH,
                base_y=christmas.BASE_Y, h_scale=christmas.H_SCALE, w_scale=christmas.W_SCALE,
                night_sky=True,
            )
            x_scene.draw(f, params, renderer.light_x, renderer.light_y, renderer.light_power)
            xmas_frames.append(bytearray(f))
    # Blow out -> moonlit winter night + warm ember + translucent smoke.
    for _ in range(60):
        x_state.step(True)
        x_scene.step(x_state)
    for _ in range(44):
        x_state.step(False)
        x_scene.step(x_state)
    flame.interpret(x_state, params)
    f = renderer.render(
        params, flame.MODE_SMOOTH,
        base_y=christmas.BASE_Y, h_scale=christmas.H_SCALE, w_scale=christmas.W_SCALE,
        night_sky=True,
    )
    x_scene.draw(f, params, renderer.light_x, renderer.light_y, renderer.light_power)
    xmas_frames.append(bytearray(f))
    # Relight flare!
    x_state.step(True)
    for _ in range(16):
        x_state.step(False)
        x_scene.step(x_state)
    flame.interpret(x_state, params)
    f = renderer.render(
        params, flame.MODE_SMOOTH,
        base_y=christmas.BASE_Y, h_scale=christmas.H_SCALE, w_scale=christmas.W_SCALE,
        night_sky=True,
    )
    x_scene.draw(f, params, renderer.light_x, renderer.light_y, renderer.light_power)
    xmas_frames.append(bytearray(f))

    # 4. Christmas snowdrift cycle: build -> candlelit drifts -> melt -> bare.
    d_state = dynamics.State(seed)
    d_scene = christmas.Scene(seed)
    drift_frames = []
    capture_steps = (180, 650, 1200, 1650, 2100, 2550)
    for step_i in range(2600):
        d_state.step(False)
        d_scene.step(d_state, accumulate=True)
        if step_i in capture_steps:
            flame.interpret(d_state, params)
            f = renderer.render(
                params, flame.MODE_SMOOTH,
                base_y=christmas.BASE_Y, h_scale=christmas.H_SCALE, w_scale=christmas.W_SCALE,
                night_sky=True,
            )
            d_scene.draw(
                f, params, renderer.light_x, renderer.light_y, renderer.light_power,
                accumulate=True,
            )
            drift_frames.append(bytearray(f))

    w, h, rgb = sheet(calm, 12, 8)
    write_png(os.path.join(out_dir, "motion.png"), w, h, rgb)
    w, h, rgb = sheet([m0, m1, m2], 14, 10)
    write_png(os.path.join(out_dir, "modes.png"), w, h, rgb)
    w, h, rgb = sheet(xmas_frames, 14, 10)
    write_png(os.path.join(out_dir, "christmas.png"), w, h, rgb)
    w, h, rgb = sheet(drift_frames, 12, 8)
    write_png(os.path.join(out_dir, "christmas-drift.png"), w, h, rgb)
    print("wrote RGB888 previews to", out_dir)


if __name__ == "__main__":
    main()
