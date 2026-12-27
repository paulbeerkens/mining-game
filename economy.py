"""Factory tuning. Prices are integer units of $0.00001, periods in cm."""

PRICES = dict(coal=100, iron=200, iron_bar=500, steel_bar=2000,
              gold=1000, gold_bar=5000, gear=1800, motor=15000)
BUILD_COSTS = dict(belt=1500, chest=500, shop=3500, research_center=50000,
                   forge=145500, steel_furnace=500000,
                   assembly_machine=1000000, gold_refinery=2500000)
REFUND_PERCENT = 90
OVERFLOW_PERCENT = 10
MINE_PERIOD = 1000
BELT_PERIOD = 500
FORGE_PERIOD = 1000

# Upgrade prices are incremental. Entry zero buys the second level.
CHEST_CAPACITIES = (5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000)
CHEST_UPGRADES = (2500, 5000, 10000, 25000, 50000, 100000, 250000,
                  500000, 1000000, 2500000)
# Forge upgrades expand both inputs at the same price as one chest.
FORGE_CAPACITIES = CHEST_CAPACITIES[4:]
FORGE_UPGRADES = CHEST_UPGRADES[4:]
MINE_SPEEDS = (1, 1.5, 2, 3, 4, 6, 8, 12, 16, 24)
MINE_UPGRADES = (10000, 30000, 100000, 300000, 1000000, 3000000,
                 10000000, 30000000, 100000000)
MATERIALS = ('Wood', 'Iron', 'Steel', 'Advanced steel')
BELT_SPEEDS = (1, 3, 8, 24)
BELT_UPGRADES = (15000, 100000, 1000000)

def overflow_price(resource):
    return PRICES[resource] * OVERFLOW_PERCENT // 100


# Iron bars and the cash cost of iron mining are live.
RECIPES = {
    'iron_bar': dict(iron=1, coal=1),
    'steel_bar': dict(iron_bar=2, coal=2),
    'gold_bar': dict(gold=3, coal=2),
    'gear': dict(iron_bar=2),
    'motor': dict(steel_bar=2, gear=2),
}
RESEARCH = {
    'iron_mining': (32700, dict(coal=50)),
    'smelting': (50000, dict(coal=100, iron=100)),
    'logistics_1': (100000, dict(iron_bar=100)),
    'mining_1': (200000, dict(iron_bar=250)),
    'steel_production': (500000, dict(iron_bar=500, coal=500)),
    'logistics_2': (1000000, dict(steel_bar=250)),
    'gold_mining': (2500000, dict(steel_bar=1000)),
    'automation': (5000000, dict(steel_bar=500, gold_bar=100)),
}
