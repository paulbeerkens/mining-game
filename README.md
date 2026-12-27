# Walking Factory

From this directory, on Linux with Python 3.11 or later, run

```sh
python3 main.py
```

Open **http://127.0.0.1:8000/**. No packages or build step are required.
Set the speed slider to 1 mph and incline to 0%. Choose **Prices** beside
the balance to compare full shop prices and chest overflow payments.

### Build your first sales route

1. The coal mine at B5 feeds the chest at C5 directly. After five coal,
   overflow earns $0.0001 per item. At 1,550 m (about 58 minutes) spend
   $0.015 on an eastbound wooden belt at D5.
2. Leave the belt in place while the chest keeps selling overflow. One
   item waits on the belt. At 5,060 m total (about 3 hours 9 minutes),
   place a $0.035 shop at E5. The waiting coal sells immediately for $0.001.
3. Select **Inspect** and tap a building to see its progress, sales,
   upgrade cost or throughput. A second chest costs $0.005. Unlocking
   iron costs $0.327. With this route and no other spending, you can unlock
   it at 8,275 m total (about two hours after the coal shop).
4. After unlocking iron, build a chest at J3 at 8,325 m, a southbound
   wooden belt at J4 at 8,465 m and a shop at J5 at 8,755 m.

For a quick test, use **Debug funds** and **+32.8 ft**.

Select a chest and choose **Empty chest** to sell its contents in one
transaction at the displayed overflow value. Each chest remembers its
first item type, even when drained by a belt. Other materials wait.
**Empty chest** or **Clear item type** releases the lock. A waiting item
can enter immediately and set the new type. Older mixed inventories can
still be emptied at their respective overflow prices.

Use **R** or **Rotate** to turn a belt. An outward belt draws from the
chest immediately behind it. Each belt holds one item, shown in five positions at 20% intervals.
It stops at the end if the next tile cannot accept that item. Placing a receiver immediately transfers blocked cargo, even while stationary. Belts can
turn, feed another chest or deliver to a shop. Mines prefer an adjacent
chest, then an outward belt. Ties resolve east, south, west, north.

Choose **Move** or press **M**, select a belt, chest, forge or shop, then select
an empty square. Moving is free and preserves chest contents, upgrades,
belt direction and sales history. Moving a belt discards its cargo without
payment and resets its progress. Select the source again or
press **Esc** to cancel. Mines stay fixed.

**Dismantle** immediately removes the selected building unless it is a mine. It refunds 90% of the base and upgrade costs
and discards any inventory on that square. Rotating an
existing belt preserves its tier and cargo. Use **Debug funds** on the board or in the simulator to add $0.001, $0.01, $1 or $10.
**Reset inventory** permanently removes both save slots for the active
factory and starts a new walk with zero funds, the coal mine, a single
empty chest beside it and the locked iron mine. All upgrades, items and
sales history are lost. The simulator returns to zero speed and incline.
A physical pad stays connected and keeps running. Version 4 starts with new factory.save4-0 and factory.save4-1
files. The old default saves are untouched.

### Forge iron bars

With both starting shops running at 1 mph and 0% incline, the $1.455
forge becomes affordable at 13,570 m, about three hours after the iron
shop. Save another $0.090 for six wooden belts before rerouting both lines.

1. Place the forge at G5. Move the E5 shop to G7 and the J5 shop to a spare square.
2. Point belts at E5 and F5 east toward G5. Point belts at J5, I5 and H5 west.
   Keep the existing D5 and J4 belts. Both lines now feed the forge.
3. Point a belt at G6 south to sell bars at G7 for $0.005 each.
   For storage instead, place a chest at G6 in place of the belt.

The forge starts with space for 100 iron ore (Fe) and 100 coal (C).
Inspect the forge to expand both limits together to 250, 500, 1,000,
2,500, 5,000 and 10,000 each. Upgrades cost the same as the corresponding
chest expansions. The tile shortens
large counts (1.2k Fe for 1,200 ore). Inspect it for exact quantities.
Each bar takes one of each ingredient and 10 production metres.
A finished bar goes to an adjacent compatible chest first, then an outward
belt. A full bar chest sells overflow for $0.0005 per bar. With no available
output, the forge holds one finished bar and pauses production. Incoming
ore and coal keep accumulating up to their separate limits. Surplus sells
for 10% of the raw shop price, even while production is blocked.

### Production and prices

Each mine starts at one item per 10 production metres. Depth increases by
one metre per extracted item. A wooden belt moves one item per 5 production
metres. Iron, steel and advanced steel belts run at 3×, 8× and 24×
the wooden rate. Mine levels start at 1×, 1.5× and 2× and reach 24×
at level 10. The browser shows potential throughput at
the current pace. Blocked belts still show this capacity. Actual deliveries depend on supply and downstream space.

Multiply walking speed in metres per minute by (1 + incline × 0.1) and
the level multiplier, then divide by the base distance per item. At
3.6 km/h and 1% incline a wooden belt can move 13.2 items per minute.
Only new distance advances production. Incline is capped at 9%.

Full chests automatically sell surplus for 10% of the shop price.
Coal sells for $0.001 at a shop and iron ore for $0.002. The first
chest expansion costs $0.025 for 10 slots. Later levels reach 10,000 slots.

The dashboard shows mph and feet, switching distances above 100 ft to
miles with three decimal places. The simulator button adds 10 metres
(about 32.8 ft). The game and API still use metric units internally.
**This walk** and **Steps** show session counters. Each **Lifetime**
value is the pad's reported total and can reset with the pad.
The step reading is an unverified interpretation of
the final three little-endian bytes on URTM024 packets with flag 0x2000.
The simulator assumes two steps per metre. Steps do not affect production.

Stop holds the pad stationary. Disconnect simulates lost data while the
virtual machine keeps moving. Reconnect skips movement missed during the gap.
New walk resets the session distance and keeps your factory and partial coal.

The server owns one factory shared by all tabs. Closing a tab doesn't stop
the simulator. Use Ctrl+C to stop the server. Use a different save prefix
for independent playthroughs, for example `python3 main.py --save /tmp/game2`.
Progress alternates between two numbered save files every 60 seconds when
dirty and immediately on purchase. Unexpected power loss can cost the latest
unsaved production. A restart starts a fresh walk.

## Replay and tests

```sh
python3 -m unittest -v
python3 main.py --replay ../esp32-basic/walk.jsonl --rate 10 --save /tmp/replay
```

Replay starts at server launch. Open or refresh the page promptly. Omit
`--rate 10` for real time. Each JSONL row contains elapsed milliseconds
`t_ms` and a hex string `hex` for one FTMS Treadmill Data notification.
The neighboring walk-sample.jsonl is stationary. The longer walk.jsonl
credits 81 m from a 353 m baseline and earns $0.0003 on a fresh save.
Replay ends after the last row. Restarting replays the walk again.

## XIAO ESP32-C5

Target is MicroPython 1.29 with aioble. The board joins your Wi-Fi as a
station and hosts HTTP on port 80. Use a trusted LAN. Anyone able to reach
the device can view stats, reset walk distance and spend game coins.
Debug funds and inventory reset are enabled by default for anyone with
dashboard access. Set `DEBUG_TOOLS = False` in settings.py and restart
to disable both the buttons and the debug endpoints on the board.
The treadmill panel is independent of game debug tools. By default anyone with dashboard
access can enable physical treadmill controls without a PIN. HTTP is unencrypted, so keep this on a trusted
local network and never expose the board to the internet.

### Configure Wi-Fi once

Edit `SSID` and `PASSWORD` in `settings.py`. Keep `PAD_NAME = 'URTM024'`
unless your pad advertises another name. If `settings.py` is missing,
run `cp settings.example.py settings.py` before editing it.
The file is ignored by Git. Both modes copy it to the board in plain text.

Connect the board by USB. The script looks for mpremote in
`~/.venvs/xiao-c5/bin` and then on PATH. Both modes check for aioble,
install it if missing, and replace the board's settings, game modules
and web assets. Back up same-named files first. Game saves are left
alone. Use `PORT=/dev/ttyACM1 ./run.sh install` for a different port.

### Develop over USB

Run `./run.sh` and open `http://mining-game.local/` on the same network.
To rename the board, set `HOSTNAME = 'mining-game'` in settings.py to
another unique name without the .local suffix. The board supplies the
name to DHCP and uses mDNS when supported. If the name does not resolve,
use the printed Wi-Fi IP address. Press Ctrl+C to stop. This runs the local main.py
without replacing any previously installed startup script.

### Install for standalone operation

Run `./run.sh install`. This also writes main.py to the board and resets it.
Once the command finishes, you can disconnect USB from Linux and use a
power supply. The factory starts automatically on each boot. Visit
`http://mining-game.local/` from the same network. For the current IP, check
your router's connected devices. A DHCP reservation can keep it stable.
Run the install command again to deploy updates to the startup script.

The board scans, connects, checks service 1826 and characteristic 2ACD,
subscribes and rescans after a disconnect. Close competing pad apps.
BLE signal is the most recent matching advertisement in dBm with sample age.
It stays visible through connection loss. There is no reading before the
first sighting, and no continuous link RSSI while the pad stops advertising.
While connected, the board attempts a two-second passive scan every
15 seconds for that exact device. Wi-Fi RSSI is sampled every five seconds.
Both readings show the age of the last successful sample. The existing USB diagnostic remains
available in ../esp32-basic/walkpad_test.py.

### Manual treadmill controls

To require a PIN, set `PAD_REQUIRE_PIN = True` and set `PAD_CONTROL_PIN` to a quoted string of 4–12 digits in your local
`settings.py` before standalone installation. A missing or blank PIN generates a
temporary code printed to USB on each boot. An invalid nonempty setting
disables manual controls and displays a configuration error.

1. On the ESP32 dashboard, wait for live pad data. Enter the PIN if prompted
   and press **Enable controls**. This requests control
   without starting the belt. Simulator and replay cannot send commands.
2. Start walking using the physical console. The speed and grade buttons
   show target values. For the URTM024 range below, the + and − buttons move
   to the next 0.2 mph setting. For a larger change, choose **Target mph**
   and press **Set** to send one absolute speed command. Selecting a value
   alone does nothing. Check the live measurements
   and console. **Pause** and **Stop** are normal operating controls.
   Keep the physical stop within reach. Never depend on Bluetooth for an
   emergency stop.
3. After **Pause** is acknowledged and the moving belt reaches zero,
   **Resume** sends FTMS Start or Resume (`07`). The pad determines the
   restart speed. A fresh positive speed confirms motion. After **Stop**,
   a lost session or a disconnect, use the physical console to start.
4. **Lock** revokes browser access without changing the belt. The session
   expires after two minutes without a command. If a command fails, check
   the console before enabling again. Commands are never retried automatically.

Enabling controls requires a successful FTMS 2AD9 Request Control reply.
If a motion command times out, the board stops issuing commands and
checks for a fresh matching speed or grade for up to ten seconds.
For pause and stop, it looks for a new zero-speed sample. A matching
reading shows what the pad did and lets you press **Re-enable** to
request control again in the same session. This does not resend
the motion command. A rejection, missing measurement, lost connection
or stale readings require enabling controls again. A pad without control support still supplies walking data.
The recorded URTM024 ranges are 0.96–6.43 km/h in 0.16 km/h increments
(last aligned target 6.40) and 0–9% in 1% increments. These were measured
read-only. Speed requests use hundredths of km/h. The recorded pad
reports 1.93, 2.25 and 2.57 km/h near nominal 1.92, 2.24 and 2.56 targets.
For the URTM024, the measurement check allows
up to 0.04 km/h difference in speed telemetry. Incline requires an exact
match. A write timeout, missing indication and unconfirmed measurement
are reported separately. The URTM024 reported 1.1 mph for 1.94 km/h and
1.2 mph for 2.00 km/h. A 2.26 km/h command produced 1.3 mph. This
suggests the pad discards hundredths before converting to mph. For the
recorded speed range we round Bluetooth commands up to the next tenth
of km/h, capped at 6.43 km/h. Confirmation still checks the original
mph target. The maximum may fall short of 4.0 mph. The dashboard distinguishes partial
changes from unchanged speed at timeout. Commands are never retried automatically.

### Checking flash usage

On the board, **Check flash usage** reads file sizes on demand when
debug tools are enabled. Compare readings before and after walking.
The footer's heap value is RAM. Flash is free filesystem storage.
File sizes exclude filesystem overhead. The two active save slots
are overwritten in turn. Generation is a counter, not a file count.
The app does not write BLE recordings or logs to the board.

## Extending and verifying

- economy.py contains prices, upgrade tables, throughput and refund rates.
  The iron bar recipe is active. Research gates and later recipes are planned.
- factory.py contains RULES, the flag decoder, session logic and save format.
  Missing fields retain their previous values. A decreasing counter starts
  a new walk. The first distance after connecting earns nothing.
- inputs.py feeds packets from the simulator, recording or BLE.
- main.py serves assets and JSON. Inspect GET /api/state for raw distance,
  elapsed seconds and tail_hex. All prices and the coins balance are integers
  in $0.00001 units.
  POST /api/move accepts `{"pos":50,"dest":51,"tile":"B"}`.
  POST /api/build accepts e.g. `{"pos":51,"tile":"E","previous":"."}`.
  Positions start at zero in row-major order. Use E/S/W/N for belts,
  B for a chest, F for a forge, $ for a shop and . to dismantle.
  POST /api/empty takes `{"pos":50,"serial":0}` with the current
  factory.empty_serial from the snapshot. POST /api/upgrade takes
  `{"pos":50,"tile":"B","level":0}` with the current zero-based level.
  Send `"locked":true` to unlock iron. POST /api/walk takes `{}`.
  In the simulator POST /api/sim accepts speed, incline, add (metres)
  and connected. POST /api/reset takes `{"confirm":true}`.
  Use application/json. Polls and actions run serially in each tab.
- Edit game.js for Canvas drawing and animation, index.html and style.css
  for layout. No external assets are needed.

Local checks covered the recorded stream, rules, save recovery, in-memory
HTTP requests and JavaScript with mock controls. Live browser and board
checks remain open. Verify stationary versus stale status, walking with
two tabs, disconnect/reconnect, refresh, purchase and power cycle. Check
that the expanded bin survives and monitor free heap during sustained
Wi-Fi and BLE use.
