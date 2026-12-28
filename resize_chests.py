"""One-time ESP32 install task. Run from the host without copying to flash."""
import os
import sys

from factory import Store, capacity, chest_totals, validate


def resize_chests(prefix):
    store = Store(prefix)
    stock = store.load()
    if not store.generation:
        for slot in (0, 1):
            try:
                os.stat(prefix + str(slot))
            except OSError as exc:
                if exc.args[0] == 2:
                    continue
                raise
            raise ValueError('No readable factory save. Chest resize stopped.')
        return 0
    # A lost USB reply can leave the host request pending after a successful save.
    if stock.get('chests_resized'):
        return 0
    changed = 0
    for pos, tile in enumerate(stock['tiles']):
        if tile != 'B':
            continue
        cell = stock['cells'][str(pos)]
        if capacity(cell) != 100:
            continue
        cell['level'] = 0
        count, _ = chest_totals(cell)
        if count > capacity(cell):
            cell['legacy_count'] = count
        changed += 1
    if changed:
        stock['chests_resized'] = True
        validate(stock)
        store.save(stock)
    return changed


if __name__ == '__main__' and sys.implementation.name == 'micropython':
    print('Resized 100-slot chests:', resize_chests('/factory.save5-'))
