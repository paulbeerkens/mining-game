# Walking Factory

From this directory, on Linux with Python 3.11 or later, run

```sh
python3 main.py
```

Open **http://127.0.0.1:8000/**. No packages or build step are required.
Set the simulator speed to 1.6 mph and incline to 2%. Choose **Prices** beside
the balance to compare full shop prices and chest overflow payments.

### First walk through Power II

One slot starts assigned to the coal mine. Double-click or double-tap a
machine or belt to switch power, even with a construction tool selected.
Move and Dismantle keep their editing actions. You can also select a unit
and press **P** or use the large power button in the inspector.
Transferring your only slot pauses the previous unit, including its partial
work. Chests and shops are passive. A lab can receive supplies without power.

This route uses 1.6 mph, 2% incline, first-tier storage upgrades and no manual chest sales.
Stop between steps to rearrange buildings without advancing the simulation.
Times are cumulative, rounded to the nearest minute. At 2% incline each
metre walked earns 1.2 production metres. The distances below are production
metres, so the final milestone takes about 18.04 km of actual walking.

| Production distance | Time | What to do |
|---:|---:|---|
| 0 m | 0:00 | Leave the coal mine at E2 powered. |
| 160 m | 0:03 | E3 fills with 16 coal. Overflow pays $0.0001 per coal. |
| 660 m | 0:13 | Spend $0.005 to expand E3 to 100 slots. |
| 3,000 m | 0:58 | Place a $0.015 eastbound wooden belt at F3. Keep mining. |
| 6,500 m | 2:06 | Buy a $0.035 shop at G3. Switch power to F3. |
| 7,000 m | 2:16 | After 100 sales, move the shop to H3. Select **Lab** ($0.050) and click G3. Expand the lab to 100 per type. Choose **Research → Iron mining** and power E2. |
| 8,000 m | 2:35 | Power F3 to deliver 100 coal to the lab. |
| 8,500 m | 2:45 | Power G3. Iron mining takes 3,219 research meters. |
| 11,719 m | 3:48 | Iron at J2 unlocks. Build a chest at J3, expand it to 100 slots and place a southbound belt at J4. Move the lab to J5, choose **Power II** and power J2. |
| 12,719 m | 4:07 | Power J4 to deliver 100 iron ore. |
| 13,219 m | 4:17 | Power the lab until it runs out of ore at 40%. |
| 15,691 m | 5:05 | Power J2 to mine another 100 iron ore. |
| 16,691 m | 5:24 | Power J4 to deliver the second load. |
| 17,191 m | 5:34 | Power the lab to reach 80%. |
| 19,663 m | 6:22 | Power J2 to mine the final 50 iron ore. |
| 20,163 m | 6:32 | Power J4 to deliver the last load. |
| 20,413 m | 6:36 | Power the lab to finish the remaining 1,236 research metres. |
| 21,649 m | 7:00 | Power II completes. Release the lab slot and power two units at once. |

The teal mine at B5 is copper. Inspect it for the required research.
**Debug funds**, **Power slots** and **+32.8 ft** can speed up testing.

### When the map turns red

After roughly a minute of walking without any factory progress, the terrain
turns red and a message above the map suggests what to check. A single
working line keeps the normal background, even between finished items.
Stopping, disconnecting, losing fresh pad data or resuming work clears the
warning. Changing the layout or switching power gives you another minute.

### Power and research

- Connected belts share a single assignment. Click any belt to see the
  connected route. The oldest belt carries the lightning badge. When a
  route splits, the badge section keeps power. Merging powered routes frees a slot.
- The power bar shows assignments even while stopped. Click a name to inspect
  it or × to release it. An amber border means a slot is available. When all
  multiple slots are occupied, choose a unit to replace or cancel.
- The debug slot override is temporary. Reducing capacity releases the newest
  assignments first. **Reset to research capacity** restores the earned limit.
- Research unlocks up to eight simultaneous slots. Each conveyor tier requires
  its own technology. Chests start at 16 slots, machines and labs at 10 per input. All expand to 100 for $0.005 without
  research. Later upgrades require chest or shared machine and lab research.
  Pay for upgrades per building.

### Power research supplies

Each project requires the preceding power tier. Power II starts after iron mining.
Times assume 1.6 mph at 2% incline with continuous power and supplies.
Capacity is per material. Smaller labs can finish the same projects in batches.

| Project | Supplies | Hours | Lab capacity for one load |
|---|---|---:|---:|
| Power II | 250 iron ore | 2 | 250 |
| Power III | 1,000 coal | 6 | 1,000 |
| Power IV | 2,000 iron ore | 12 | 2,500 |
| Power V | 3,000 iron bars | 20 | 5,000 |
| Power VI | 5,000 iron bars + 1,000 copper bars | 30 | 5,000 |
| Power VII | 7,500 iron bars + 2,500 copper bars | 42 | 10,000 |
| Power VIII | 10,000 iron bars + 5,000 wire | 56 | 10,000 |

### Supply the lab with one power slot

Collect coal in a chest at E3, place the lab at F3, select
**Iron mining**, then transfer power to the lab. On your next walk the lab
draws coal directly from the chest. No belt or second power slot is needed.

A powered, supplied lab earns one research meter per production metre,
including the incline bonus. Materials are consumed gradually as you walk.
For iron mining, each 32.19 research meters consumes one coal. With 22 coal
you can reach 22% (708.18 meters), then resume when more coal arrives.
Projects with multiple ingredients need some of each to begin. The ingredient
covering the smallest share limits progress. The inspector shows materials
used and the percentage reachable with current supplies. Switching projects
or ending a walk preserves progress.

The flask fills as research progresses and shows a percentage. Bubbles and
teal lights rise while a powered, supplied lab is researching during a walk.
**IDLE**
means no project is selected. An empty **0%** flask means the selected
project has no progress. A red **!** means no matching supplies are
available. An amber **!** means more supplies or a free material slot
is needed. The fill level stays visible when research pauses.

The tile shows two material counts, such as **71 C** and **10 Fe**.
Each type has its own 10-item starting buffer. Inspect the lab to see exact stock,
nearby supplies and progress. **Sell material** clears one type at overflow
prices. Powered belts can deliver even when the lab is off. **Sell overflow** defaults
to **On**, selling surplus at 10% of shop value. Switch it **Off** in the
lab inspector to hold incoming items on their belts until the lab has room.
The setting persists across reloads. A third type always waits on its belt.

Only edge-adjacent chests supply the powered lab. It draws the selected
ingredients up to the amount needed or the buffer limit. For example, a
250-bar project can use 100 bars inside an upgraded lab and 150 in nearby chests.
As bars are used, the lab draws replacements from the chests. Powered
belts can refill it too. Research pauses only when a needed ingredient
runs out or power or walking stops. Moving the lab keeps its progress.
Dismantling loses unfinished work and inventory.

Select a chest and choose **Empty chest** to sell its contents in one
transaction at the displayed overflow value. Each chest remembers its
first item type, even when drained by a belt. Other materials wait.
**Empty chest** or **Clear item type** releases the lock. A waiting item
can enter immediately and set the new type. Older mixed inventories can
still be emptied at their respective overflow prices.

**Lifetime overflow** counts automatic sales of excess deliveries across all
item types for that chest. Manual sales are excluded. Each shop tracks its own
lifetime items sold and revenue. Moving or upgrading keeps these totals.
Dismantling and rebuilding starts them at zero.

With **Belt** selected, press **R** over an empty square to rotate the preview. Hover over a placed belt and press **R** to turn it clockwise. Use **Rotate** to set the direction for new belts without changing tools. An outward belt draws from the
chest immediately behind it. Each belt holds one item, shown in five positions at 20% intervals.
It stops at the end if the next tile cannot accept that item. Placing a receiver immediately transfers blocked cargo, even while stationary. Belts can
turn, feed another chest or deliver to a shop. Mines prefer an adjacent
chest, then an outward belt. Ties resolve east, south, west, north.

Choose **Move** or press **M**, select a belt, chest, forge or shop, then select
an empty square. Moving is free and preserves chest contents, upgrades,
belt direction and sales history. Moving a belt discards its cargo without
payment and resets its progress. Select the source again or
press **Esc** to cancel. Mines and the gold warehouse stay fixed.

Press **D** to select **Dismantle**, then click a building to immediately remove it unless it is a mine or the warehouse. It refunds 90% of the base and upgrade costs
and discards any inventory on that square. Rotating an
existing belt preserves its tier and cargo. Use **Debug funds** on the board or in the simulator to add $0.001, $0.01, $1 or $10.
**Reset inventory** permanently removes both save slots for the active
factory and starts a new walk with zero funds, the coal mine, a single
empty chest beside it and locked iron and copper mines. All upgrades, gold,
research, items and sales history are lost. The simulator returns to zero
speed and incline. A physical pad stays connected and keeps running.
Version 5 uses factory.save5-0 and factory.save5-1. Linux ignores older
saves and leaves them in place. The board removes obsolete slots.

### Processing and gold

A forge costs $1.455. To share coal without crossing conveyors, move the
shop and lab out of the way and use these two routes.

- **Iron** — place a forge at H3. Point F3 and G3 east from the E3 coal
  chest and I3 west from the J3 iron chest. Place an output chest at H4
  or point a belt south at H4 into a shop at H5.
- **Copper** — place a second forge at E5 and choose the copper bar recipe.
  Point E4 south from the E3 coal chest. Put a chest at C5 beside the copper
  mine and point D5 east into the forge. Collect bars at E6.

A belt pointing into the side of another forms a visible bend. Its slats
and cargo follow the turn. Side-by-side parallel belts stay separate.

A chest can share an edge with at most one mine, shop, lab, production
machine or warehouse in total. Diagonals and other chests do not count.
Use up to four belts, or three if a building occupies one side. For example,
use mine → chest → belt → lab. In older layouts, a chest marked **!** keeps
its inventory and belt connections but pauses direct transfers until moved
away from the extra building.

Every chest distributes its stock clockwise across available outward belts.
It remembers the next direction even when empty or after reloading. Blocked
and unpowered belts are skipped. The chest stays passive. Each independent
route still needs its own power slot. Alternate between filling buffers and
running machines if slots are limited.

Research **Belt splitter** with 25 iron bars, then select **Splitter**
beside the belt tool and place it on an empty square for $0.030. Rotate
with **R**. Place outward belts directly ahead or on either side.
The splitter cycles through available branches and holds its cargo if all
are full. Branches share power with the splitter. Dismantling a new
splitter refunds $0.027 before upgrades.

Each processor starts at 10 production metres per batch. Unpowered machines
accept ingredients from powered belts. Finished items go to a compatible
adjacent chest first, then to a powered outward conveyor. Blocked machines
hold one finished item and pause. Surplus inputs sell at 10% of shop value.
Inspect a forge or factory and select **Recipe** between batches.

| Building | Inputs | Output |
|---|---|---|
| Forge | Coal + iron ore | Iron bar |
| Forge | Coal + copper ore | Copper bar |
| Steel furnace | 2 iron bars + 2 coal | Steel bar |
| Factory | 2 matching iron, copper or steel bars | Matching gear ($0.018, $0.024 or $0.060) |
| Factory | 2 matching gears | Matching toy car ($0.045, $0.060 or $0.150) |
| Factory | Copper bar | Copper wire |
| Factory | 2 steel bars + 2 iron gears + 2 wire | Motor ($0.200) |

Use **Prices** to compare every product. Gold is only purchased. Inspect
the warehouse at L7 or click the gold counter. Buy one, ten or the maximum
affordable number of bars at $10 each. Deposits are permanent. Filling all
1,000 spaces wins the game and you can continue playing.

Copper smelting unlocks copper gears and toys. Steelmaking unlocks
their steel counterparts. The original gear is now labeled iron gear.

### Production and prices

Mines, forges and factories use separate efficiency research tracks.
Level 2 can be purchased immediately. Research each subsequent level in
order, then buy the upgrade on each building. Forge and factory speed
upgrades leave input capacity unchanged. Steel furnaces retain their
base speed. The research menu highlights current progress and suggests
an available project based on Power II, saved progress, supplies and distance.
Grey projects list missing technologies. A project can start before all
its materials arrive.

Each mine starts at one item per 10 production metres. Depth increases by
one metre per extracted item. A wooden belt moves one item per 5 production
metres. Iron, steel and titanium belts run at 3×, 8× and 24×
the wooden rate. Mine levels start at 1×, 1.5× and 2× and reach 24×
at level 10. The browser shows potential throughput at
the current pace. Blocked belts still show this capacity. Actual deliveries depend on supply and downstream space.

Multiply walking speed in metres per minute by (1 + incline × 0.1) and
the level multiplier, then divide by the base distance per item. At
3.6 km/h and 1% incline a wooden belt can move 13.2 items per minute.
The physical pad and packet replay drive production from measured speed
and changes in pad elapsed seconds. Incline is capped at 9%. The first
moving sample establishes a baseline. Repeated timestamps, stops, and
gaps of five seconds or longer earn no work. The pad's distance counter
feeds walking statistics only. The desktop simulator uses simulated
distance so its manual +10 m control also advances production.

Full chests automatically sell surplus for 10% of the shop price.
Coal sells for $0.001 at a shop and iron ore for $0.002. The first
chest expansion costs $0.005 for 100 slots. At 1.6 mph and 2% incline,
the initial chest fills and sells 50 overflow coal in about 12 minutes 49 seconds.
The next expansion costs $0.50 for 250 slots. Later levels reach 10,000 slots.

The dashboard shows mph and feet, switching distances above 100 ft to
miles with three decimal places. The simulator button adds 10 metres
(about 32.8 ft). The game and API still use metric units internally.
**This walk**, **Walk time** (HH:MM:SS) and **Steps** show session counters. Each **Lifetime**
value counts activity observed by this factory across walks. Both sets of
counters resume after reboot. Resetting the entire factory clears all totals.

**Today** includes every walk on the current local calendar day. **Last active**
shows the most recent earlier day with recorded distance, time or steps.
Rest days are skipped even when the board stays on. A green arrow marks
each total that beats that day’s value. The first active day has no comparison. **Lifetime** shows the totals across all walks. After power-up, open
the game to sync the board to your browser’s local date. Activity before
the first sync counts toward the day you connect. The board continues
rolling over at midnight while powered, assuming 24-hour days between syncs.
The step reading is an unverified interpretation of
the final three little-endian bytes on URTM024 packets with flag 0x2000.
The simulator assumes two steps per metre. Steps do not affect production.

Stop holds the pad stationary. Disconnect simulates lost data while the
virtual machine keeps moving. Reconnect skips movement missed during the gap.
New walk resets session distance, time and steps and keeps your factory and partial coal.

The server owns one factory shared by all tabs. Closing a tab doesn't stop
the simulator. Use Ctrl+C to stop the server. Use a different save prefix
for independent playthroughs, for example `python3 main.py --save /tmp/game2`.
Progress alternates between two numbered save files every 60 seconds when
dirty and immediately on purchase or **New walk**. Unexpected power loss
can cost up to a minute of unsaved production and walk stats. Select
**New walk** before powering down to save lifetime totals and clear the session.

## Replay and tests

```sh
python3 -m unittest -v
python3 main.py --replay ../esp32-basic/walk.jsonl --rate 10 --save /tmp/replay
```

Replay starts at server launch. Open or refresh the page promptly. Omit
`--rate 10` for real time. Each JSONL row contains elapsed milliseconds
`t_ms` and a hex string `hex` for one FTMS Treadmill Data notification.
The neighboring walk-sample.jsonl is stationary. The longer walk.jsonl
credits 81 m from a 353 m baseline and stores eight coal on a fresh save.
Replay ends after the last row. Restarting replays the walk again.

## XIAO ESP32-C5

Target is MicroPython 1.29 with aioble. The board joins your Wi-Fi as a
station and hosts HTTP on port 80. Use a trusted LAN. Anyone able to reach
the device can view stats, reset walk distance and spend game coins.
On the ESP32, select **Unlock debug** in the footer to show debug funds,
power slots, inventory reset and flash usage. **Lock debug** or reload the
page to hide them again. This button only changes visibility in your tab.
Anyone with dashboard access can still call the debug endpoints. Set `DEBUG_TOOLS = False` in settings.py and restart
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
and web assets. Back up same-named files first. Before upload and on board startup,
cleanup_saves.py removes only factory.save0, factory.save1, factory.save4-0
and factory.save4-1 from the board root. Current version 5 slots are kept. Use `PORT=/dev/ttyACM1 ./run.sh install` for a different port.

### Develop over USB

Run `./run.sh`. The board prints its IP and local URL when Wi-Fi connects. Open `http://mining-game.local/` on the same network.
To rename the board, set `HOSTNAME = 'mining-game'` in settings.py to
another unique name without the .local suffix. The board supplies the
name to DHCP and uses mDNS when supported. If the name does not resolve,
use the printed Wi-Fi IP address. Press Ctrl+C to stop. This runs the local main.py
without replacing any previously installed startup script.

### Install for standalone operation

Run `./run.sh install`. This writes main.py to the board, prints the configured local URL and resets the board.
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

The board footer updates every five seconds while connected to Wi-Fi.
CPU shows the percentage of measured task time spent outside the idle
task on the C5. It needs two samples and stays unavailable on firmware
without FreeRTOS runtime counters. On those builds, when MicroPython
exposes its asyncio I/O queue, the footer instead estimates **Event loop
busy** from time outside blocking I/O waits. This includes flash writes
and scheduling delays and cannot measure total chip utilization.
Peak loop delay shows how far the
slowest game loop tick ran past its 200 ms interval in that window.
A large delay can also come from blocking work such as a flash write.
Chip shows the internal temperature in °C when available. The Linux
simulator omits board readings.

Both mine gauges show the latest confirmed progress. At 2.89 km/h
and 2% incline, each new pad second advances a level 1 mine by about
9.63 percentage points. The footer lets you
compare the last pad packet age, the size and age of the latest distance
increase, and the time between dashboard updates. Ages are measured on
the board when it takes the snapshot.

### Checking flash usage

On the board, **Check flash usage** reads file sizes on demand when
debug tools are enabled. Compare readings before and after walking.
The footer's heap value is RAM. Flash is free filesystem storage.
File sizes exclude filesystem overhead. The two active save slots
are overwritten in turn. Generation is a counter, not a file count.
The app does not write BLE recordings or logs to the board.

## Extending and verifying

- economy.py contains prices, upgrade tables, throughput and refund rates.
  It also defines recipes, research requirements and the warehouse goal.
- power.py groups connected belts and reconciles assignments after edits.
- factory.py contains RULES, the flag decoder, session logic and save format.
  Missing fields retain their previous values. A decreasing distance during a connection starts
  a new walk. The first distance after connecting sets the stats baseline.
- inputs.py feeds packets from the simulator, recording or BLE.
- main.py serves assets and JSON. Inspect GET /api/state for raw distance,
  elapsed seconds and tail_hex. All prices and the coins balance are integers
  in $0.00001 units.
  POST /api/move accepts `{"pos":50,"dest":51,"tile":"B"}`.
  POST /api/build accepts e.g. `{"pos":29,"tile":"E","previous":"."}`.
  Add `"splitter":true` when placing a new splitter.
  Positions start at zero in row-major order. Use E/S/W/N for belts,
  B for a chest, F for a forge, R for a lab, T for a furnace, A for a
  factory, $ for a shop and . to dismantle.
  POST /api/empty takes `{"pos":28,"serial":0}` with the current
  factory.empty_serial from the snapshot. For a lab sale, also include
  the material key as item, its current amount and the lab uid.
  POST /api/upgrade takes
  `{"pos":28,"tile":"B","level":0}` with the current zero-based level.
  POST /api/efficiency takes pos, uid and the current zero-based speed level as level.
  GET /api/catalog lists recipes, research and costs. POST /api/configure
  takes pos, building uid and choice (project key, empty string to pause
  research, lab setting `overflow_on` or `overflow_off`, or recipe key). POST /api/power accepts uid (the cell's unit
  field), on (boolean) and optional replace (another unit id). Debug-only
  POST /api/slots takes count or null to reset. POST /api/gold takes count
  and previous (current gold bar count). POST /api/walk takes `{}`.
  In the simulator POST /api/sim accepts speed, incline, add (metres)
  and connected. POST /api/reset takes `{"confirm":true}`.
  Use application/json. Polls and actions run serially in each tab.
- Edit game.js for Canvas drawing and animation, index.html and style.css
  for layout. No external assets are needed.

Local checks covered the recorded stream, rules, save recovery, in-memory
HTTP requests and Chrome simulator controls. Live board
checks remain open. Verify stationary versus stale status, walking with
two tabs, disconnect/reconnect, refresh, purchase and power cycle. Check
that the expanded bin survives and monitor free heap during sustained
Wi-Fi and BLE use.
