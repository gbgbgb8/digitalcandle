# Cosmic Unicorn Digital Candle Port — Plan

**Status:** Waiting on upstream flame firmware + model release  
**Last updated:** 2026-12-02  
**Target hardware:** Pimoroni Cosmic Unicorn (32×32 RGB LED matrix, Pico W / Pico 2 W)  
**Source project:** https://github.com/bateske/DigitalCandle (Kevin Bates / Arduboy)

## 1. Goal

Port the Digital Candle’s generative flame (CANDLE-1) so it runs as a native, non-repeating candle simulation on a Cosmic Unicorn. Prefer the real trained model and dynamics once published. Keep a high-quality procedural stand-in in the meantime.

The original is a 9×16 amber intensity matrix driven by a tiny convolutional decoder. The Cosmic Unicorn is a 32×32 full-RGB panel. We will map the intensity field into a warm flame palette and scale/center it appropriately.

## 2. Current Upstream State (as of Dec 2026)

Repository: https://github.com/bateske/DigitalCandle

**Published today:**
- ESP-IDF SDK component (`components/candle/`) — drawing, text, display, button helpers
- Example apps
- Full docs (getting-started, API, hardware, schematic, backup/restore)
- MIT license on software; CC BY-SA 4.0 on schematic docs

**Explicitly not published yet:**
- Stock flame firmware source
- Neural network model (weights + architecture details beyond the public model card)
- Training tools
- The `firmware/` directory is reserved for these and is currently empty

**Public model card (digitalcandle.ai):**
- **Name:** CANDLE-1
- **Task:** Endless non-repeating candle flame on 9×16 amber LEDs
- **Architecture:** Convolutional decoder  
  Fully connected 8 → 192 → two nearest-neighbour upsamples → three 3×3 convolutions → sigmoid  
  **3,545 parameters**, float32
- **Dynamics:** Eight damped oscillators in a whitened latent space, fitted to real flame footage. Wind and liveliness wander independently.
- **Training data:** Phone recordings of one real candle (including slow-motion), cropped and reduced to 144 pixels
- **Runtime:** ESP32-S3 + TensorFlow Lite Micro, 30 fps, radios off
- **Temperament:** Resting pose seeded from the chip’s hardware address so every unit is unique
- Color temperature ~1900 K

## 3. Target Hardware — Cosmic Unicorn

- 32×32 RGB LEDs (1024 pixels)
- Raspberry Pi Pico W or Pico 2 W soldered on board
- PIO-driven display update (~300 fps hardware refresh, 14-bit precision, gamma-corrected)
- MicroPython firmware from Pimoroni (official Unicorn UF2) + PicoGraphics library
- Buttons, light sensor, speaker, Qw/ST connectors, Wi-Fi available
- MicroPython heap is limited (~192 KB usable). 32×32 in RGB332 or P8 is comfortable; RGB565 is heavier but still feasible.

**Relevant repos:**
- Firmware/examples: https://github.com/pimoroni/unicorn
- Pico libraries (C++ and MicroPython): https://github.com/pimoroni/pimoroni-pico
- TFLite Micro for Pico: https://github.com/raspberrypi/pico-tflmicro (dual-core optimized)

## 4. What to Extract When Firmware Drops

Once the `firmware/` directory (or a release) appears, grab:

1. **Model artifact**  
   `.tflite` file, C array, or equivalent. Note quantization (float32 vs int8).

2. **Dynamics / latent generator**  
   - Oscillator parameters (frequencies, damping, coupling if any)  
   - How the 8-dimensional latent vector is updated each frame  
   - Whitening / scaling of the latent space  
   - “Wind” and “liveliness” random walks or additional noise sources

3. **Temperament seeding**  
   Exact formula that derives the resting pose / initial state from the chip ID (or equivalent unique ID).

4. **Post-processing**  
   - Intensity → LED brightness mapping  
   - Any CIE lightness correction or gamma  
   - Color temperature / palette used on the amber LEDs

5. **Frame timing & control loop**  
   How they hit a stable 30 fps, button handling, brightness control, etc.

6. **Any helper code** that is not already in the public SDK.

## 5. Porting Strategy

### 5.1 Preferred Path — C++ + pico-tflmicro (highest fidelity)

- Use the Pico SDK + Pimoroni C++ Cosmic Unicorn driver.
- Integrate the existing `pico-tflmicro` port (already dual-core optimized).
- Run the exact CANDLE-1 model + oscillator dynamics.
- Map the resulting 9×16 intensity field to 32×32 RGB (scale, center, colorize).
- This is the cleanest way to keep the original trained behavior.

### 5.2 MicroPython Path (simpler deployment, possible for this tiny model)

- Because the model is only ~3.5 k parameters, a pure-Python or ulab implementation of the decoder is realistic once the weights are known.
- Oscillator dynamics are trivial in Python.
- Stay inside the official Pimoroni MicroPython UF2 + PicoGraphics.
- Trade-off: slower than C++, but still likely fine at 15–30 fps for this size.
- If performance is marginal, fall back to a custom UF2 that exposes a thin TFLM binding, or just ship the C++ version.

### 5.3 Display Mapping

Original output is a 9×16 monochrome intensity map. On Cosmic Unicorn:

- Center a scaled version (roughly 2× in each dimension or a taller aspect) so the flame sits naturally on the 32×32 square.
- Colorize intensity → warm flame palette (deep red/orange base → bright yellow/white tip). Use a small lookup table or simple interpolation.
- Optionally add a subtle outer glow or secondary layer for volume.
- Preserve the original “never repeats / unique temperament” behavior.

### 5.4 Performance Budget

- Target ≥ 20 fps, ideally 30 fps.
- 3545 float32 params + a few dozen oscillator updates is trivial for an RP2040/RP2350.
- The bottleneck will be pixel drawing, not inference. PicoGraphics + careful pen use should be fine.
- Profile early once the model is in hand.

## 6. Concrete Steps Once Source Is Published

1. **Watch / clone** the DigitalCandle repo and pull the new `firmware/` contents.
2. **Inventory** the model file, dynamics code, and any config (temperament, color correction).
3. **Decide runtime** (C++ TFLM vs MicroPython reimplementation) based on how the model is delivered and measured performance.
4. **Implement dynamics** first (oscillators + latent update) and verify the latent trajectory looks reasonable.
5. **Hook the decoder** and dump a few frames of the 9×16 intensity map for visual comparison against the original product / browser demo.
6. **Build the Cosmic Unicorn renderer**:
   - Intensity → RGB palette
   - Scaling / placement
   - Brightness control (use the hardware buttons)
7. **Add temperament seeding** from a unique ID (Pico UID or a random seed stored in flash).
8. **Polish**: frame-rate lock, power/brightness curves, optional “blow” or wind button, status LED if desired.
9. **Document** the exact mapping and any deviations from the original model.

## 7. Interim / Fallback — Procedural Flame

Until the real model lands, keep a high-quality procedural candle on the Cosmic Unicorn:

- Multiple independent damped oscillators + continuous noise for height, width, lean, and brightness.
- Non-repeating (time-based + slow random walks).
- Warm RGB palette.
- Runs entirely in MicroPython + PicoGraphics.
- This also serves as a visual reference and a performance baseline.

## 8. Suggested Project Layout

```
cosmic-candle/
├── plan.md                  # this file
├── README.md
├── src/
│   ├── procedural/          # interim MicroPython flame
│   └── port/                # future C++ or MicroPython port of CANDLE-1
├── models/                  # place extracted .tflite / weights here when available
├── notes/                   # screenshots, latent dumps, comparison frames
└── assets/                  # palette definitions, reference images
```

## 9. Licensing & Attribution

- DigitalCandle software (SDK + eventual firmware) is MIT.
- Keep the MIT license notice and attribute Kevin Bates / Arduboy / Digital Candle.
- Schematic docs are CC BY-SA 4.0; we do not need the board layout for this port.
- Our own Cosmic Unicorn code can be MIT or whatever we prefer; just don’t strip upstream notices.

## 10. Open Questions / Watch Items

- Exact weight format and quantization when released.
- Whether the public model card’s architecture description is complete or if there are extra layers/normalizations.
- How “whitened latent space” is implemented (mean/std, PCA, etc.).
- Precise temperament formula.
- Any CIE or perceptual brightness correction we should replicate.
- Whether Bates later releases a higher-resolution or RGB variant (unlikely, but worth noting).

## 11. References

- Digital Candle repo: https://github.com/bateske/DigitalCandle
- Product site + model card: https://digitalcandle.ai
- Cosmic Unicorn firmware: https://github.com/pimoroni/unicorn
- Pico libraries: https://github.com/pimoroni/pimoroni-pico
- TFLite Micro for Pico: https://github.com/raspberrypi/pico-tflmicro

---

**Next action:** Monitor the DigitalCandle `firmware/` directory (or GitHub releases / commits). When it appears, start at section 6. Until then the procedural version is the usable artifact.
