#!/bin/sh
# Copy the procedural candle onto a Cosmic Unicorn running the Pimoroni
# MicroPython firmware. Overwrites main.py on the board.
set -e
cd "$(dirname "$0")/.."

if [ -n "$1" ]; then
  PORT="$1"
else
  PORT=$(mpremote connect list | awk '/2e8a:0005/ { print $1; exit }')
fi

if [ -z "$PORT" ]; then
  echo "no MicroPython board found" >&2
  exit 1
fi

echo "flashing $PORT"
for f in palette.py dynamics.py lighting.py mapping.py flame.py christmas.py santa.py sound.py main.py; do
  mpremote connect "$PORT" cp "src/procedural/$f" ":$f"
done
mpremote connect "$PORT" reset
echo "reset $PORT — the flame starts on boot"
