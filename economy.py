"""Factory tuning. Prices are integer units of $0.00001, periods in cm."""

PRICES = dict(coal=100, iron=200, iron_bar=500, steel_bar=2000,
              copper=300, copper_bar=700, wire=1200, gear=1800, motor=20000,
              copper_gear=2400, steel_gear=6000, iron_toy=4500,
              copper_toy=6000, steel_toy=15000)
BUILD_COSTS = dict(belt=1500, splitter=3000, chest=500, shop=3500, research_center=5000,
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
            'A': ('gear', 'iron_toy', 'copper_gear', 'copper_toy',
                  'steel_gear', 'steel_toy', 'wire', 'motor')}
RECIPES = {
    'iron_bar': dict(iron=1, coal=1),
    'copper_bar': dict(copper=1, coal=1),
    'steel_bar': dict(iron_bar=2, coal=2),
    'gear': dict(iron_bar=2),
    'copper_gear': dict(copper_bar=2),
    'steel_gear': dict(steel_bar=2),
    'iron_toy': dict(gear=2),
    'copper_toy': dict(copper_gear=2),
    'steel_toy': dict(steel_gear=2),
    'wire': dict(copper_bar=1),
    'motor': dict(steel_bar=2, gear=2, wire=2),
}
RECIPE_TECH = {'copper_bar': 'copper_smelting', 'wire': 'wire_making',
               'motor': 'motors', 'steel_bar': 'steelmaking'}
RECIPE_TECH.update(copper_gear='copper_smelting', copper_toy='copper_smelting',
                   steel_gear='steelmaking', steel_toy='steelmaking')
# Iron smelting and iron gear assembly are available once iron can be mined.
INPUT_TECH = dict(iron='iron_mining', iron_bar='iron_mining', gear='iron_mining',
                  copper='copper_mining', copper_bar='copper_smelting',
                  steel_bar='steelmaking', wire='wire_making', motor='motors')
# Power hours are measured at the reference pace. Other tracks scale
# their original 1 mph distances independently of the player's pace.
REFERENCE_SPEED_MPH = 1.6
REFERENCE_INCLINE = 2.0
POWER_SCALE = REFERENCE_SPEED_MPH * (1 + REFERENCE_INCLINE / 10)
STORAGE_SCALE = 1.25
INDUSTRY_SCALE = 1.5
RESEARCH = {}


def project(key, name, minutes, inputs, requires=(), scale=INDUSTRY_SCALE):
    for item in inputs:
        tech = INPUT_TECH.get(item)
        if tech and tech not in requires:
            requires += (tech,)
    # Store whole production metres. The simulation already applies incline.
    RESEARCH[key] = dict(name=name, distance=round(minutes * 1609.344 * scale / 60),
                         inputs=inputs, requires=requires)


project('iron_mining', 'Iron mining', 120, dict(coal=100), scale=1)
project('copper_mining', 'Copper mining', 240, dict(iron_bar=250), ('iron_mining',))
project('copper_smelting', 'Copper smelting', 120, dict(copper=100), ('copper_mining',))
project('steelmaking', 'Steelmaking', 120, dict(iron_bar=100), ('iron_mining',))
project('wire_making', 'Wire manufacturing', 120, dict(copper_bar=100), ('copper_smelting',))
project('motors', 'Motor manufacturing', 240, dict(gear=100, wire=100),
        ('wire_making', 'steelmaking'))
for i, (hours, inputs) in enumerate((
        (2, dict(iron=250)), (6, dict(coal=1000)), (12, dict(iron=2000)),
        (20, dict(iron_bar=3000)), (30, dict(iron_bar=5000, copper_bar=1000)),
        (42, dict(iron_bar=7500, copper_bar=2500)), (56, dict(iron_bar=10000, wire=5000)))):
    project('power'+str(i+2), 'Power '+('II','III','IV','V','VI','VII','VIII')[i],
            hours*60, inputs, ('power'+str(i+1) if i else 'iron_mining',), scale=POWER_SCALE)
for i, inputs in enumerate((dict(iron=50), dict(iron_bar=100), dict(steel_bar=250))):
    project('belt'+str(i), MATERIALS[i+1]+' conveyors', 60*(2**i), inputs,
            ('belt'+str(i-1) if i else 'iron_mining',))
for key, title, hours, amounts in (
        ('chest','Chest',(1,2,3,4,6),(100,100,250,500,1000)),
        ('forge','Machine and lab',(2,3,4,6,8),(100,250,500,1000,2500))):
    project(key+'0', title+' capacity 250', 30*hours[0],
            {'iron' if key == 'chest' else 'iron_bar': 50}, ('iron_mining',), scale=STORAGE_SCALE)
    for i in range(1,6):
        material = 'iron' if key == 'chest' and i == 1 else 'iron_bar'
        project(key+str(i), title+' capacity '+str(CHEST_CAPACITIES[i+2]),
                60*hours[i-1], {material: amounts[i-1]},
                (key+str(i-1),), scale=STORAGE_SCALE)

project('splitter', 'Belt splitter', 30, dict(iron_bar=25), scale=1)
EFFICIENCY = dict(C='mine', I='mine', U='mine', F='smelting', A='assembly')
for branch, title in (('mine', 'Mine'), ('smelting', 'Forge'), ('assembly', 'Factory')):
    for level, (item, amount) in enumerate((
            ('iron', 50), ('iron_bar', 50), ('gear', 25), ('copper_bar', 100),
            ('wire', 100), ('steel_bar', 100), ('motor', 25), ('motor', 100)), 3):
        previous = (branch+str(level-1),) if level > 3 else ()
        project(branch+str(level), title+' efficiency '+str(level)+' · ×'+str(MINE_SPEEDS[level-1]),
                30*(level-2), {item: amount}, previous)


def efficiency_gate(tile, level):
    # Stored levels are zero-based. The first purchased upgrade is always open.
    if 0 < level < len(MINE_UPGRADES):
        return EFFICIENCY[tile]+str(level+2)
    return ''
