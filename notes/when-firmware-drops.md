# When Digital Candle firmware drops

Watch https://github.com/bateske/DigitalCandle for a non-empty `firmware/` directory, or for a release that contains the model. Then:

1. Clone or pull and inventory `firmware/`. Copy the model file into `models/`.
2. Record, in this folder:
   - weight dtype (float32 vs int8) and the exact layer list
   - oscillator frequencies, damping, coupling, and the per-frame latent update
   - how the latent is whitened (mean/std, PCA, or something else)
   - wind and liveliness: which state they live in, and how they wander
   - the temperament formula from the chip id
   - intensity-to-LED mapping, including any CIE lightness or gamma
   - how they lock 30 fps
3. Decide the runtime from what they shipped:
   - C++ on the Pico SDK with `pico-tflmicro` if we need the original graph bit-exact
   - MicroPython if the graph is just the published 8→192 dense layer plus three 3×3 convolutions and we can run it at ≥20 fps
4. Implement dynamics first. Dump a few seconds of the 8-vector and check it wanders without blowing up.
5. Hook up the decoder. Save a few 9×16 frames into `notes/` and compare them with the product or the browser demo.
6. Feed those frames through `src/procedural/mapping.py` (centered 2× scale, warm palette). Brightness stays on the Cosmic Unicorn brightness buttons.
7. Seed the resting pose from `machine.unique_id()`, unless their formula is specified tightly enough to port.
8. Keep the procedural renderer available behind button B until the port looks right.

Open questions that the source has to answer: whitening, the temperament formula, perceptual brightness correction, and whether any layer is missing from the public model card.
