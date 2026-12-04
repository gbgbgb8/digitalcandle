# CANDLE-1 port

Empty until the Digital Candle `firmware/` tree (or a release with the model) is published.

The procedural flame in `src/procedural/` is the stand-in and the runtime shell. When the real model arrives, keep the Cosmic Unicorn loop, the palette, and `mapping.py`. Replace the oscillator stand-in and the geometric flame with the published dynamics and decoder.

Expected seam:

1. `load(path)` reads `models/` (`.tflite`, a C array, or exported weights). Note float32 vs int8.
2. `step(state, dt)` advances the 8-dimensional latent the way the firmware does, including wind, liveliness, and whitening.
3. `decode(latent)` returns 144 intensities, row-major, row 0 at the top, each in `0..1`.
4. `mapping.from_unit` then `mapping.paint_blocks` puts that field on the 32×32 panel.

Do not drop the MIT notice or the Kevin Bates / Digital Candle attribution when the upstream sources are copied in.

Intake checklist: `notes/when-firmware-drops.md`.
