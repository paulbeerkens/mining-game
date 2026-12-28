#!/usr/bin/env bash
set -euo pipefail

mode=${1:-run}
if (( $# > 1 )) || [[ $mode != run && $mode != install ]]; then
    echo 'Usage: ./run.sh [install]' >&2
    exit 2
fi

cd -- "$(dirname -- "$0")"
PORT="${PORT:-/dev/ttyACM0}"
if [[ ! -f settings.py ]]; then
    echo 'Copy settings.example.py to settings.py and set your Wi-Fi credentials first.' >&2
    exit 1
fi

mpremote="${MPREMOTE:-$HOME/.venvs/xiao-c5/bin/mpremote}"
if [[ ! -x $mpremote ]]; then
    mpremote=$(command -v mpremote) || { echo 'Install mpremote first.' >&2; exit 1; }
fi
board=("$mpremote" connect "$PORT")

echo "Removing obsolete save slots on the board..."
"${board[@]}" run cleanup_saves.py

echo "Checking MicroPython and Bluetooth support on $PORT..."
status=$("${board[@]}" exec '
try:
    import aioble
except ImportError:
    print("missing")
')
if [[ $status == *missing* ]]; then
    "${board[@]}" mip install aioble
fi

echo 'Uploading settings and game files...'
"${board[@]}" fs cp cleanup_saves.py settings.py economy.py power.py factory.py inputs.py pad_control.py index.html style.css game.js :/

if [[ $mode == install ]]; then
    echo 'Installing main.py for automatic startup...'
    "${board[@]}" fs cp main.py :main.py
    "${board[@]}" exec 'import settings; print("Local URL: http://%s.local/" % getattr(settings, "HOSTNAME", "mining-game"))'
    if [[ -f .reset-saves.pending ]]; then
        echo "Clearing both board save slots for this install only..."
        result=$("${board[@]}" exec '
import os
for slot in ("/factory.save5-0", "/factory.save5-1"):
    try:
        os.remove(slot)
    except OSError as err:
        if err.args[0] != 2:
            raise
if hasattr(os, "sync"):
    os.sync()
print("Board saves cleared")
')
        echo "$result"
        [[ $result == *"Board saves cleared"* ]] || exit 1
        mv .reset-saves.pending .reset-saves.done
    fi
    if [[ -f .resize-chests.pending ]]; then
        echo "Applying one-time chest resize to the current board save..."
        result=$("${board[@]}" run resize_chests.py)
        echo "$result"
        [[ $result == *"Resized 100-slot chests:"* ]] || exit 1
        mv .resize-chests.pending .resize-chests.done
    fi
    "${board[@]}" reset
    echo 'Installed. The board will start Walking Factory whenever it powers on.'
else
    echo 'Open the printed Wi-Fi address using http:// in your browser. Press Ctrl+C to stop.'
    exec "${board[@]}" run main.py
fi
