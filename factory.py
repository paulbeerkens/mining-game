"""Shared CPython/MicroPython rules. All times are monotonic milliseconds."""
import binascii
import json
import os

import economy as econ

RULES = dict(stale_ms=5000, checkpoint_ms=60000)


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
DIRECTIONS = 'ESWN'
OFFSETS = (1, WIDTH, -1, -WIDTH)
FIXED = {49: 'C', 21: 'I'}
RESOURCES = {'C': 'coal', 'I': 'iron'}


def neighbor(index, direction):
    other = index + OFFSETS[direction]
    if 0 <= other < WIDTH * HEIGHT and abs(index % WIDTH - other % WIDTH) <= 1:
        return other
    return -1


def building(tile):
    if tile in RESOURCES:
        return dict(level=0, progress=0, depth=0, locked=int(tile == 'I'))
    if tile in DIRECTIONS:
        return dict(level=0, progress=0, cargo='', delivered=0)
    sales = dict(sold=0, earned=0)
    if tile == 'F':
        sales.update(level=0, coal=0, iron=0, progress=0, bars=0, ready=0)
    if tile == 'B':
        sales.update(level=0, coal=0, iron=0)
    return sales


def initial():
    tiles = ['.'] * (WIDTH * HEIGHT)
    tiles[50] = 'B'
    for index, tile in FIXED.items():
        tiles[index] = tile
    return dict(coins=0, half_unit=0, tiles=''.join(tiles),
                cells={str(i): building(t) for i, t in enumerate(tiles) if t != '.'})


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


def forge_loaded(cell):
    return all(cell[k] >= n for k, n in econ.RECIPES['iron_bar'].items())


def cost(tile):
    return econ.BUILD_COSTS[{'B': 'chest', '$': 'shop', 'F': 'forge'}.get(tile, 'belt')]


def upgrades(tile):
    if tile == 'B':
        return econ.CHEST_UPGRADES
    if tile == 'F':
        return econ.FORGE_UPGRADES
    if tile == '$':
        return ()
    return econ.BELT_UPGRADES if tile in DIRECTIONS else econ.MINE_UPGRADES


def upgrade_price(tile, cell):
    if cell.get('locked'):
        return econ.RESEARCH['iron_mining'][0]
    prices = upgrades(tile)
    level = cell.get('level', 0)
    return prices[level] if level < len(prices) else None


def refund(tile, cell):
    value = cost(tile) + sum(upgrades(tile)[:cell.get('level', 0)])
    return value * econ.REFUND_PERCENT // 100


def validate(s):
    if s.get('half_unit', 0) not in (0, 1):
        raise ValueError('Bad fractional balance')
    tiles, cells = s['tiles'], s['cells']
    if type(s['coins']) != int or s['coins'] < 0 or type(tiles) != str or len(tiles) != WIDTH * HEIGHT:
        raise ValueError('Bad factory')
    if type(cells) != dict or len(cells) != len(tiles) - tiles.count('.'):
        raise ValueError('Bad cell count')
    for i, tile in enumerate(tiles):
        if tile not in FIXED.get(i, '.ESWN$BF'):
            raise ValueError('Bad tile')
        if tile == '.':
            continue
        cell = cells[str(i)]
        for k in building(tile):
            if k == 'cargo':
                if cell[k] and cell[k] not in econ.PRICES:
                    raise ValueError('Bad cargo')
            elif type(cell[k]) != int or cell[k] < 0:
                raise ValueError('Bad counter')
        if tile == 'B':
            material = chest_material(cell)
            count, _ = chest_totals(cell)
            if material != 'mixed' and count != cell.get(material, 0):
                raise ValueError('Mixed inventory')
            if cell['level'] >= len(econ.CHEST_CAPACITIES) or count > capacity(cell):
                raise ValueError('Bad chest')
        elif tile == 'F':
            # Older unlimited forges retain any excess until it is processed.
            if (cell['level'] >= len(econ.FORGE_CAPACITIES) or
                    cell['ready'] > 1 or cell['progress'] >= econ.FORGE_PERIOD or
                    (cell['progress'] and (cell['ready'] or not forge_loaded(cell)))):
                raise ValueError('Bad forge')
        elif tile != '$':
            period = econ.BELT_PERIOD if tile in DIRECTIONS else econ.MINE_PERIOD
            if cell['level'] > len(upgrades(tile)) or cell['progress'] > period:
                raise ValueError('Bad progress')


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
        if version != 4:
            raise ValueError('Unknown save')
        # Earlier version 4 forges had no storage upgrades or sales counters.
        if isinstance(state, dict) and isinstance(state.get('cells'), dict):
            for cell in state['cells'].values():
                if isinstance(cell, dict) and 'bars' in cell and 'level' not in cell:
                    cell.update(level=0, sold=cell.get('sold', 0), earned=cell.get('earned', 0))
        validate(state)
        return gen, state

    def load(self):
        best = initial()
        for slot in range(2):
            try:
                gen, state = self.read(slot)
            except (OSError, ValueError, TypeError, KeyError):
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
            f.write(json.dumps([4, gen, state]))
            f.flush()
            if hasattr(os, 'fsync'):
                os.fsync(f.fileno())
        if hasattr(os, 'sync') and not hasattr(os, 'fsync'):
            os.sync()
        if self.read(slot) != (gen, state):
            raise OSError('save verification failed')
        self.generation = gen


class Game:
    def __init__(self, store):
        self.store = store
        self.stock = store.load()
        self.dirty = False
        self.new_walk()
        self.signal = self.seen = None
        self.link('scanning')

    def link(self, status):
        self.status = status
        self.last = self.base = self.step_base = None
        self.fields = {}
        self.field_times = {}

    def new_walk(self):
        self.session = self.session_steps = 0

    def boost(self):
        return max(0, min(90, round(self.fields.get('incline', 0) * 10)))

    def commit(self, updated):
        if updated['coins'] < 0:
            raise ValueError('Insufficient funds')
        self.store.save(updated)
        self.stock = updated
        self.dirty = False

    def edit(self):
        updated = self.stock.copy()
        updated['cells'] = self.stock['cells'].copy()
        return updated

    def build(self, pos, tile, previous):
        tiles = self.stock['tiles']
        if type(pos) != int or not 0 <= pos < len(tiles) or pos in FIXED:
            raise ValueError('Mines are fixed')
        if type(tile) != str or len(tile) != 1 or tile not in '.ESWN$BF':
            raise ValueError('Unknown building')
        if tiles[pos] == tile:
            return
        if tiles[pos] != previous:
            raise ValueError('Map changed, try again')
        if tile in DIRECTIONS and neighbor(pos, DIRECTIONS.index(tile)) < 0:
            raise ValueError('Belt points off the map')
        rotating = previous in DIRECTIONS and tile in DIRECTIONS
        if previous != '.' and tile != '.' and not rotating:
            raise ValueError('Dismantle this building first')
        updated = self.edit()
        updated['tiles'] = tiles[:pos] + tile + tiles[pos+1:]
        if tile == '.':
            removed = updated['cells'].pop(str(pos))
            updated['coins'] += refund(previous, removed)
        elif not rotating:
            updated['coins'] -= cost(tile)
            updated['cells'][str(pos)] = building(tile)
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
        self.clear_outputs(updated, self.belt_connections(updated), self.forge_connections(updated))

    def move(self, pos, dest, tile):
        tiles = self.stock['tiles']
        if any(type(i) != int or not 0 <= i < len(tiles) for i in (pos, dest)):
            raise ValueError('Select squares on the map')
        if pos in FIXED or dest in FIXED:
            raise ValueError('Mines are fixed')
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
        cells = updated['cells']
        moved = cells.pop(str(pos))
        if tile in DIRECTIONS:
            moved = moved.copy()
            moved.update(cargo='', progress=0)
        cells[str(dest)] = moved
        self.finish_placement(updated)
        self.commit(updated)

    def buy(self, pos, tile, level, locked=False):
        if type(pos) != int or not 0 <= pos < WIDTH * HEIGHT or self.stock['tiles'][pos] != tile or tile == '.':
            raise ValueError('Select a building')
        updated = self.edit()
        cell = updated['cells'][str(pos)].copy()
        if level != cell.get('level') or bool(locked) != bool(cell.get('locked')):
            return  # Repeat request for a completed purchase.
        price = upgrade_price(tile, cell)
        if price is None:
            raise ValueError('No upgrade available')
        updated['coins'] -= price
        if locked:
            cell['locked'] = 0
        else:
            cell['level'] += 1
        updated['cells'][str(pos)] = cell
        self.commit(updated)

    def empty_chest(self, pos, serial):
        if type(pos) != int or not 0 <= pos < WIDTH * HEIGHT or self.stock['tiles'][pos] != 'B':
            raise ValueError('Select a chest')
        if type(serial) != int or serial != self.stock.get('empty_serial', 0):
            raise ValueError('Chest already emptied. Check the current contents.')
        updated = self.edit()
        for key, original in self.stock['cells'].items():
            updated['cells'][key] = original.copy()
        cell = updated['cells'][str(pos)]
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
        self.clear_outputs(updated, self.belt_connections(updated), self.forge_connections(updated))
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
        self.dirty = False
        # Keep the BLE connection and baselines to avoid re-crediting old steps.
        self.new_walk()

    def mine_output(self, pos):
        tiles = self.stock['tiles']
        belt = None
        for d in range(4):
            dest = neighbor(pos, d)
            if dest < 0:
                continue
            if tiles[dest] == 'B':
                return self.stock['cells'][str(dest)]
            if tiles[dest] == DIRECTIONS[d] and belt is None:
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
        if 'bars' in dest:
            if resource not in econ.RECIPES['iron_bar']:
                return False
            if dest[resource] < econ.FORGE_CAPACITIES[dest['level']]:
                dest[resource] += 1
                return True
            price = econ.overflow_price(resource)
        elif 'coal' in dest:
            if chest_material(dest) not in ('', resource):
                return False
            dest['material'] = resource
            if dest.get(resource, 0) < capacity(dest):
                dest[resource] = dest.get(resource, 0) + 1
                return True
            price = econ.overflow_price(resource)
        dest['sold'] += 1
        dest['earned'] += price
        stock['coins'] += price
        return True

    def belt_connections(self, stock):
        tiles, cells = stock['tiles'], stock['cells']
        belts = []
        for i, tile in enumerate(tiles):
            if tile not in DIRECTIONS:
                continue
            d = DIRECTIONS.index(tile)
            end, start = neighbor(i, d), neighbor(i, (d+2)%4)
            dest = cells.get(str(end)) if end not in FIXED else None
            source = cells[str(start)] if start >= 0 and tiles[start] == 'B' else None
            belts.append((cells[str(i)], dest, source))
        return belts

    def forge_connections(self, stock):
        tiles, cells = stock['tiles'], stock['cells']
        forges = []
        for i, tile in enumerate(tiles):
            if tile != 'F':
                continue
            chests, belts = [], []
            for d in range(4):
                j = neighbor(i, d)
                if j < 0:
                    continue
                if tiles[j] == 'B':
                    chests.append(cells[str(j)])
                elif tiles[j] == DIRECTIONS[d]:
                    belts.append(cells[str(j)])
            forges.append((cells[str(i)], chests + belts))
        return forges

    def machines(self):
        mines = []
        for i, tile in FIXED.items():
            cell = self.stock['cells'][str(i)]
            dest = self.mine_output(i)
            if dest and not cell['locked']:
                mines.append((cell, dest, RESOURCES[tile]))
        return mines, self.belt_connections(self.stock), self.forge_connections(self.stock)

    def clear_outputs(self, stock, belts, forges):
        # Finish the current batch before accepting new deliveries.
        for cell, _ in forges:
            if cell['progress'] == econ.FORGE_PERIOD:
                for k, n in econ.RECIPES['iron_bar'].items():
                    cell[k] -= n
                cell.update(progress=0, ready=1, bars=cell['bars']+1)
        # Only finished cargo moves. An incoming item starts at zero progress.
        changed = True
        while changed:
            changed = False
            for cell, dest, _ in belts:
                if cell['progress'] == econ.BELT_PERIOD and self.deliver(stock, dest, cell['cargo']):
                    cell.update(progress=0, cargo='', delivered=cell['delivered']+1)
                    changed = True

            for cell, outputs in forges:
                if cell['ready']:
                    for dest in outputs:
                        if self.deliver(stock, dest, 'iron_bar'):
                            cell['ready'] = 0
                            break

    def transfer(self, mines, belts, forges):
        self.clear_outputs(self.stock, belts, forges)
        for cell, dest, resource in mines:
            if cell['progress'] == econ.MINE_PERIOD and self.deliver(self.stock, dest, resource):
                cell.update(progress=0, depth=cell['depth']+1)
        for cell, _, source in belts:
            if not source or cell['cargo']:
                continue
            resource = chest_material(source)
            if resource == 'mixed':
                resource = 'coal' if source['coal'] else 'iron'
            if resource and source.get(resource, 0):
                if chest_material(source) != 'mixed':
                    source['material'] = resource
                source[resource] -= 1
                cell['cargo'] = resource

    def advance(self, distance):
        # Each belt holds one real item. Split at completion boundaries to
        # give batched FTMS packets the same result as individual readings.
        mines, belts, forges = self.machines()
        self.transfer(mines, belts, forges)
        # 24 ticks per cm make even the fastest tier's cycle exact.
        # Work is in 1/48 cm units so a 1.5x mine never loses a fraction.
        clocks = [(c, econ.MINE_PERIOD, int(2 * econ.MINE_SPEEDS[c['level']]))
                  for c, _, _ in mines]
        clocks.extend((c, econ.BELT_PERIOD, 2 * econ.BELT_SPEEDS[c['level']])
                      for c, _, _ in belts)
        clocks.extend((c, econ.FORGE_PERIOD, 2) for c, _ in forges)
        ticks = distance * 24
        while ticks:
            step = ticks
            running = []
            for cell, period, speed in clocks:
                if 'bars' in cell and (cell['ready'] or not forge_loaded(cell)):
                    continue
                left = (period - cell['progress']) * 48 - cell.get('fraction', 0)
                if left <= 0 or ('cargo' in cell and not cell['cargo']):
                    continue
                step = min(step, (left + speed - 1) // speed)
                running.append((cell, period, speed))
            for cell, period, speed in running:
                work = cell.get('fraction', 0) + step * speed
                whole, fraction = divmod(work, 48)
                cell['progress'] = min(period, cell['progress'] + whole)
                cell['fraction'] = fraction if cell['progress'] < period else 0
            ticks -= step
            self.transfer(mines, belts, forges)

    def receive(self, packet, now):
        data = decode(packet)
        for key in ('speed_kmh', 'incline'):
            if key in data:
                self.field_times[key] = now
        self.fields.update(data)
        self.last = now
        delta = 0
        if 'distance_m' in data:
            distance = data['distance_m']
            if self.base is not None:
                delta = distance - self.base
            self.base = distance
            if delta < 0:
                self.new_walk()
                self.step_base = None
        # The counter changes even while the reported distance stays flat.
        if 'steps' in data:
            steps = data['steps']
            if self.step_base is not None:
                self.session_steps += max(0, steps - self.step_base)
            self.step_base = steps
        if delta <= 0:
            return
        self.session += delta
        self.advance(delta * (100 + self.boost()))
        self.dirty = True

    def checkpoint(self):
        if self.dirty:
            self.store.save(self.stock)
            self.dirty = False

    def snapshot(self, now):
        stale = self.last is None or now - self.last >= RULES['stale_ms']
        pad = self.fields.copy()
        pad.update(status=self.status, stale=stale, session_distance_m=self.session,
                   session_steps=self.session_steps if self.step_base is not None else None,
                   rssi=self.signal, signal_age_s=None if self.seen is None else (now-self.seen)//1000)
        if stale:
            pad['speed_kmh'] = 0
        stock = self.stock.copy()
        stock['cells'] = {}
        for key, original in self.stock['cells'].items():
            tile = stock['tiles'][int(key)]
            cell = original.copy()
            cell['price'] = upgrade_price(tile, cell)
            if tile not in RESOURCES:
                cell['refund'] = refund(tile, cell)
            if tile == 'B':
                cell['capacity'] = capacity(cell)
                cell['material'] = chest_material(cell)
                cell['count'], cell['payout'] = chest_totals(cell)
                if cell['price'] is not None:
                    cell['next_capacity'] = econ.CHEST_CAPACITIES[cell['level']+1]
            elif tile == 'F':
                cell['target'] = econ.FORGE_PERIOD
                cell['capacity'] = econ.FORGE_CAPACITIES[cell['level']]
                if cell['price'] is not None:
                    cell['next_capacity'] = econ.FORGE_CAPACITIES[cell['level']+1]
            elif tile != '$':
                cell['target'] = econ.BELT_PERIOD if tile in DIRECTIONS else econ.MINE_PERIOD
                if tile in RESOURCES:
                    cell['active'] = not cell['locked'] and self.mine_output(int(key)) is not None
            stock['cells'][key] = cell
        stock.update(empty_serial=stock.get('empty_serial', 0), boost=self.boost(), belt=econ.BUILD_COSTS['belt'],
                     chest=econ.BUILD_COSTS['chest'], shop=econ.BUILD_COSTS['shop'],
                     forge=econ.BUILD_COSTS['forge'], prices=econ.PRICES, materials=econ.MATERIALS,
                     overflow_prices={k: econ.overflow_price(k) for k in econ.PRICES},
                     mine_speeds=econ.MINE_SPEEDS, belt_speeds=econ.BELT_SPEEDS,
                     overflow_percent=econ.OVERFLOW_PERCENT, refund_percent=econ.REFUND_PERCENT)
        return dict(pad=pad, factory=stock)
