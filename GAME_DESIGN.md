# Walking Factory — game design and implementation brief

## Playable factory

Walking distance powers a persistent 12 × 7 factory. The coal, copper and
iron mines and the gold warehouse are fixed. A new game starts with a
powered coal mine at E2 and a 16-item chest at E3. Copper is at B5
and iron is at J2. Coal sells for $0.001 at a shop,
iron ore for $0.002 and iron bars for $0.005. Overflow pays 10% of shop
value. Prices are integer units of $0.00001. Dismantling refunds 90% of
building and upgrade purchases.

On the pad, calculate work from measured speed and elapsed pad seconds.
The simulator uses simulated distance. Multiply work by 1 + 0.1 × incline
percentage, clamped to 0–9% incline. Retain partial progress across walks.
Display actual speed and distance. A starting mine needs 10 production
metres per item. A wooden belt holds one item and needs 5 metres per tile.
Iron, steel and titanium belts run at 3×, 8× and 24× respectively.

## Power

Each mine, research center, forge, furnace, factory or connected conveyor
network uses one slot while assigned. Shops and chests are passive. Walking
pauses and blocked outputs leave assignments intact. Direct mine or processor
output to a belt requires that belt to be powered. Passive storage lets
players alternate production, transport and processing with limited power.

Chests serve outward belts in clockwise order, beginning east and skipping
unpowered or occupied exits. Each successful transfer advances the stored
direction. The chest remembers its turn across empty periods and saves.
Separate routes still consume separate slots.

A belt connects to the belt it points into. Side contact alone never joins
routes. Use the oldest surviving placement as anchor. When a route splits,
the section containing that anchor inherits power. Merging powered networks
retains the earlier assignment. The debug capacity override is temporary.
Reducing capacity releases the newest assignments first.

## Research and progression

One lab costs $0.050 and holds two types with 10 items per type initially.
Its tile shows compact counts. Full buffers sell surplus at overflow prices
by default. Turning off lab overflow sales blocks incoming belts until space opens.
A third material waits for space. Players can sell either stored type.
Powered belts can supply an unpowered lab. While walking, a powered lab
also draws project materials from edge-adjacent chests. Each production
metre advances active research by one research meter. Consume each input
in proportion to total progress, rounding the number consumed down to whole
items. Each ingredient must be available to advance its next share. For
iron mining, 22 coal supports 22% progress. Refill as space opens, pause
when a required input runs out and resume without charging twice.
Completed projects are permanent.

| Milestone | Condition | Example total distance at 0% incline |
|---|---|---:|
| First chest expansion | Sell 50 overflow coal | 660 m |
| Coal shop | $0.035 after first belt | 6,500 m |
| Lab | After selling the first full chest | 7,000 m |
| Start iron mining research | Deliver 100 coal | 8,500 m |
| Unlock iron | 3,219 research meters | 11,719 m |
| Power II | Deliver 250 iron ore, earn 6,180 research meters | 21,649 m |

The README gives the exact route. Research replaces the cash iron unlock.
Power research uses 1.6 mph and 2% incline as its reference pace (1.92×
the original production rate). Relative to the original distances, storage
uses 1.25× and industry, efficiency and conveyor tiers use 1.5×.
Iron mining and the splitter retain their original distances.

Power II requires iron mining. Later projects provide up to eight slots.
Conveyor materials require research and a purchase for each upgraded tile.
Chests start at 16 items, one per icon slot. Machines and labs start at 10 per input. The first
expansion to 100 costs $0.005 without research. Separate chest and shared
machine/lab technologies unlock 250, 500, 1,000,
2,500, 5,000 and 10,000. Each upgrade still costs money.

## Industry and victory

Coal fuels both iron and copper smelting. A steel furnace combines iron
bars and coal. Factories make iron, copper and steel gears and toys, copper wire and motors. See economy.py
for all requirements and prices. Each batch starts at 10 production metres.
Mines, forges and factories can buy level 2 efficiency directly. Levels
3–10 require sequential research for each building type. Researching
the splitter enables round-robin distribution to outward conveyor branches.
Inputs can arrive without power and excess sells at overflow prices.
A chest can share an edge with at most one mine, shop, lab, production
machine or warehouse in total. Diagonals and other chests do not count.
Use up to four belts, or three if a building occupies one side. For example,
use mine → chest → belt → lab. In older layouts, a chest marked **!** keeps
its inventory and belt connections but pauses direct transfers until moved
away from the extra building.

Output goes to compatible adjacent chests first, then outward powered belts.
A machine with a blocked output holds one finished product and pauses.

Gold cannot be mined or manufactured. The permanent warehouse at L7 holds
1,000 gold bars bought at $10 each. Filling it wins the game. Play can
continue afterward. Version 5 starts fresh without migrating prior saves.

## Runtime design

| Component | Responsibility |
|---|---|
| Walking input | On the C5, subscribe to FTMS Fitness Machine service `1826`, Treadmill Data `2ACD`. On Linux, replay captured packets with timestamps. Both paths feed the same decoder and walking-update interface. |
| Python engine | Own walking credit, inventory, sales, purchases, and persistent state. Keep the rules compatible with CPython and MicroPython. Pass readings and actions into the engine explicitly so tests can advance a walk instantly. |
| HTTP server | Serve local assets, return small JSON snapshots, and apply purchases through the engine. Keep platform-specific networking outside the rules. |
| Browser | Use HTML and CSS for the HUD and controls, JavaScript and Canvas for the factory. Animate between snapshots using the browser's frame clock. The C5 sends quantities and machine state, not sprite positions. |

The finished setup uses the C5, walking pad, and a phone or desktop browser on the home network. Linux is the development host. The C5 continues collecting distance and running the factory when the browser closes. Two open tabs observe the same inventory and balance.

### Input and session handling

- A reading can contain speed, total distance, incline, or elapsed time. Decode fields from each packet's flags. Missing fields mean “no update.” A speed-only packet must preserve the previous distance baseline.
- Use distance readings for walking statistics. Count positive changes once and reset the baseline on reconnect or a counter decrease.
- For production, establish a baseline on the first moving sample. Each new pad second earns work at the measured speed. Skip stopped, duplicate and stale intervals. A distance jump never adds production.
- Distinguish a connected pad reporting zero speed from a lost connection. When data goes stale, stop animating the belt and show “Waiting for pad data.” Resume from real readings. Treat a stale timeout as configurable.
- The observed pad advertises as `URTM024`. Verify the FTMS service and characteristic after connecting. Reuse the existing Bluetooth test where appropriate. Production code should recover after a disconnect without requiring a browser refresh.
- A captured walking packet is `9C25 6000 8000 0000 0000 0000 0000 000E 0000 0000 00EE 01C2 0100`. Expected fields include 0.96 km/h, 128 m, 0.0% incline, and 494 seconds elapsed. Preserve unfamiliar trailing bytes in debug output. The original capture does not establish their meaning.

### Browser contract

Start with polling at about twice per second. See README.md for the current API. Snapshots include the
map, per-cell inventory, cargo progress and sales totals. The engine validates
placement, purchases and funds. Use the expected tile and building level to
prevent stale requests from charging twice. Disable the purchase button while its request is pending. Render the newest revision when polls and purchase responses arrive out of order; allow a fresh baseline after server restart.

### Saving progress

Save a small versioned record containing inventory, coins, coal sold, upgrade ownership, and the production remainder. Derive capacity from the rules and owned upgrades. Checkpoint dirty state periodically (start with 60 seconds) and save a successful purchase before acknowledging it. A power cut may lose production since the last checkpoint. Keep a last-known-good save or use a verified atomic replacement strategy for the target filesystem. On boot, recover the most recent complete save and establish a fresh treadmill distance baseline. Never write flash for every BLE notification.

## Visual direction

Draw connected turns as continuous curved conveyor sections. Keep belt
throughput and cargo progress independent of that artwork. After 60 seconds
of walking without progress anywhere, tint the terrain red behind the
machinery and show a suggested action. Count partial cycles as progress.
A stopped, disconnected or stale pad clears the alert.

Use a fixed top-down view with a slight slant so machine fronts remain visible. Give timber belts warm wooden slats, coal a dark readable silhouette, and later steel belts metal rollers. Reserve space beside the existing machinery for the iron line and forge. Upgrades change a component's appearance at its current location. The initial factory should still be recognizable several purchases later.

In the first scene, make the mine outlet, belt direction, bin fill level, and overflow sale legible at a glance. A small HUD shows walking speed, session distance, coins, and storage occupancy. Place the upgrade action beside the bin or its storage readout. Use a brief coin or “+1” animation when overflow sells. Artwork can start as simple original sprites. Keep sprite selection, positions, and animation timing separate from economy rules so the artist can replace assets without changing Python. Serve assets from the C5 and check their total size against the board's available filesystem.

## Original milestones and acceptance checks

1. **Linux playable slice.** Inspect existing files first. Separate reusable FTMS decoding from hardware imports. Implement replay, the pure Python engine, a local HTTP server, and the single factory scene. Include a deterministic walk through the 90 m example. A developer should be able to run the game from a clean checkout, open localhost, buy the bin, and change the graphics without a walking pad. Document the actual start and test commands.
2. **Early C5 integration check.** While the first slice is small, receive real notifications and serve a page showing the latest speed and distance at the same time. The known environment is a Seeed XIAO ESP32-C5, MicroPython 1.29.0, USB at `/dev/ttyACM0`, and Linux tools in `~/.venvs/xiao-c5`. Verify the live link on hardware; the captured packets prove decoder behavior only.
3. **Standalone first release.** Serve the same browser assets and run the same rules on the C5. Test a stationary pad, a walk, repeated packets, a disconnect/reconnect, a new session, a browser refresh, two open tabs, a repeated purchase, and a power cycle after a saved upgrade. Verify no double credit or double charge. Check free heap over a sustained BLE and Wi-Fi session. Record observed results separately from simulated tests.

