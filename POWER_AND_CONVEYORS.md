# Add power to the existing mining game

Implement a power-slot system in the current game. Mines, conveyors, chests, forges, factories, research labs, and walking-speed input already exist. Integrate power with their existing interactions and simulation logic.

## Operating rules

- Start with one power slot. A mine, forge, factory, research lab, or connected conveyor network occupies one slot while powered. Chests are passive buffers and use zero slots.
- Use power as an additional condition for work. A powered unit operates under the existing walking-speed, input, and output rules. Releasing power pauses that unit and preserves its inventory and work in progress.
- Stopping the treadmill pauses work but retains the power assignment. Resuming walking lets the same unit continue. This lets the player distinguish “I stopped walking” from “I transferred power elsewhere.”
- Integrate additional simultaneous slots with the existing research system. Use the current game’s research conventions for the upgrade.

## Inspection and power controls

Keep single-click for inspection. Selecting a belt highlights its entire connected network. Show power status and a large power toggle in the selected unit’s info panel. Double-clicking a unit or pressing P with it selected performs the same toggle. Ignore the shortcut while a text field has focus.

| Action | Result |
|---|---|
| Power on with a free slot | Assign the slot immediately. |
| Power on while the sole slot is occupied | Transfer power in one action. Label the panel action with both units, e.g. **Move power from Mine 1 to Conveyor 2**. |
| Power on when multiple slots are all occupied | Let the player select which assignment to release. Apply the transfer as one action. Cancel keeps all assignments. |
| Power off | Release the slot immediately. For a conveyor, this applies to the whole network. |

## Map and power bar

Display a persistent count such as **1 / 2 slots used** and one named entry per powered unit. Give each entry a release control. Use existing display names where available and readable defaults otherwise.

Give each powered building a visible lightning badge. For a powered conveyor network, draw one badge anchored to its first placed belt. Any belt in that network can inspect it or toggle its power, including when the badge is offscreen. Keep the badge visible while the unit is assigned, even when stationary or blocked. Use the existing machinery and belt animations to indicate actual operation. The info panel can identify the reason for inactivity, such as **Walk to resume** or **Needs ore**. Chests already communicate buffer contents.

When slots are unused, give the power window an amber border and show the free count (for example, **1 / 2 used · 1 slot free**). Restore the normal border as soon as all slots are assigned. Base the highlight on assignments, including units paused or blocked.

## Debug capacity control

Add a **Power slots** integer control in the existing debug section, visible only in debug mode. Allow a temporary capacity override of one or more slots. Apply changes immediately to the simulation and the power window. Provide **Reset to research capacity** and clear the override when leaving debug mode. If capacity falls below current usage, release the most recently assigned units first until usage fits. Preserve their progress as with a normal power release.

## Conveyor layout edits

Use actual belt connections to determine network membership. Parallel routes that merely touch along their sides remain independently powerable. Power consumes no map space and needs no motor tile.

- **Extend:** keep the network’s assignment and badge location.
- **Split:** the section containing the badge anchor retains the assignment. Other sections start unpowered.
- **Remove the anchor:** move it to the oldest surviving belt. If this removal also splits the route, that belt’s section inherits the assignment. Release the slot when the last belt is removed.
- **Merge:** the joined network is powered if either original network was powered. If both were powered, free the redundant slot and display one badge.

## Acceptance checks

1. Power a mine and walk. Transfer the sole slot to a belt via P. Mining pauses, the mine’s accumulated output remains available, and the connected route can move material under the existing transport rules. The bar reads **1 / 1** throughout the handoff.
2. Single-click a belt beside a parallel route. Only the selected network highlights. Double-click another belt on the selected network to toggle the entire route.
3. With a route powered, stop walking and resume. Its badge and slot persist. Belt motion follows walking speed.
4. Unlock a second slot and power a forge alongside the route. Attempt to power a research lab. Replacing the forge leaves the route running. Canceling the choice leaves both existing assignments intact.
5. Join two powered routes, then split them. Verify the slot count, badge count, and powered section after each edit.
6. Raise capacity from one to three in debug mode with one unit assigned. Verify two free slots and an amber border. Fill both slots and verify the normal border returns, even when walking stops. Lower capacity to two and verify the newest assignment is released. Exit debug mode and verify research capacity is restored and the control disappears.
