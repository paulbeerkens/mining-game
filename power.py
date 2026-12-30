"""Power follows placement identity, independently of tile coordinates."""
import economy as econ

DIRECTIONS = 'ESWN'
POWERED = 'CIUFRTA' + DIRECTIONS


def capacity(stock):
    return 1 + sum(1 for name in stock['tech'] if name.startswith('power'))


def belt_exits(tiles, cells, pos, neighbor):
    direction = DIRECTIONS.index(tiles[pos])
    if not cells[str(pos)].get('splitter'):
        return (neighbor(pos, direction),)
    # Split only onto belts pointing away, never back towards the input.
    exits = []
    for d in (direction, (direction+1)%4, (direction+3)%4):
        end = neighbor(pos, d)
        if end >= 0 and tiles[end] == DIRECTIONS[d]:
            exits.append(end)
    return exits


def networks(stock, neighbor):
    # Undirected components of actual directed deliveries, never side contact.
    tiles, cells = stock['tiles'], stock['cells']
    groups = {}
    for pos, tile in enumerate(tiles):
        if tile in POWERED:
            groups[pos] = [pos]
    for pos, tile in enumerate(tiles):
        if tile not in DIRECTIONS:
            continue
        for end in belt_exits(tiles, cells, pos, neighbor):
            if end < 0 or tiles[end] not in DIRECTIONS or groups[pos] is groups[end]:
                continue
            group = groups[pos]
            for other in groups[end]:
                groups[other] = group
                group.append(other)
    # Use the oldest placement as the network id and badge anchor.
    units = {}
    for pos, group in groups.items():
        if group[0] == pos:
            anchor = min(cells[str(i)]['uid'] for i in group)
            for i in group:
                units[i] = anchor
    return units


def reconcile(old, new, neighbor):
    # Each old assignment follows its oldest surviving member. Several may
    # collapse onto the same anchor. Keep the earliest assignment in that case.
    before, after = networks(old, neighbor), networks(new, neighbor)
    surviving = {new['cells'][str(i)]['uid']: group for i, group in after.items()}
    assigned = []
    for group in old['power']:
        ids = [old['cells'][str(i)]['uid'] for i, unit in before.items() if unit == group]
        remaining = [uid for uid in ids if uid in surviving]
        if remaining:
            unit = surviving[min(remaining)]
            if unit not in assigned:
                assigned.append(unit)
    new['power'] = assigned


def gate(tile, cell):
    level = cell.get('level', 0)
    if tile in 'CIU':
        return econ.efficiency_gate(tile, level)
    if tile in DIRECTIONS and level < len(econ.BELT_UPGRADES):
        return 'belt'+str(level)
    if tile in 'BFRTA' and 0 < level < len(econ.CHEST_UPGRADES):
        return ('chest' if tile == 'B' else 'forge')+str(level-1)
    return ''
