# Walking Factory — game design and implementation brief

## Playable factory

Walking powers a persistent top-down factory. Only mines are fixed.
The coal mine feeds a five-item chest on its right. Iron starts locked.
Players build independent chest buffers, directional belts and $0.035 shops.
Each belt holds one item and advances at its own rate. A wooden belt
needs five production metres per tile. Iron, steel and advanced steel run at 3×, 8× and 24×
that speed. A blocked output holds its cargo until space is available.
Inspecting a square shows only that building's information and upgrades.
Mine depth advances one metre per item. Research will eventually gate
higher levels.

Chests accept a single item type until explicitly cleared. The inspector
shows the payout for selling all contents at the overflow price. A waiting
delivery can enter as soon as the sale releases the type lock.

| Item | Shop | Chest overflow (10%) |
|---|---:|---:|
| Coal | $0.0010 | $0.0001 |
| Iron ore | $0.0020 | $0.0002 |
| Iron bar | $0.0050 | $0.0005 |

The engine counts integer units of $0.00001. A level 1 mine needs 10
production metres per item. Multiply new distance by 1 + 0.1 × incline percentage,
clamped to 0–9% incline. Keep partial progress across walks. The HUD
reports unmodified walking speed and distance.

At 1 mph and 0% incline, the starting chest fills at 50 m. At 1,550 m
the player can buy a $0.015 belt. Place it facing east beside the chest
and save for a $0.035 shop at 5,060 m total. Dismantling returns 90% of
the base and upgrade costs. Chest upgrades reach 10,000 items. The Prices
button beside the balance compares shop and overflow prices per item.

At 1 mph and 0% incline, following the belt and shop purchases above with
no other spending makes iron affordable at 8,275 m (about two hours after the coal shop).
The $0.327 iron unlock will eventually belong to a research system.
Buying a $0.005 chest for iron at 8,325 m earns $0.0074 in overflow
before the iron shop opens at 8,755 m, 20 m sooner than skipping the chest.

## Forge

With both shops running at 1 mph and 0% incline, the $1.455 forge becomes
affordable at 13,570 m, about three hours after the iron shop opens.
Belts supply coal and iron ore. The forge starts with 100 slots per input.
Paid upgrades expand both limits together up to 10,000 each. Surplus inputs
sell for 10% of their shop price, even when the output is blocked. The tile shows compact Fe and C counts. It waits for both inputs, then
uses one coal and one ore per bar every 10 production metres. Finished bars
go to a compatible adjacent chest first or an outward belt leading to a shop.
If neither can accept a bar, the forge holds it and pauses.

Gold mining will start locked when added. Advanced recipes are future work.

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
- On first connection or reconnection, use the first distance reading as the baseline. Then credit positive differences exactly once. A repeated distance produces zero credit. A decrease starts a new baseline. This first-version policy skips any unobserved movement during a disconnect.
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

Use a fixed top-down view with a slight slant so machine fronts remain visible. Give timber belts warm wooden slats, coal a dark readable silhouette, and later steel belts metal rollers. Reserve space beside the existing machinery for the iron line and forge. Upgrades change a component's appearance at its current location. The initial factory should still be recognizable several purchases later.

In the first scene, make the mine outlet, belt direction, bin fill level, and overflow sale legible at a glance. A small HUD shows walking speed, session distance, coins, and storage occupancy. Place the upgrade action beside the bin or its storage readout. Use a brief coin or “+1” animation when overflow sells. Artwork can start as simple original sprites. Keep sprite selection, positions, and animation timing separate from economy rules so the artist can replace assets without changing Python. Serve assets from the C5 and check their total size against the board's available filesystem.

## Original milestones and acceptance checks

1. **Linux playable slice.** Inspect existing files first. Separate reusable FTMS decoding from hardware imports. Implement replay, the pure Python engine, a local HTTP server, and the single factory scene. Include a deterministic walk through the 90 m example. A developer should be able to run the game from a clean checkout, open localhost, buy the bin, and change the graphics without a walking pad. Document the actual start and test commands.
2. **Early C5 integration check.** While the first slice is small, receive real notifications and serve a page showing the latest speed and distance at the same time. The known environment is a Seeed XIAO ESP32-C5, MicroPython 1.29.0, USB at `/dev/ttyACM0`, and Linux tools in `~/.venvs/xiao-c5`. Verify the live link on hardware; the captured packets prove decoder behavior only.
3. **Standalone first release.** Serve the same browser assets and run the same rules on the C5. Test a stationary pad, a walk, repeated packets, a disconnect/reconnect, a new session, a browser refresh, two open tabs, a repeated purchase, and a power cycle after a saved upgrade. Verify no double credit or double charge. Check free heap over a sustained BLE and Wi-Fi session. Record observed results separately from simulated tests.

