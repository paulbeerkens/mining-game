"""Factory tuning. Prices are integer units of $0.00001, periods in cm."""

PRICES = dict(coal=100, iron=200, iron_bar=500, steel_bar=2000,
              copper=300, copper_bar=700, wire=1200, gear=1800, motor=15000)
BUILD_COSTS = dict(belt=1500, chest=500, shop=3500, research_center=5000,
                   forge=145500, steel_furnace=500000,
                   assembly_machine=1000000)
REFUND_PERCENT = 90
OVERFLOW_PERCENT = 10
MINE_PERIOD = 1000
BELT_PERIOD = 500
FORGE_PERIOD = 1000

# Upgrade prices are incremental. Entry zero buys the second level.
# The first expansion costs 50 overflow coal.
CHEST_CAPACITIES = (16, 100, 250, 500, 1000, 2500, 5000, 10000)
CHEST_UPGRADES = (500, 50000, 100000, 250000, 500000, 1000000, 2500000)
FORGE_CAPACITIES = (10,) + CHEST_CAPACITIES[1:]
FORGE_UPGRADES = CHEST_UPGRADES
MINE_SPEEDS = (1, 1.5, 2, 3, 4, 6, 8, 12, 16, 24)
MINE_UPGRADES = (10000, 30000, 100000, 300000, 1000000, 3000000,
                 10000000, 30000000, 100000000)
MATERIALS = ('Wood', 'Iron', 'Steel', 'Titanium')
BELT_SPEEDS = (1, 3, 8, 24)
BELT_UPGRADES = (15000, 100000, 1000000)

def overflow_price(resource):
    return PRICES[resource] * OVERFLOW_PERCENT // 100


GOLD_PRICE = 1000000
GOLD_GOAL = 1000
MACHINES = {'F': ('iron_bar', 'copper_bar'), 'T': ('steel_bar',),
            'A': ('gear', 'wire', 'motor')}
RECIPES = {
    'iron_bar': dict(iron=1, coal=1),
    'copper_bar': dict(copper=1, coal=1),
    'steel_bar': dict(iron_bar=2, coal=2),
    'gear': dict(iron_bar=2),
    'wire': dict(copper_bar=1),
    'motor': dict(steel_bar=2, gear=2, wire=2),
}
RECIPE_TECH = {'copper_bar': 'copper_smelting', 'wire': 'wire_making',
               'motor': 'motors', 'steel_bar': 'steelmaking'}
RESEARCH = {}


def project(key, name, minutes, inputs, requires=()):
    # Round to a whole production metre at 1 mph.
    RESEARCH[key] = dict(name=name, distance=round(minutes * 1609.344 / 60),
                         inputs=inputs, requires=requires)


project('iron_mining', 'Iron mining', 120, dict(coal=100))
project('copper_mining', 'Copper mining', 240, dict(iron_bar=250), ('iron_mining',))
project('copper_smelting', 'Copper smelting', 120, dict(copper=100), ('copper_mining',))
project('steelmaking', 'Steelmaking', 120, dict(iron_bar=100), ('iron_mining',))
project('wire_making', 'Wire manufacturing', 120, dict(copper_bar=100), ('copper_smelting',))
project('motors', 'Motor manufacturing', 240, dict(gear=100, wire=100),
        ('wire_making', 'steelmaking'))
for i, (minutes, inputs) in enumerate((
        (15, dict(iron=50)), (45, dict(coal=100)), (60, dict(iron=100)),
        (120, dict(iron_bar=100)), (180, dict(iron_bar=250, copper_bar=50)),
        (240, dict(iron_bar=500, copper_bar=100)), (360, dict(iron_bar=1000, wire=250)))):
    project('power'+str(i+2), 'Power '+('II','III','IV','V','VI','VII','VIII')[i],
            minutes, inputs, ('power'+str(i+1) if i else 'iron_mining',))
for i, inputs in enumerate((dict(iron=50), dict(iron_bar=100), dict(steel_bar=250))):
    project('belt'+str(i), MATERIALS[i+1]+' conveyors', 60*(2**i), inputs,
            ('belt'+str(i-1) if i else 'iron_mining',))
for key, title, hours, amounts in (
        ('chest','Chest',(1,2,3,4,6),(100,100,250,500,1000)),
        ('forge','Machine and lab',(2,3,4,6,8),(100,250,500,1000,2500))):
    project(key+'0', title+' capacity 250', 30*hours[0],
            {'iron' if key == 'chest' else 'iron_bar': 50}, ('iron_mining',))
    for i in range(1,6):
        material = 'iron' if key == 'chest' and i == 1 else 'iron_bar'
        project(key+str(i), title+' capacity '+str(CHEST_CAPACITIES[i+2]),
                60*hours[i-1], {material: amounts[i-1]},
                (key+str(i-1),))
