# AGENTS.md — Flashing & Running `digitalcandle` on a Pimoroni Cosmic Unicorn

This guide is for AI coding agents helping someone install or customize **digitalcandle** on a **Pimoroni Cosmic Unicorn** (32×32 RGB LED matrix with Raspberry Pi Pico W / RP2040).

The user may have little or no embedded/MicroPython experience — handle detection, backups, flashing, and verification automatically, and only pause to ask if a manual hardware action (like holding BOOTSEL) is required.

---

## Quick End-to-End Install Workflow

Follow these steps in order when a user says *"put this on my Cosmic Unicorn"* (or similar):

### 1. Ensure `mpremote` is installed
Check if `mpremote` is available:
```sh
which mpremote || python3 -m mpremote --version
```
If missing, install it:
- macOS (Homebrew): `brew install mpremote` (or `pip3 install --user mpremote`)
- Linux / Windows: `pip install mpremote` (or `python3 -m pip install mpremote`)

### 2. Detect the plugged-in Cosmic Unicorn
List connected MicroPython serial devices:
```sh
mpremote connect list
```
Look for a Raspberry Pi Pico / RP2040 USB serial device (VID:PID `2e8a:0005`, e.g., `/dev/cu.usbmodem*` on macOS, `/dev/ttyACM*` on Linux, or `COM*` on Windows).

**If no MicroPython device is found:**
1. Check if the board is mounted in **UF2 bootloader mode** (`RPI-RP2` drive in `/Volumes/RPI-RP2` on macOS, `/media/*/RPI-RP2` on Linux, or a removable drive on Windows).
   - If `RPI-RP2` is mounted, it needs the **Pimoroni Cosmic Unicorn MicroPython `.uf2`** firmware from https://github.com/pimoroni/pimoroni-pico/releases (look for `pimoroni-picow-*-micropython.uf2` or `cosmic_unicorn-*-micropython.uf2` that includes the `cosmic` and `picographics` modules). Copy the `.uf2` onto `RPI-RP2`; the board will reboot automatically into MicroPython.
2. Otherwise, check that the user is using a **USB data cable** (not a charge-only cable) and that the board is plugged directly into the computer.

### 3. Verify Pimoroni Cosmic Unicorn firmware
Run a quick non-destructive probe on the detected port (`PORT`):
```sh
mpremote connect "$PORT" exec "import cosmic, picographics, machine; print('ok', machine.unique_id().hex())"
```
- If this prints `ok <hex_uid>`, the board has the right Pimoroni firmware and is ready!
- If `ImportError: no module named 'cosmic'` occurs, the board is running plain MicroPython instead of Pimoroni's Cosmic Unicorn MicroPython build. Guide the user to hold **BOOTSEL** while plugging in USB (to mount `RPI-RP2`) and copy the Pimoroni Cosmic Unicorn MicroPython `.uf2` release onto it.

### 4. Back up existing files on the board (safety first!)
Before overwriting `main.py`, check what is currently on the board:
```sh
mpremote connect "$PORT" fs ls
```
If there are user files on the board (other than `digitalcandle`'s own files), offer to back them up to a local folder (e.g., `backup/` outside the git repo, or ask the user) before overwriting `main.py`.

### 5. Flash `digitalcandle` to the board
Run the included flash script from the repository root:
```sh
tools/flash.sh "$PORT"
```
(Or on Windows / if `sh` is unavailable, copy each file with `mpremote connect "$PORT" cp src/procedural/<file> :<file>` for:
`palette.py`, `dynamics.py`, `lighting.py`, `mapping.py`, `flame.py`, `christmas.py`, `santa.py`, `sound.py`, `main.py`, then run `mpremote connect "$PORT" reset`.)

`tools/flash.sh` copies all 9 modules to the root of the Pico's filesystem and resets the board. `main.py` runs automatically on boot.

### 6. Verify it booted cleanly
Wait ~2 seconds after reset, or run a quick import/render sanity check if needed. Tell the user that the candle should now be glowing in **Christmas snowdrift** mode (warm flickering candle with snowfall that piles up and melts back down) and share the button controls below.

---

## Device Controls (Share with the User)

| Button | Action |
| --- | --- |
| **Brightness + / −** | Adjust LED matrix brightness |
| **Volume + / −** | Adjust onboard speaker volume |
| **A** | Candle: tap/hold to blow, hold past ~0.85 s to snuff out (ember + smoke), tap to relight. Santa: hold for turbo flight + extra stardust. |
| **B** | Switch to Classic mode and cycle: smooth 32×32 → 9×16 bilinear smooth → 9×16 blocks |
| **C** | Cycle themes: **Christmas snowdrift** → **Christmas** → **Santa Deluxe** → **Santa Original** → **Classic** |
| **D** | Toggle gentle soundscape (**off by default** on boot; candle crackle/chimes or Santa sleigh bells) |

---

## Architecture Notes for Agents Modifying the Code

All on-device code lives in `src/procedural/`:
- `main.py` — Boot entry point, 200 MHz clock, `PEN_RGB888` framebuffer, button handling, main loop.
- `dynamics.py` — 8-oscillator flame physics + lifelike stochastic character events (flicker sputter, warm wax-pool surge, passing breeze, hushed calm) + blow/snuff/relight state.
- `lighting.py` — `@micropython.viper` 24-bit radiant candlelight halo, twilight gradient, and `LIGHT_MAP` (`bytearray(1024)`) for O(1) scene lighting lookups.
- `flame.py` — Fixed-point `@micropython.viper` 24-bit teardrop flame renderer, translucent blue lower mantle, glowing ember, and curling alpha-blended smoke.
- `christmas.py` — Subsurface-lit red wax candle, cream drips, brass saucer, holly & berries, 2×2 bilinear sub-pixel falling snow, and accumulating/melting candlelit snowdrifts.
- `santa.py` — Zero-RAM RLE-streamed Cosmic Santa views (`santa-classic` original + `santa-deluxe` with `@micropython.viper` twilight sky, Rudolph ruby nose halo, crescent moon, stars, stardust trail, silky snow, and parallax hills).
- `sound.py` — 4-channel Pimoroni hardware synth (`Channel.NOISE`, `SINE`, `TRIANGLE`) for wick crackle, winter breeze/blow, snuff/relight cues, winter celesta chimes, and Santa sleigh bells.
- `mapping.py` — 9×16 CANDLE-1 display mapping (`sample_blocks_rgb`, `paint_blocks_rgb`, `@micropython.viper` `paint_smooth_rgb`).
- `palette.py` — 1900 K blackbody amber LUT helpers.

### Desktop Preview (No Board Needed)
You can visually test rendering changes locally without hardware:
```sh
python3 tools/preview.py --uid e661640843227a32
```
This renders contact sheets to `notes/preview/` (`motion.png`, `modes.png`, `christmas.png`, `christmas-drift.png`) using the exact same Python pixel math.

### Hardware Performance & Memory Guardrails
- **Pixel format**: `PEN_RGB888` on Pimoroni `PicoGraphics` uses **BGRA byte order** (`[B, G, R, 0]` per pixel, 4,096 bytes for 32×32).
- **Viper parity**: Any `@micropython.viper` function (`lighting.py`, `flame.py`, `mapping.py`) must keep a matching Python fallback for desktop preview.
- **RAM**: RP2040 has limited heap (~95–120 KB free after init). Reuse pre-allocated `bytearray` / `array.array` buffers; avoid per-frame allocations inside render loops.
- **Audio**: Sound must stay **off by default** (`cu.stop_playing()`) until the user presses **D**.
