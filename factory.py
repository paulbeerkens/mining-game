"""Shared CPython/MicroPython rules. All times are monotonic milliseconds."""
import binascii
import json
import os

import economy as econ
import power

RULES = dict(stale_ms=5000, checkpoint_ms=60000, stall_ms=60000)


def decode(packet):
    pos = 0

    def take(n, signed=False):
        nonlocal pos
        pos += n
        if pos > len(packet):
            raise ValueError('short FTMS packet')
        value = int.from_bytes(packet[pos-n:pos], 'little')
        if signed and value >= 1 << (8*n-1):
            value -= 1 << (8*n)
        return value

    flags = take(2)
    result = {}
    if not flags & 1:
        result['speed_kmh'] = take(2) / 100
    if flags & 2:
        take(2)
    if flags & 4:
        result['distance_m'] = take(3)
    if flags & 8:
        result['incline'] = take(2, True) / 10
        take(2)
    for bit, size in ((4, 4), (5, 1), (6, 1), (7, 5), (8, 1), (9, 1)):
        if flags & (1 << bit):
            take(size)
    if flags & 1024:
        result['elapsed_s'] = take(2)
    if flags & 2048:
        take(2)
    if flags & 4096:
        take(4)
    result['tail_hex'] = binascii.hexlify(packet[pos:]).decode()
    # Tentative URTM024 extension. Keep the raw bytes for comparison.
    if flags & 0x2000 and len(packet) - pos == 3:
        result['steps'] = take(3)
    return result


WIDTH, HEIGHT = 12, 7
DIRECTIONS = power.DIRECTIONS
OFFSETS = (1, WIDTH, -1, -WIDTH)
FIXED = {16: 'C', 21: 'I', 49: 'U', 83: 'X'}
RESOURCES = {'C': 'coal', 'I': 'iron', 'U': 'copper'}


def neighbor(index, direction):
    other = index + OFFSETS[direction]
    if 0 <= other < WIDTH * HEIGHT and abs(index % WIDTH - other % WIDTH) <= 1:
        return other
    return -1


MAJOR = 'CIUX$FRTA'


def chest_conflict(tiles, pos):
    found = False
    for d in range(4):
        i = neighbor(pos, d)
        if i >= 0 and tiles[i] in MAJOR:
            if found:
                return True
            found = True
    return False


def check_chest_placement(tiles, pos):
    # Check only affected chests so older layouts can be repaired in place.
    if tiles[pos] == 'B':
        conflict = chest_conflict(tiles, pos)
    elif tiles[pos] in MAJOR:
        conflict = False
        for d in range(4):
            i = neighbor(pos, d)
            if i >= 0 and tiles[i] == 'B' and chest_conflict(tiles, i):
                conflict = True
                break
    else:
        return
    if conflict:
        raise ValueError('Only one major building per chest. Use a belt between them.')


def building(tile):
    if tile in RESOURCES:
        return dict(level=0, progress=0, depth=0, locked=int(tile != 'C'))
    if tile in DIRECTIONS:
        return dict(level=0, progress=0, cargo='', delivered=0)
    if tile == 'X':
        return {}
    sales = dict(sold=0, earned=0)
    if tile in econ.MACHINES:
        sales.update(level=0, coal=0, iron=0, progress=0, bars=0, ready=0,
                     recipe=econ.MACHINES[tile][0])
    if tile == 'R':
        sales.update(level=0, project='', progress=0)
    if tile == 'B':
        sales.update(level=0, coal=0, iron=0, overflow_earned=0)
    return sales


def initial():
    tiles = ['.'] * (WIDTH * HEIGHT)
    tiles[28] = 'B'
    for index, tile in FIXED.items():
        tiles[index] = tile
    state = dict(storage_base=10, coins=0, half_unit=0, tiles=''.join(tiles),
                cells={str(i): building(t) for i, t in enumerate(tiles) if t != '.'})
    for key, cell in state['cells'].items():
        cell['uid'] = int(key)+1
    state.update(tech=[], gold=0, power=[state['cells']['16']['uid']], serial=WIDTH*HEIGHT)
    return state


def capacity(cell):
    return econ.CHEST_CAPACITIES[cell['level']]


def chest_material(cell):
    # Older saves can contain both ores. Preserve them until the chest is emptied.
    if 'material' in cell:
        return cell['material']
    if cell['coal'] and cell['iron']:
        return 'mixed'
    return 'coal' if cell['coal'] else 'iron' if cell['iron'] else ''


def chest_totals(cell):
    count = payout = 0
    for name in econ.PRICES:
        amount = cell.get(name, 0)
        count += amount
        payout += amount * econ.overflow_price(name)
    return count, payout


def lab_stock(lab):
    return [item for item in econ.PRICES if lab.get(item, 0)]


def lab_chests(stock, pos):
    adjacent = []
    for d in range(4):
        index = neighbor(pos, d)
        if index >= 0 and stock['tiles'][index] == 'B' and not chest_conflict(stock['tiles'], index):
            adjacent.append(stock['cells'][str(index)])
    return adjacent


def draw_from_chests(chests, item, requested):
    remaining = requested
    for chest in chests:
        amount = min(remaining, chest.get(item, 0))
        if amount:
            # Draining a chest never releases its material lock.
            chest['material'] = item
            chest[item] -= amount
            remaining -= amount
        if not remaining:
            break
    return requested - remaining


def refill_lab(lab, chests, inputs, target):
    # Round each item's finish line up to the next whole cm. Deriving the
    # amounts from total progress also works after a pause, reload or switch.
    progress = lab['progress']
    limit = econ.FORGE_CAPACITIES[lab['level']]
    boundary = target
    for item, total in inputs.items():
        used = progress * total // target
        held = lab.get(item, 0)
        if not held and len(lab_stock(lab)) >= 2:
            boundary = 0
            continue
        take = min(limit, total - used) - held
        if take > 0 and chests:
            held += draw_from_chests(chests, item, take)
            lab[item] = held
        if not held:
            boundary = 0
        else:
            boundary = min(boundary, ((used + 1) * target + total - 1) // total)
    return boundary


def processor_loaded(cell):
    return all(cell.get(k, 0) >= n for k, n in econ.RECIPES[cell['recipe']].items())


BUILDINGS = {'B': 'chest', '$': 'shop', 'F': 'forge', 'R': 'research_center',
             'T': 'steel_furnace', 'A': 'assembly_machine'}


def cost(tile):
    return econ.BUILD_COSTS[BUILDINGS.get(tile, 'belt')]


def upgrades(tile):
    if tile == 'B':
        return econ.CHEST_UPGRADES
    if tile == 'R' or tile in econ.MACHINES:
        return econ.FORGE_UPGRADES
    if tile in '$X':
        return ()
    return econ.BELT_UPGRADES if tile in DIRECTIONS else econ.MINE_UPGRADES


def upgrade_price(tile, cell):
    if cell.get('locked'):
        return None
    prices = upgrades(tile)
    level = cell.get('level', 0)
    return prices[level] if level < len(prices) else None


def refund(tile, cell):
    # Legacy splitters were enabled on ordinary belts at no extra cost.
    base = econ.BUILD_COSTS['splitter'] if cell.get('paid_splitter') else cost(tile)
    value = base + sum(upgrades(tile)[:cell.get('level', 0)])
    if tile in 'FA':
        value += sum(econ.MINE_UPGRADES[:cell.get('efficiency', 0)])
    return value * econ.REFUND_PERCENT // 100


def validate(s):
    walk = s.get('walk', {})
    if type(walk) != dict or any(type(n) != int or n < 0 for n in walk.values()):
        raise ValueError('Bad walk counters')
    if s.get('half_unit', 0) not in (0, 1):
        raise ValueError('Bad fractional balance')
    tiles, cells = s['tiles'], s['cells']
    if type(s['coins']) != int or s['coins'] < 0 or type(tiles) != str or len(tiles) != WIDTH * HEIGHT:
        raise ValueError('Bad factory')
    if type(cells) != dict or len(cells) != len(tiles) - tiles.count('.'):
        raise ValueError('Bad cell count')
    if (type(s['gold']) != int or not 0 <= s['gold'] <= econ.GOLD_GOAL or
            len(set(s['tech'])) != len(s['tech']) or any(k not in econ.RESEARCH for k in s['tech']) or
            tiles.count('U') > 1 or tiles.count('R') > 1):
        raise ValueError('Bad progression')
    ids = set()
    for i, tile in enumerate(tiles):
        if tile not in FIXED.get(i, '.ESWN$BFRTA'):
            raise ValueError('Bad tile')
        if tile == '.':
            continue
        cell = cells[str(i)]
        uid = cell['uid']
        if type(uid) != int or not 0 < uid <= s['serial'] or uid in ids:
            raise ValueError('Bad placement')
        ids.add(uid)
        for k in building(tile):
            if k in ('recipe', 'project'):
                continue
            if k == 'cargo':
                if cell[k] and cell[k] not in econ.PRICES:
                    raise ValueError('Bad cargo')
            elif type(cell[k]) != int or cell[k] < 0:
                raise ValueError('Bad counter')
        if tile == 'B':
            cursor = cell.get('next_output', 0)
            if type(cursor) != int or not 0 <= cursor < 4:
                raise ValueError('Bad chest output')
            material = chest_material(cell)
            count, _ = chest_totals(cell)
            if material != 'mixed' and count != cell.get(material, 0):
                raise ValueError('Mixed inventory')
            # A downsized chest may retain its old contents but cannot take more.
            retained = cell.get('legacy_count', 0)
            if type(retained) != int or not 0 <= retained <= 100:
                raise ValueError('Bad retained chest stock')
            if cell['level'] >= len(econ.CHEST_CAPACITIES) or count > max(capacity(cell), retained):
                raise ValueError('Bad chest')
        elif tile == 'R':
            if cell['level'] >= len(econ.FORGE_CAPACITIES):
                raise ValueError('Bad lab level')
            if type(cell.get('sell_overflow', True)) != bool:
                raise ValueError('Bad lab overflow setting')
            name = cell['project']
            if (not name and cell['progress']) or (name and (
                    name not in econ.RESEARCH or name in s['tech'] or
                    cell['progress'] >= econ.RESEARCH[name]['distance']*100)):
                raise ValueError('Bad project')
        elif tile in econ.MACHINES:
            speed = cell.get('efficiency', 0)
            if type(speed) != int or not 0 <= speed < len(econ.MINE_SPEEDS):
                raise ValueError('Bad efficiency')
            if cell['recipe'] not in econ.MACHINES[tile]:
                raise ValueError('Bad recipe')
            if (cell['level'] > len(upgrades(tile)) or
                    cell['ready'] > 1 or cell['progress'] >= econ.FORGE_PERIOD or
                    (cell['progress'] and (cell['ready'] or not processor_loaded(cell)))):
                raise ValueError('Bad processor')
        elif tile not in '$X':
            if tile in DIRECTIONS:
                cursor = cell.get('next_output', 0)
                if type(cursor) != int or not 0 <= cursor < 3 or type(cell.get('splitter', False)) != bool:
                    raise ValueError('Bad splitter')
            period = econ.BELT_PERIOD if tile in DIRECTIONS else econ.MINE_PERIOD
            if cell['level'] > len(upgrades(tile)) or cell['progress'] > period:
                raise ValueError('Bad progress')

        if tile == 'R' or tile in econ.MACHINES:
            for item in econ.PRICES:
                if type(cell.get(item,0)) != int or cell.get(item,0) < 0:
                    raise ValueError('Bad input stock')
    units = power.networks(s, neighbor)
    if len(set(s['power'])) != len(s['power']) or any(u not in units.values() for u in s['power']):
        raise ValueError('Bad assignments')


class Store:
    """Alternate slots so interrupted writes leave the previous generation intact."""
    def __init__(self, prefix):
        self.prefix = prefix
        self.generation = 0

    def read(self, slot):
        with open(self.prefix + str(slot)) as f:
            version, gen, state = json.loads(f.read())
        if type(gen) != int or gen <= 0 or type(state) != dict:
            raise ValueError('invalid record')
        if version != 5:
            raise ValueError('Unknown save')
        # Earlier v5 maps have the two mines reversed. Keep each mine's
        # identity (including its power assignment) and never overwrite a build.
        tiles = state['tiles']
        if tiles[16] == 'U' and tiles[49] == 'C':
            cells = state['cells']
            layout = list(tiles)
            layout[16], layout[49] = 'C', 'U'
            cells['16'], cells['49'] = cells['49'], cells['16']
            if tiles[28] == '.' and tiles[50] == 'B' and cells['50']['uid'] == 51:
                layout[28], layout[50] = 'B', '.'
                cells['28'] = cells.pop('50')
            state['tiles'] = ''.join(layout)
        if 'R' in tiles:
            # Existing version 5 labs have inventory but no storage level.
            state['cells'][str(tiles.index('R'))].setdefault('level', 0)
        # Version 5 saves before the 10-slot tier started at 100.
        if 'storage_base' not in state:
            for pos, cell in state['cells'].items():
                if state['tiles'][int(pos)] in 'BFRTA':
                    cell['level'] += 1
            state['storage_base'] = 10
        validate(state)
        return gen, state

    def load(self):
        best = initial()
        for slot in range(2):
            try:
                gen, state = self.read(slot)
            except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError):
                continue
            if gen > self.generation:
                self.generation, best = gen, state
        return best

    def clear(self):
        # Delete the fallback first so an interrupted reset cannot revive it.
        latest = self.generation % 2
        for slot in (1 - latest, latest):
            try:
                os.remove(self.prefix + str(slot))
            except OSError as err:
                if err.args[0] != 2:  # ENOENT
                    raise
        self.generation = 0

    def save(self, state):
        gen = self.generation + 1
        slot = gen % 2
        with open(self.prefix + str(slot), 'w') as f:
            f.write(json.dumps([5, gen, state]))
            f.flush()
            if hasattr(os, 'fsync'):
                os.fsync(f.fileno())
        if hasattr(os, 'sync') and not hasattr(os, 'fsync'):
            os.sync()
        if self.read(slot) != (gen, state):
            raise OSError('save verification failed')
        self.generation = gen


class Game:
    def __init__(self, store, use_pad_time=False):
        self.use_pad_time = use_pad_time
        self.store = store
        self.stock = store.load()
        self.override = None
        self.stock['power'] = self.stock['power'][:power.capacity(self.stock)]
        self.units = power.networks(self.stock, neighbor)
        self.dirty = False
        self.day = self.midnight = None
        self.signal = self.seen = None
        self.link('scanning')

    def link(self, status):
        self.status = status
        self.idle_since = None
        self.last = self.base = self.step_base = self.time_base = None
        self.production_sample = None
        self.production_remainder = 0
        self.distance_changed = self.distance_delta = None
        self.fields = {}
        self.field_times = {}

    def new_walk(self):
        self.production_sample = None
        self.production_remainder = 0
        self.distance_changed = self.distance_delta = None
        self.idle_since = None
        walk = self.stock.get('walk', {})
        for key in ('session_distance_m', 'session_steps', 'session_elapsed_s'):
            if walk.get(key):
                walk[key] = 0
                self.dirty = True

    @property
    def session(self):
        return self.stock.get('walk', {}).get('session_distance_m', 0)

    @property
    def session_steps(self):
        return self.stock.get('walk', {}).get('session_steps', 0)

    def sync_day(self, day, midnight):
        # A browser supplies the local calendar after boot. Keep pre-sync
        # activity separate until we know which day it belongs to.
        if self.day is not None and day < self.day:
            return
        self.midnight = midnight
        if day == self.day:
            return
        walk = self.stock.setdefault('walk', {})
        self.day = day
        previous = walk.get('day')
        if previous == day and not any(k.startswith('pending_') for k in walk):
            return
        keys = ('distance_m', 'elapsed_s', 'steps')
        if previous != day:
            # Only a day with credited activity replaces the comparison.
            # Shift all three totals together, including any zero values.
            if previous is not None and any(walk.get('today_' + k, 0) for k in keys):
                walk['previous_day'] = previous
                for key in keys:
                    walk['previous_' + key] = walk.get('today_' + key, 0)
            for key in keys:
                walk['today_' + key] = 0
        for key in keys:
            walk['today_' + key] = walk.get('today_' + key, 0) + walk.pop('pending_' + key, 0)
        walk['day'] = day
        self.dirty = True

    def check_midnight(self, now):
        if self.midnight is not None and now >= self.midnight:
            days = 1 + (now - self.midnight) // 86400000
            self.sync_day(self.day + days, self.midnight + days * 86400000)

    def credit_walk(self, key, delta):
        # Persist deltas only. Raw pad baselines belong to the current link.
        walk = self.stock.setdefault('walk', {})
        for prefix in ('session_', 'lifetime_'):
            field = prefix + key
            if delta > 0 or field not in walk:
                walk[field] = walk.get(field, 0) + max(0, delta)
        if delta > 0:
            field = ('pending_' if self.day is None else 'today_') + key
            walk[field] = walk.get(field, 0) + delta
            self.dirty = True

    def boost(self):
        return max(0, min(90, round(self.fields.get('incline', 0) * 10)))

    def commit(self, updated):
        if updated['coins'] < 0:
            raise ValueError('Insufficient funds')
        self.store.save(updated)
        layout_changed = self.stock['tiles'] != updated['tiles']
        if layout_changed:
            self.units = power.networks(updated, neighbor)
        # Give layout, supply and power edits a fresh grace period.
        if (layout_changed or self.stock['power'] != updated['power'] or
                self.stock['cells'] != updated['cells']):
            self.idle_since = None
        self.stock = updated
        self.dirty = False

    def edit(self):
        updated = self.stock.copy()
        updated['cells'] = self.stock['cells'].copy()
        return updated

    def build(self, pos, tile, previous, splitter=False):
        tiles = self.stock['tiles']
        if type(pos) != int or not 0 <= pos < len(tiles) or tiles[pos] in 'CIUX':
            raise ValueError('Mines and the warehouse are fixed')
        if type(tile) != str or len(tile) != 1 or tile not in '.ESWN$BFRTA':
            raise ValueError('Unknown building')
        if type(splitter) != bool or (splitter and (tile not in DIRECTIONS or previous != '.')):
            raise ValueError('Place a splitter on an empty square')
        if splitter and 'splitter' not in self.stock['tech']:
            raise ValueError('Research belt splitter first')
        if tiles[pos] == tile:
            return
        if tiles[pos] != previous:
            raise ValueError('Map changed, try again')
        if tile in DIRECTIONS and neighbor(pos, DIRECTIONS.index(tile)) < 0:
            raise ValueError('Belt points off the map')
        if tile == 'R' and 'R' in tiles:
            raise ValueError('One research center per factory')
        if tile == 'T' and 'steelmaking' not in self.stock['tech']:
            raise ValueError('Research steelmaking first')
        rotating = previous in DIRECTIONS and tile in DIRECTIONS
        if previous != '.' and tile != '.' and not rotating:
            raise ValueError('Dismantle this building first')
        updated = self.edit()
        updated['tiles'] = tiles[:pos] + tile + tiles[pos+1:]
        check_chest_placement(updated['tiles'], pos)
        if tile == '.':
            removed = updated['cells'].pop(str(pos))
            updated['coins'] += refund(previous, removed)
        elif not rotating:
            updated['coins'] -= econ.BUILD_COSTS['splitter'] if splitter else cost(tile)
            updated['serial'] += 1
            updated['cells'][str(pos)] = building(tile)
            updated['cells'][str(pos)]['uid'] = updated['serial']
            if splitter:
                updated['cells'][str(pos)].update(splitter=True, paid_splitter=True)
        power.reconcile(self.stock, updated, neighbor)
        if tile != '.':
            # A pending sale cannot pay for the building that triggers it.
            if updated['coins'] < 0:
                raise ValueError('Insufficient funds')
            self.finish_placement(updated)
        self.commit(updated)

    def finish_placement(self, updated):
        # Stage transfers with placement so a failed save leaves cargo intact.
        for key, cell in updated['cells'].items():
            updated['cells'][key] = cell.copy()
        self.clear_outputs(updated, self.belt_connections(updated), self.processor_connections(updated))

    def move(self, pos, dest, tile):
        tiles = self.stock['tiles']
        if any(type(i) != int or not 0 <= i < len(tiles) for i in (pos, dest)):
            raise ValueError('Select squares on the map')
        if tiles[pos] in 'CIUX' or tiles[dest] in 'CIUX':
            raise ValueError('Mines and the warehouse are fixed')
        if tiles[pos] != tile or tile == '.':
            raise ValueError('Select the building again')
        if tiles[dest] != '.':
            raise ValueError('Choose an empty square')
        if tile in DIRECTIONS and neighbor(dest, DIRECTIONS.index(tile)) < 0:
            raise ValueError('Belt points off the map')
        updated = self.edit()
        layout = list(tiles)
        layout[pos], layout[dest] = '.', tile
        updated['tiles'] = ''.join(layout)
        check_chest_placement(updated['tiles'], dest)
        cells = updated['cells']
        moved = cells.pop(str(pos))
        if tile in DIRECTIONS:
            moved = moved.copy()
            moved.update(cargo='', progress=0)
        cells[str(dest)] = moved
        power.reconcile(self.stock, updated, neighbor)
        self.finish_placement(updated)
        self.commit(updated)

    def buy(self, pos, tile, level, locked=False):
        if type(pos) != int or not 0 <= pos < WIDTH * HEIGHT or self.stock['tiles'][pos] != tile or tile == '.':
            raise ValueError('Select a building')
        updated = self.edit()
        cell = updated['cells'][str(pos)].copy()
        if level != cell.get('level') or bool(locked) != bool(cell.get('locked')):
            return  # Repeat request for a completed purchase.
        requirement = power.gate(tile, cell)
        if requirement and requirement not in updated['tech']:
            raise ValueError('Research '+econ.RESEARCH[requirement]['name']+' first')
        price = upgrade_price(tile, cell)
        if price is None:
            raise ValueError('No upgrade available')
        updated['coins'] -= price
        cell['level'] += 1
        cell.pop('legacy_count', None)
        updated['cells'][str(pos)] = cell
        self.commit(updated)

    def buy_efficiency(self, pos, uid, level):
        if type(pos) != int or not 0 <= pos < len(self.stock['tiles']):
            raise ValueError('Select a machine')
        tile = self.stock['tiles'][pos]
        if tile not in 'FA':
            raise ValueError('Select a forge or factory')
        updated = self.edit()
        cell = updated['cells'][str(pos)].copy()
        if cell['uid'] != uid or level != cell.get('efficiency', 0):
            return
        if type(level) != int or level >= len(econ.MINE_UPGRADES):
            raise ValueError('No efficiency upgrade available')
        requirement = econ.efficiency_gate(tile, level)
        if requirement and requirement not in updated['tech']:
            raise ValueError('Research '+econ.RESEARCH[requirement]['name']+' first')
        updated['coins'] -= econ.MINE_UPGRADES[level]
        cell['efficiency'] = level+1
        updated['cells'][str(pos)] = cell
        self.commit(updated)

    def empty_chest(self, pos, serial, item=None, amount=None, uid=None):
        tile = 'B' if item is None else 'R'
        if type(pos) != int or not 0 <= pos < WIDTH * HEIGHT or self.stock['tiles'][pos] != tile:
            raise ValueError('Select the storage again')
        if type(serial) != int or serial != self.stock.get('empty_serial', 0):
            raise ValueError('Inventory changed. Check the current contents.')
        updated = self.edit()
        for key, original in self.stock['cells'].items():
            updated['cells'][key] = original.copy()
        cell = updated['cells'][str(pos)]
        if tile == 'R':
            if type(item) != str or item not in lab_stock(cell):
                raise ValueError('Select a stored lab material')
            if amount != cell[item] or uid != cell['uid']:
                raise ValueError('Lab stock changed. Check the current quantity.')
            count = cell[item]
            payout = count * econ.overflow_price(item)
            cell[item] = 0
        else:
            if not chest_material(cell):
                return
            count, payout = chest_totals(cell)
            for name in econ.PRICES:
                if name in cell:
                    cell[name] = 0
            cell['material'] = ''
        cell['sold'] += count
        cell['earned'] += payout
        updated['coins'] += payout
        updated['empty_serial'] = serial + 1
        # A waiting item belongs to the next load, never to the sale above.
        self.clear_outputs(updated, self.belt_connections(updated), self.processor_connections(updated))
        self.commit(updated)

    def add_funds(self, units):
        if type(units) != int or units not in (100, 1000, 100000, 1000000):
            raise ValueError('Unknown debug amount')
        updated = self.stock.copy()
        updated['coins'] += units
        self.commit(updated)

    def reset_inventory(self):
        self.store.clear()
        self.stock = initial()
        self.day = self.midnight = None
        self.units = power.networks(self.stock, neighbor)
        self.override = None
        self.dirty = False
        # Keep the BLE connection and baselines to avoid re-crediting old steps.
        self.new_walk()

    def slots(self):
        return self.override or power.capacity(self.stock)

    def set_slots(self, count):
        if count is not None and (type(count) != int or count < 1):
            raise ValueError('Use a positive number of slots')
        limit = count or power.capacity(self.stock)
        if len(self.stock['power']) > limit:
            updated = self.edit()
            updated['power'] = updated['power'][:limit]
            self.commit(updated)
        self.override = count

    def assign(self, uid, on, replace=None):
        if type(uid) != int or type(on) != bool or uid not in self.units.values():
            raise ValueError('Select a current power unit')
        active = self.stock['power'][:]
        if on == (uid in active):
            return
        if on:
            if any(self.stock['cells'][str(i)].get('locked')
                   for i, group in self.units.items() if group == uid):
                raise ValueError('Research this mine first')
            if len(active) >= self.slots():
                if self.slots() == 1 and replace is None:
                    replace = active[0]
                if type(replace) != int or replace not in active:
                    raise ValueError('Choose a powered unit to release')
                active.remove(replace)
            active.append(uid)
        else:
            active.remove(uid)
        updated = self.edit()
        updated['power'] = active
        self.commit(updated)

    def configure(self, pos, uid, choice):
        if type(pos) != int or type(uid) != int or type(choice) != str:
            raise ValueError('Select a building and project')
        updated = self.edit()
        cell = updated['cells'].get(str(pos))
        if not cell or cell['uid'] != uid:
            raise ValueError('Select the building again')
        cell = cell.copy()
        tile = updated['tiles'][pos]
        if tile == 'R' and choice in ('overflow_on', 'overflow_off'):
            cell['sell_overflow'] = choice == 'overflow_on'
        elif tile == 'R':
            if choice and (choice not in econ.RESEARCH or choice in updated['tech'] or
                           any(k not in updated['tech'] for k in econ.RESEARCH[choice]['requires'])):
                raise ValueError('Research prerequisites first')
            if choice == cell['project']:
                return
            if cell['project']:
                cell['work_'+cell['project']] = cell['progress']
                cell['fraction_'+cell['project']] = cell.get('fraction',0)
            cell.update(project=choice, progress=cell.pop('work_'+choice,0),
                        fraction=cell.pop('fraction_'+choice,0))
        elif choice in econ.MACHINES.get(tile, ()):
            if choice in econ.RECIPE_TECH and econ.RECIPE_TECH[choice] not in updated['tech']:
                raise ValueError('Research the recipe first')
            if cell['progress'] or cell['ready']:
                raise ValueError('Finish the current batch and clear its output first')
            cell['recipe'] = choice
        else:
            raise ValueError('Unknown recipe')
        updated['cells'][str(pos)] = cell
        self.commit(updated)

    def buy_gold(self, count, previous):
        if type(count) != int or count <= 0 or type(previous) != int or previous != self.stock['gold']:
            raise ValueError('Check the current warehouse balance')
        updated = self.edit()
        updated['gold'] += count
        if updated['gold'] > econ.GOLD_GOAL:
            raise ValueError('Warehouse capacity exceeded')
        updated['coins'] -= count * econ.GOLD_PRICE
        self.commit(updated)

    def powered(self, stock, pos, units=None):
        if units is None:
            units = self.units
        return units.get(pos) in stock['power']

    def mine_output(self, pos):
        tiles = self.stock['tiles']
        belt = None
        for d in range(4):
            dest = neighbor(pos, d)
            if dest < 0:
                continue
            if tiles[dest] == 'B' and not chest_conflict(tiles, dest):
                return self.stock['cells'][str(dest)]
            if tiles[dest] == DIRECTIONS[d] and belt is None and self.powered(self.stock, dest):
                belt = self.stock['cells'][str(dest)]
        return belt

    def deliver(self, stock, dest, resource):
        if dest is None:
            return False
        if 'cargo' in dest:
            if dest['cargo']:
                return False
            dest['cargo'] = resource
            return True
        price = econ.PRICES[resource]
        if 'project' in dest or 'bars' in dest:
            if 'project' in dest:
                if not dest.get(resource, 0) and len(lab_stock(dest)) >= 2:
                    return False
            elif resource not in econ.RECIPES[dest['recipe']]:
                return False
            limit = econ.FORGE_CAPACITIES[dest['level']]
            if dest.get(resource, 0) < limit:
                dest[resource] = dest.get(resource, 0) + 1
                return True
            if 'project' in dest and not dest.get('sell_overflow', True):
                return False  # Keep the item on the belt until this input has room.
            price = econ.overflow_price(resource)
        elif 'coal' in dest:
            if chest_material(dest) not in ('', resource):
                return False
            dest['material'] = resource
            if dest.get(resource, 0) < capacity(dest):
                dest[resource] = dest.get(resource, 0) + 1
                return True
            price = econ.overflow_price(resource)
            dest['overflow_earned'] += price
        dest['sold'] += 1
        dest['earned'] += price
        stock['coins'] += price
        return True

    def belt_connections(self, stock, outputs=None):
        tiles, cells = stock['tiles'], stock['cells']
        units = self.units if stock is self.stock else power.networks(stock, neighbor)
        belts = []
        for i, tile in enumerate(tiles):
            if tile not in DIRECTIONS or not self.powered(stock, i, units):
                continue
            d = DIRECTIONS.index(tile)
            start = neighbor(i, (d+2)%4)
            dest = [cells[str(end)] for end in power.belt_exits(tiles, cells, i, neighbor)
                    if end >= 0 and tiles[end] not in '.CIUX']
            belt = cells[str(i)]
            if outputs is not None and start >= 0 and tiles[start] == 'B':
                if start not in outputs:
                    outputs[start] = (cells[str(start)], [None] * 4)
                outputs[start][1][d] = belt
            belts.append((belt, dest))
        return belts

    def processor_connections(self, stock):
        tiles, cells = stock['tiles'], stock['cells']
        units = self.units if stock is self.stock else power.networks(stock, neighbor)
        processors = []
        for i, tile in enumerate(tiles):
            if tile not in econ.MACHINES or not self.powered(stock, i, units):
                continue
            chests, belts = [], []
            for d in range(4):
                j = neighbor(i, d)
                if j < 0:
                    continue
                if tiles[j] == 'B' and not chest_conflict(tiles, j):
                    chests.append(cells[str(j)])
                elif tiles[j] == DIRECTIONS[d] and self.powered(stock, j, units):
                    belts.append(cells[str(j)])
            processors.append((cells[str(i)], chests + belts))
        return processors

    def machines(self):
        mines = []
        for i, tile in enumerate(self.stock['tiles']):
            if tile not in RESOURCES or not self.powered(self.stock, i):
                continue
            cell = self.stock['cells'][str(i)]
            dest = self.mine_output(i)
            if dest and not cell['locked']:
                mines.append((cell, dest, RESOURCES[tile]))
        outputs = {}
        belts = self.belt_connections(self.stock, outputs)
        return mines, belts, self.processor_connections(self.stock), outputs

    def clear_outputs(self, stock, belts, processors):
        # Finish the current batch before accepting new deliveries.
        for cell, _ in processors:
            if cell['progress'] == econ.FORGE_PERIOD:
                for k, n in econ.RECIPES[cell['recipe']].items():
                    cell[k] -= n
                cell.update(progress=0, ready=1, bars=cell['bars']+1)
        # Only finished cargo moves. An incoming item starts at zero progress.
        changed = True
        while changed:
            changed = False
            for cell, exits in belts:
                if cell['progress'] != econ.BELT_PERIOD:
                    continue
                for offset in range(len(exits)):
                    index = (cell.get('next_output', 0) + offset) % len(exits)
                    if self.deliver(stock, exits[index], cell['cargo']):
                        if cell.get('splitter'):
                            cell['next_output'] = (index + 1) % len(exits)
                        cell.update(progress=0, cargo='', delivered=cell['delivered']+1)
                        changed = True
                        break

            for cell, outputs in processors:
                if cell['ready']:
                    for dest in outputs:
                        if self.deliver(stock, dest, cell['recipe']):
                            cell['ready'] = 0
                            break

    def transfer(self, mines, belts, processors, outputs):
        self.clear_outputs(self.stock, belts, processors)
        for cell, dest, resource in mines:
            if cell['progress'] == econ.MINE_PERIOD and self.deliver(self.stock, dest, resource):
                cell.update(progress=0, depth=cell['depth']+1)
        # Clockwise from the last successful pull, independent of map scan
        # order. Keep the cursor when empty, blocked, moved or disconnected.
        for source, exits in outputs.values():
            first = source.get('next_output', 0)
            for offset in range(4):
                direction = (first + offset) % 4
                belt = exits[direction]
                if belt is None or belt['cargo']:
                    continue
                resource = chest_material(source)
                if resource == 'mixed':
                    resource = 'coal' if source['coal'] else 'iron'
                elif resource:
                    source['material'] = resource
                if not resource or not source.get(resource, 0):
                    break
                source[resource] -= 1
                belt['cargo'] = resource
                source['next_output'] = (direction + 1) % 4

    def advance(self, distance):
        # Each belt holds one real item. Split at completion boundaries to
        # give batched FTMS packets the same result as individual readings.
        mines, belts, processors, outputs = self.machines()
        self.transfer(mines, belts, processors, outputs)
        # 24 ticks per cm make even the fastest tier's cycle exact.
        # Work is in 1/48 cm units so a 1.5x mine never loses a fraction.
        clocks = [(c, econ.MINE_PERIOD, int(2 * econ.MINE_SPEEDS[c['level']]))
                  for c, _, _ in mines]
        clocks.extend((c, econ.BELT_PERIOD, 2 * econ.BELT_SPEEDS[c['level']])
                      for c, _ in belts)
        clocks.extend((c, econ.FORGE_PERIOD, int(2 * econ.MINE_SPEEDS[c.get('efficiency', 0)]))
                      for c, _ in processors)
        tiles = self.stock['tiles']
        lab = None
        if 'R' in tiles and self.powered(self.stock, tiles.index('R')):
            lab = self.stock['cells'][str(tiles.index('R'))]
            if lab['project']:
                project = econ.RESEARCH[lab['project']]
                chests = lab_chests(self.stock, tiles.index('R'))
                target = project['distance'] * 100
                boundary = refill_lab(lab, chests, project['inputs'], target)
                clocks.append((lab, target, 2))
        progressed = False
        ticks = distance * 24
        while ticks:
            step = ticks
            running = []
            for cell, period, speed in clocks:
                if cell is lab:
                    if not lab['project'] or not boundary:
                        continue
                    period = boundary
                if 'bars' in cell and (cell['ready'] or not processor_loaded(cell)):
                    continue
                left = (period - cell['progress']) * 48 - cell.get('fraction', 0)
                if left <= 0 or ('cargo' in cell and not cell['cargo']):
                    continue
                step = min(step, (left + speed - 1) // speed)
                running.append((cell, period, speed))
            # Even a fraction of a production cycle counts as useful walking.
            if running:
                progressed = True
            for cell, period, speed in running:
                work = cell.get('fraction', 0) + step * speed
                whole, fraction = divmod(work, 48)
                before = cell['progress']
                cell['progress'] = min(period, before + whole)
                if cell is lab and cell['progress'] == period:
                    # Charge only the ingredients whose thresholds were crossed.
                    for item, total in project['inputs'].items():
                        lab[item] -= period * total // target - before * total // target
                cell['fraction'] = fraction if cell['progress'] < period else 0
            ticks -= step
            if lab and lab['project'] and lab['progress'] == target:
                name = lab['project']
                self.stock['tech'].append(name)
                lab.update(project='', progress=0)
                if name in ('iron_mining','copper_mining'):
                    symbol = 'I' if name == 'iron_mining' else 'U'
                    if symbol in tiles:
                        self.stock['cells'][str(tiles.index(symbol))]['locked'] = 0
            self.transfer(mines, belts, processors, outputs)
            if lab and lab['project']:
                boundary = refill_lab(lab, chests, project['inputs'], target)
        return progressed

    def timed_work(self, data, now):
        # Only integrate adjacent fresh measurements from the treadmill.
        # A repeated timestamp never earns work, even if distance jumps.
        seconds = data.get('elapsed_s')
        speed = data.get('speed_kmh')
        if self.status != 'connected' or speed == 0:
            self.production_sample = None
            return 0
        if seconds is None or speed is None:
            return 0
        previous = self.production_sample
        self.production_sample = (seconds, now)
        if previous is None or now - previous[1] >= RULES['stale_ms']:
            return 0
        dt = seconds - previous[0]
        if dt <= 0 or dt * 1000 >= RULES['stale_ms']:
            return 0
        # Hundredths of km/h × seconds / 3.6 gives cm. Carry fractional
        # boosted cm so rounding cannot accumulate over a long walk.
        work = round(speed * 100) * dt * (100 + self.boost())
        cm, self.production_remainder = divmod(work + self.production_remainder, 360)
        return cm

    def receive(self, packet, now):
        self.check_midnight(now)
        data = decode(packet)
        for key in ('speed_kmh', 'incline'):
            if key in data:
                self.field_times[key] = now
        self.fields.update(data)
        walking = self.status == 'connected' and self.fields.get('speed_kmh', 0) > 0
        if not walking or self.last is None or now - self.last >= RULES['stale_ms']:
            self.idle_since = None
        self.last = now
        delta = 0
        if 'distance_m' in data:
            distance = data['distance_m']
            if self.base is not None:
                delta = distance - self.base
            self.base = distance
            self.credit_walk('distance_m', delta)
            if delta < 0:
                self.new_walk()
                self.step_base = self.time_base = None
        if 'elapsed_s' in data:
            seconds = data['elapsed_s']
            self.credit_walk('elapsed_s', seconds - self.time_base if self.time_base is not None else 0)
            self.time_base = seconds
        # The counter changes even while the reported distance stays flat.
        if 'steps' in data:
            steps = data['steps']
            self.credit_walk('steps', steps - self.step_base if self.step_base is not None else 0)
            self.step_base = steps
        if delta > 0:
            self.distance_changed, self.distance_delta = now, delta
        work = self.timed_work(data, now) if self.use_pad_time else delta * (100 + self.boost())
        if work <= 0:
            return
        if self.advance(work):
            self.idle_since = None
        elif walking and self.idle_since is None:
            self.idle_since = now
        self.dirty = True

    def checkpoint(self):
        if self.dirty:
            self.store.save(self.stock)
            self.dirty = False

    def snapshot(self, now):
        self.check_midnight(now)
        stale = self.last is None or now - self.last >= RULES['stale_ms']
        pad = self.fields.copy()
        pad.update(self.stock.get('walk', {}))
        pad.update(status=self.status, stale=stale, session_distance_m=self.session,
                   use_pad_time=self.use_pad_time,
                   packet_age_ms=None if self.last is None else now-self.last,
                   distance_delta_m=self.distance_delta,
                   distance_age_ms=None if self.distance_changed is None else now-self.distance_changed,
                   rssi=self.signal, signal_age_s=None if self.seen is None else (now-self.seen)//1000)
        if stale:
            pad['speed_kmh'] = 0
        pad.setdefault('session_elapsed_s', None)
        pad.setdefault('session_steps', None)
        stock = self.stock.copy()
        stock.pop('walk', None)
        stock['stalled'] = (not stale and self.status == 'connected' and
                            pad.get('speed_kmh', 0) > 0 and self.idle_since is not None and
                            now - self.idle_since >= RULES['stall_ms'])
        stock['cells'] = {}
        for key, original in self.stock['cells'].items():
            tile = stock['tiles'][int(key)]
            cell = original.copy()
            unit = self.units.get(int(key))
            if unit is not None:
                cell.update(unit=unit, powered=unit in stock['power'])
            requirement = power.gate(tile, cell)
            if requirement and requirement not in stock['tech']:
                cell['requires'] = requirement
            cell['price'] = upgrade_price(tile, cell)
            if tile not in 'CIUX':
                cell['refund'] = refund(tile, cell)
            if tile == 'B':
                if chest_conflict(stock['tiles'], int(key)):
                    cell['conflict'] = True
                cell['capacity'] = capacity(cell)
                cell['material'] = chest_material(cell)
                cell['count'], cell['payout'] = chest_totals(cell)
                if cell['price'] is not None:
                    cell['next_capacity'] = econ.CHEST_CAPACITIES[cell['level']+1]
            elif tile == 'R' or tile in econ.MACHINES:
                if tile == 'R':
                    cell['target'] = econ.RESEARCH[cell['project']]['distance']*100 if cell['project'] else 0
                    cell['stocked'] = lab_stock(cell)
                    nearby = {}
                    for chest in lab_chests(self.stock, int(key)):
                        for item in econ.PRICES:
                            if chest.get(item, 0):
                                nearby[item] = nearby.get(item, 0) + chest[item]
                    cell['nearby'] = nearby
                else:
                    if tile in 'FA':
                        level = cell.get('efficiency', 0)
                        cell['efficiency'] = level
                        if level < len(econ.MINE_UPGRADES):
                            cell['speed_price'] = econ.MINE_UPGRADES[level]
                            gate = econ.efficiency_gate(tile, level)
                            if gate and gate not in stock['tech']:
                                cell['speed_requires'] = gate
                    cell['loaded'] = processor_loaded(cell)
                    cell['target'] = econ.FORGE_PERIOD
                cell['capacity'] = econ.FORGE_CAPACITIES[cell['level']]
                if cell['price'] is not None:
                    cell['next_capacity'] = econ.FORGE_CAPACITIES[cell['level']+1]
            elif tile not in '$X':
                cell['target'] = econ.BELT_PERIOD if tile in DIRECTIONS else econ.MINE_PERIOD
                if tile in RESOURCES:
                    cell['active'] = cell['powered'] and not cell['locked'] and self.mine_output(int(key)) is not None
            stock['cells'][key] = cell
        stock.update(slots=self.slots(), override=self.override, empty_serial=stock.get('empty_serial', 0), boost=self.boost(), belt=econ.BUILD_COSTS['belt'],
                     chest=econ.BUILD_COSTS['chest'], shop=econ.BUILD_COSTS['shop'],
                     forge=econ.BUILD_COSTS['forge'], prices=econ.PRICES, materials=econ.MATERIALS,
                     overflow_prices={k: econ.overflow_price(k) for k in econ.PRICES},
                     mine_speeds=econ.MINE_SPEEDS, belt_speeds=econ.BELT_SPEEDS,
                     overflow_percent=econ.OVERFLOW_PERCENT, refund_percent=econ.REFUND_PERCENT)
        return dict(pad=pad, factory=stock)
