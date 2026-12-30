import asyncio
import json
import tempfile
import unittest
from pathlib import Path
import main
import economy as econ
from factory import Game, Store, decode, initial
from inputs import Simulator, replay, sample_pad_signal


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = folder.name + '/save'
        self.g = Game(Store(self.path))
        self.sim = Simulator(self.g, 0)

    def power(self, *positions):
        for pos in positions:
            self.g.assign(self.g.units[pos], True)

    def developed(self):
        # Focused machine tests use an established factory with all research.
        self.g.stock['tech'] = list(econ.RESEARCH)
        self.cell(21)['locked'] = self.cell(49)['locked'] = 0

    def walking_seconds(self, start, end):
        for second in range(start, end+1):
            self.sim.tick(second*1000)

    def test_idle_warning_only_after_continuous_walking(self):
        g = self.g
        g.assign(g.units[16],False)
        self.sim.control(dict(speed=3.6),0)
        self.walking_seconds(1,60)
        self.assertFalse(g.snapshot(60999)['factory']['stalled'])
        self.sim.tick(61000)
        self.assertTrue(g.snapshot(61000)['factory']['stalled'])
        self.sim.control(dict(speed=0),61000)
        self.assertFalse(g.snapshot(61000)['factory']['stalled'])
        self.sim.control(dict(speed=3.6),62000)
        self.walking_seconds(63,123)
        self.assertTrue(g.snapshot(123000)['factory']['stalled'])
        self.assertFalse(g.snapshot(128000)['factory']['stalled'])
        self.sim.tick(129000)
        self.assertFalse(g.snapshot(129000)['factory']['stalled'])
        self.walking_seconds(130,190)
        self.assertTrue(g.snapshot(190000)['factory']['stalled'])
        self.sim.control(dict(connected=False),190000)
        self.assertFalse(g.snapshot(190000)['factory']['stalled'])

    def test_dead_end_and_other_active_line(self):
        g = self.g
        g.add_funds(100000)
        g.build(29,'E','.')
        self.walk(100)
        self.power(29)
        self.sim.control(dict(speed=3.6),0)
        self.walking_seconds(1,65)
        self.assertEqual(self.cell(29)['progress'],500)
        self.assertFalse(g.snapshot(65000)['factory']['stalled'])
        self.sim.tick(66000)
        self.assertTrue(g.snapshot(66000)['factory']['stalled'])
        g.set_slots(2)
        self.power(16)
        self.assertFalse(g.snapshot(66000)['factory']['stalled'])
        self.walking_seconds(67,150)
        self.assertFalse(g.snapshot(150000)['factory']['stalled'])
        self.assertEqual(self.cell(29)['progress'],500)
        g.assign(g.units[16],False)
        self.walking_seconds(151,211)
        self.assertTrue(g.snapshot(211000)['factory']['stalled'])
        g.build(30,'$','.')
        self.assertFalse(g.snapshot(211000)['factory']['stalled'])
        self.assertEqual(self.cell(30)['sold'],1)

    def test_stall_after_lab_depletion_and_completion(self):
        g = self.g
        g.add_funds(100000)
        g.build(30,'R','.')
        g.configure(30,self.cell(30)['uid'],'iron_mining')
        self.power(30)
        lab = self.cell(30)
        lab['coal'] = 1
        self.sim.control(dict(speed=3.6),0)
        self.walking_seconds(1,94)
        self.assertEqual(lab['coal'],0)
        self.assertTrue(g.snapshot(94000)['factory']['stalled'])
        lab['coal'] = 99
        self.sim.tick(95000)
        self.assertFalse(g.snapshot(95000)['factory']['stalled'])
        self.walking_seconds(96,3281)
        self.assertIn('iron_mining',g.stock['tech'])
        self.assertFalse(g.snapshot(3281000)['factory']['stalled'])
        self.walking_seconds(3282,3342)
        self.assertTrue(g.snapshot(3342000)['factory']['stalled'])

    def test_progress_before_a_cycle_finishes_counts(self):
        g = self.g
        self.sim.control(dict(speed=0.36),0)
        self.walking_seconds(1,85)
        self.assertEqual(self.cell(16)['depth'],0)
        self.assertGreater(self.cell(16)['progress'],0)
        self.assertFalse(g.snapshot(85000)['factory']['stalled'])

    def test_shared_coal_chest_feeds_two_forges(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 500000
        for pos, tile in [(29,'E'), (30,'E'), (31,'F'), (40,'S'), (52,'F')]:
            g.build(pos,tile,'.')
        g.buy(31,'F',0)
        g.buy(52,'F',0)
        g.configure(52,self.cell(52)['uid'],'copper_bar')
        self.power(29,40)
        self.assertNotEqual(g.units[29], g.units[40])
        self.walk(1000)
        g.assign(g.units[16],False)
        self.walk(10)
        self.assertEqual((self.cell(31)['coal'],self.cell(52)['coal']), (50,50))
        self.assertEqual(self.cell(28)['coal'],0)

    def test_chest_rotation_survives_empty_and_restart(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        for pos, tile in [(29,'E'), (30,'$'), (40,'S'), (52,'$')]:
            g.build(pos,tile,'.')
        self.power(29,40)
        self.walk(15)
        self.assertEqual(self.cell(30)['sold'],1)
        self.assertEqual(self.cell(28)['coal'],0)
        g.checkpoint()
        restored = Game(Store(self.path))
        restored.advance(1000)
        self.assertEqual(restored.stock['cells']['52']['sold'],1)
        self.assertEqual(restored.stock['cells']['30']['sold'],1)

    def test_chest_skips_blocked_and_unpowered_belts(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        for pos,tile in [(29,'E'),(40,'S'),(52,'$')]:
            g.build(pos,tile,'.')
        self.power(29,40)
        self.walk(45)
        self.assertEqual(self.cell(29)['cargo'],'coal')
        self.assertEqual(self.cell(52)['sold'],3)
        g.build(30,'$','.')
        self.walk(10)
        self.assertEqual(self.cell(30)['sold'],2)
        g.assign(g.units[29],False)
        self.walk(40)
        self.assertEqual(self.cell(52)['sold'],7)
        self.power(29)
        self.walk(10)
        self.assertEqual(self.cell(30)['sold'],3)

    def test_four_way_distribution_of_bars(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        g.move(28,42,'B')
        for pos,dest,tile in [(43,44,'E'),(54,66,'S'),(41,40,'W'),(30,18,'N')]:
            g.build(pos,tile,'.')
            g.build(dest,'$','.')
            self.power(pos)
        for _ in range(10):
            g.deliver(g.stock,self.cell(42),'iron_bar')
        self.walk(15)
        self.assertEqual([self.cell(i)['sold'] for i in (44,66,40,18)], [3,3,2,2])

    def test_previous_v5_layout_keeps_mine_state_and_assignments(self):
        s = initial()
        del s['storage_base']
        layout = list(s['tiles'])
        layout[16],layout[49],layout[28],layout[50] = 'U','C','.','B'
        s['tiles'] = ''.join(layout)
        s['cells']['16'],s['cells']['49'] = s['cells']['49'],s['cells']['16']
        s['cells']['49'].update(uid=50,depth=123)
        s['cells']['16']['uid'] = 17
        s['power'] = [50]
        s['cells']['50'] = s['cells'].pop('28')
        s['cells']['50'].update(uid=51,coal=73)
        Path(self.path+'1').write_text(json.dumps([5,1,s]))
        g = Game(Store(self.path))
        self.assertEqual(g.stock['cells']['16']['depth'],123)
        self.assertTrue(g.powered(g.stock,16))
        self.assertEqual(g.stock['cells']['28']['coal'],73)
        g.advance(1000)
        self.assertEqual(g.stock['cells']['28']['coal'],74)

    def test_power_pauses_cargo_and_mine(self):
        g = self.g
        g.add_funds(100000)
        g.build(29,'E','.')
        self.walk(17)
        self.assertEqual(self.cell(29)['cargo'], '')
        self.power(29)
        self.walk(3)
        self.assertEqual(self.cell(16)['progress'], 700)
        self.assertEqual(self.cell(29)['progress'], 300)
        self.power(16)
        self.walk(3)
        g.build(30,'$','.')
        self.assertEqual(self.cell(29)['progress'], 300)
        self.assertEqual(self.cell(30)['sold'], 0)
        self.power(29)
        self.walk(2)
        self.assertEqual(self.cell(30)['sold'], 1)
        self.sim.control(dict(speed=0), 0)
        self.sim.tick(1000)
        self.assertEqual(g.stock['power'], [g.units[29]])

    def test_network_split_merge_and_anchor(self):
        g = self.g
        g.add_funds(100000)
        g.set_slots(3)
        for pos in (52, 51, 54, 63, 64):
            g.build(pos,'E','.')
        self.assertEqual(g.units[51], g.units[52])
        self.assertNotEqual(g.units[51], g.units[63])
        self.power(51,54)
        first = self.cell(52)['uid']
        self.assertEqual(g.stock['power'], [17, first, g.units[54]])
        g.build(53,'E','.')
        self.assertEqual(g.stock['power'], [17,first])
        self.assertEqual(g.units[54], first)
        g.build(53,'.','E')
        self.assertNotIn(g.units[54],g.stock['power'])
        g.build(53,'E','.')
        g.build(52,'.','E')
        self.assertEqual(g.stock['power'], [17,self.cell(51)['uid']])
        self.assertNotIn(g.units[53],g.stock['power'])
        g.move(51,39,'E')
        self.assertIn(g.units[39],g.stock['power'])
        g.build(39,'.','E')
        self.assertEqual(g.stock['power'],[17])

    def test_transfer_and_debug_release_order(self):
        g = self.g
        g.add_funds(1000000)
        g.build(51,'E','.')
        g.build(52,'F','.')
        g.build(53,'R','.')
        g.set_slots(3)
        self.power(51,52)
        old = g.stock['power'][:]
        with self.assertRaises(ValueError):
            self.power(53)
        self.assertEqual(g.stock['power'],old)
        g.assign(g.units[53],True,g.units[52])
        self.assertEqual(g.stock['power'], [17,g.units[51],g.units[53]])
        g.set_slots(2)
        self.assertEqual(g.stock['power'], [17,g.units[51]])
        restored = Game(Store(self.path))
        self.assertEqual(restored.stock['power'],[17])
        g.set_slots(None)
        self.assertEqual(g.stock['power'],[17])
        g.assign(17,False)
        self.assertEqual(g.stock['power'],[])
        for value in (True,0,-1,1.5):
            with self.assertRaises(ValueError):
                g.set_slots(value)

    def test_research_pauses_consumes_and_gates(self):
        g = self.g
        g.add_funds(1000000)
        g.build(29,'E','.')
        g.build(30,'R','.')
        g.buy(30,'R',0)
        uid = self.cell(30)['uid']
        with self.assertRaises(ValueError):
            g.buy(29,'E',0)
        with self.assertRaises(ValueError):
            g.buy(21,'I',0,True)
        with self.assertRaises(ValueError):
            g.assign(g.units[21],True)
        g.configure(30,uid,'iron_mining')
        self.power(30)
        self.walk(10)
        self.assertEqual(self.cell(30)['progress'],0)
        for _ in range(101):
            g.deliver(g.stock,self.cell(30),'coal')
        self.assertEqual(self.cell(30)['earned'],10)
        self.walk(40)
        g.configure(30,uid,'')
        self.walk(10)
        g.configure(30,uid,'iron_mining')
        self.assertEqual(self.cell(30)['progress'],4000)
        g.advance(317900)
        self.assertEqual(self.cell(30)['coal'],0)
        self.assertIn('iron_mining',g.stock['tech'])
        g.configure(30,uid,'belt0')
        self.cell(30)['iron'] = 50
        g.advance(econ.RESEARCH['belt0']['distance']*100)
        g.buy(29,'E',0)
        with self.assertRaises(ValueError):
            g.buy(29,'E',1)
        g.buy(28,'B',0)
        with self.assertRaises(ValueError):
            g.buy(28,'B',1)

    def test_partial_iron_research_stops_at_22_percent_and_resumes(self):
        g = self.g
        g.add_funds(100000)
        g.build(30, 'R', '.')
        uid = self.cell(30)['uid']
        g.configure(30, uid, 'iron_mining')
        self.power(30)
        g.buy(30,'R',0)
        self.cell(30)['coal'] = 22
        self.walk(322)
        self.assertEqual(self.cell(30)['coal'], 12)
        g.configure(30, uid, '')
        self.walk(100)
        g.configure(30, uid, 'iron_mining')
        self.walk(500)
        self.assertEqual(self.cell(30)['progress'], 70818)
        self.assertEqual(self.cell(30)['coal'], 0)
        self.assertTrue(self.cell(21)['locked'])
        g.checkpoint()
        restored = Game(Store(self.path))
        lab = restored.stock['cells']['30']
        restored.advance(100000)
        self.assertEqual(lab['progress'], 70818)
        lab['coal'] = 80
        restored.advance(321900 - 70818)
        self.assertEqual(lab['coal'], 2)
        self.assertFalse(restored.stock['cells']['21']['locked'])

    def test_partial_research_belt_deliveries_are_batch_independent(self):
        g = self.g
        g.add_funds(100000)
        g.build(29, 'E', '.')
        g.build(30, 'R', '.')
        g.configure(30, self.cell(30)['uid'], 'iron_mining')
        self.walk(30)
        g.stock['tech'] = ['power2']
        self.power(30)
        g.assign(g.units[29], True, g.units[16])
        split = Game(Store(self.path))
        g.advance(12000)
        for _ in range(120):
            split.advance(100)
        self.assertEqual(g.stock, split.stock)
        self.assertEqual(self.cell(30)['progress'], 9657)
        self.assertEqual(self.cell(30)['coal'], 0)
        self.assertEqual(self.cell(29)['delivered'], 3)

    def test_research_progress_limited_by_scarcest_input(self):
        g = self.g
        g.add_funds(100000)
        g.build(30,'R','.')
        g.buy(30,'R',0)
        g.stock['tech'] = ['power2','power3','power4','power5']
        with self.assertRaisesRegex(ValueError, 'prerequisites'):
            g.configure(30,self.cell(30)['uid'],'power6')
        g.stock['tech'].extend(['iron_mining','copper_mining','copper_smelting'])
        g.configure(30,self.cell(30)['uid'],'power6')
        self.power(30)
        lab = self.cell(30)
        lab['iron_bar'] = 25
        self.walk(100)
        self.assertEqual(lab['progress'],0)
        lab['copper_bar'] = 2
        target = econ.RESEARCH['power6']['distance']*100
        g.advance(target)
        self.assertEqual(lab['progress'], (target*2+999)//1000)
        self.assertEqual((lab['iron_bar'],lab['copper_bar']), (15,0))
        lab['copper_bar'] = 5
        g.advance(target)
        self.assertEqual(lab['progress'], target//200)
        self.assertEqual((lab['iron_bar'],lab['copper_bar']), (0,2))

    def test_chest_neighbor_limit_on_build_and_move(self):
        g = self.g
        g.add_funds(1000000)
        self.developed()
        for tile in 'R$FTA':
            with self.assertRaisesRegex(ValueError, 'one major'):
                g.build(29, tile, '.')
        g.build(30,'R','.')
        g.build(41,'$','.')
        before = json.dumps(g.stock)
        with self.assertRaisesRegex(ValueError, 'one major'):
            g.build(29,'B','.')
        with self.assertRaisesRegex(ValueError, 'one major'):
            g.move(28,29,'B')
        with self.assertRaisesRegex(ValueError, 'one major'):
            g.move(30,29,'R')
        self.assertEqual(json.dumps(g.stock), before)
        g.build(29,'E','.')
        g.build(27,'W','.')
        g.build(40,'S','.')

    def test_legacy_chest_conflict_can_be_repaired(self):
        g = self.g
        g.add_funds(100000)
        g.move(28, 42, 'B')
        g.build(29, 'R', '.')
        g.configure(29, self.cell(29)['uid'], 'iron_mining')
        stock = g.stock
        stock['tiles'] = stock['tiles'][:28]+'B'+stock['tiles'][29:42]+'.'+stock['tiles'][43:]
        stock['cells']['28'] = stock['cells'].pop('42')
        stock['cells']['28']['coal'] = 5
        g.store.save(stock)
        restored = Game(Store(self.path))
        restored.advance(1000)
        view = restored.snapshot(0)['factory']['cells']
        self.assertTrue(view['28']['conflict'])
        self.assertEqual(view['28']['coal'], 5)
        self.assertEqual(view['29']['nearby'], {})
        restored.move(29,30,'R')
        restored.advance(1000)
        self.assertEqual(restored.stock['cells']['28']['coal'], 6)

    def test_lab_pull_from_dedicated_chest(self):
        g = self.g
        g.add_funds(100000)
        g.build(42, 'R', '.')
        g.buy(28,'B',0)
        g.buy(42,'R',0)
        g.configure(42, self.cell(42)['uid'], 'iron_mining')
        self.walk(1000)
        self.assertEqual(self.cell(28)['coal'], 100)
        self.assertEqual(self.cell(42).get('coal', 0), 0)
        g.move(28,41,'B')
        self.power(42)
        self.walk(10)
        self.assertEqual(g.slots(), 1)
        self.assertEqual(self.cell(41)['coal'], 0)
        self.assertEqual(self.cell(41)['material'], 'coal')
        self.assertEqual(self.cell(42)['coal'], 100)
        self.assertEqual(self.cell(42)['progress'], 1000)
        g.advance(320900)
        self.assertEqual(self.cell(42)['coal'], 0)
        self.assertIn('iron_mining', g.stock['tech'])

    def test_lab_uses_surplus_from_adjacent_chests(self):
        g = self.g
        g.stock['tech'] = ['iron_mining']
        self.cell(21)['locked'] = 0
        g.add_funds(100000)
        g.build(52, 'R', '.')
        g.buy(52,'R',0)
        g.configure(52, self.cell(52)['uid'], 'copper_mining')
        for pos in (51, 53, 40, 41):
            g.build(pos, 'B', '.')
            g.buy(pos,'B',0)
            for _ in range(100):
                g.deliver(g.stock, self.cell(pos), 'iron_bar')
        self.power(52)
        self.walk(10)
        self.assertEqual(self.cell(52)['iron_bar'], 100)
        self.assertEqual(self.cell(52)['progress'], 1000)
        self.assertEqual(self.cell(53)['iron_bar'], 0)
        g.move(40, 42, 'B')
        self.walk(30)
        self.assertEqual(self.cell(52)['progress'], 4000)
        view = g.snapshot(0)['factory']['cells']['52']
        self.assertEqual(view['iron_bar'], 100)
        self.assertEqual(view['nearby'], {'iron_bar':99})
        g.move(42, 40, 'B')
        g.advance(econ.RESEARCH['copper_mining']['distance']*100-4000)
        self.assertIn('copper_mining', g.stock['tech'])
        self.assertEqual(self.cell(52)['iron_bar'], 0)
        self.assertEqual(sum(self.cell(i)['iron_bar'] for i in (51,53,40)), 50)
        self.assertEqual(self.cell(41)['iron_bar'], 100)  # Diagonal

    def test_lab_overflow_blocks_belt_until_research_makes_room(self):
        g = self.g
        g.add_funds(100000)
        g.build(29,'E','.')
        g.build(30,'R','.')
        uid = self.cell(30)['uid']
        g.configure(30,uid,'iron_mining')
        self.cell(30)['coal'] = 10
        self.cell(28)['coal'] = 2
        self.power(29)
        g.configure(30,uid,'overflow_off')
        g = Game(Store(self.path))
        belt, lab = g.stock['cells']['29'], g.stock['cells']['30']
        before = g.stock['coins']
        g.advance(2000)
        self.assertEqual((belt['cargo'],belt['progress'],belt['delivered']),('coal',500,0))
        self.assertEqual((lab['coal'],lab['sold'],g.stock['coins']),(10,0,before))
        g.stock['tech'].append('power2')
        g.assign(g.units[30],True)
        g.advance(3219)
        self.assertEqual((lab['coal'],lab['progress'],belt['delivered']),(10,3219,1))
        g.advance(500)
        self.assertEqual(belt['cargo'],'coal')
        g.configure(30,uid,'overflow_on')
        g.advance(1)
        lab = g.stock['cells']['30']
        self.assertEqual((lab['project'],lab['progress']),('iron_mining',3720))
        self.assertEqual((belt['cargo'],belt['delivered'],lab['sold']),('',2,1))
        self.assertEqual(g.stock['coins']-before,econ.overflow_price('coal'))

    def test_lab_type_limit_and_sale(self):
        g = self.g
        g.add_funds(100000)
        g.build(30,'R','.')
        g.buy(30,'R',0)
        lab = self.cell(30)
        for _ in range(101):
            self.assertTrue(g.deliver(g.stock,lab,'coal'))
        self.assertEqual((lab['coal'],lab['earned']), (100,10))
        self.assertTrue(g.deliver(g.stock,lab,'iron'))
        self.assertFalse(g.deliver(g.stock,lab,'copper'))
        uid = lab['uid']
        with self.assertRaises(ValueError):
            g.empty_chest(30,0,'iron',2,uid)
        g.empty_chest(30,0,'iron',1,uid)
        with self.assertRaises(ValueError):
            g.empty_chest(30,0,'iron',1,uid)
        self.assertTrue(g.deliver(g.stock,self.cell(30),'copper'))
        self.assertEqual(self.cell(30)['coal'],100)
        self.assertEqual(self.cell(30)['earned'],30)
        self.assertEqual(g.snapshot(0)['factory']['cells']['30']['stocked'],['coal','copper'])

    def test_lab_storage_upgrades_and_recovery(self):
        g = self.g
        g.stock['coins'] = 10000000
        g.build(30,'R','.')
        g.buy(30,'R',0)
        self.assertEqual(g.snapshot(0)['factory']['cells']['30']['capacity'],100)
        with self.assertRaises(ValueError):
            g.buy(30,'R',1)
        self.developed()
        for level in range(1,7):
            g.buy(30,'R',level)
        view = g.snapshot(0)['factory']['cells']['30']
        self.assertEqual(view['capacity'],10000)
        self.assertIsNone(view['price'])
        self.assertEqual(Game(Store(self.path)).stock,g.stock)

    def test_power_research_at_reference_pace_with_small_lab(self):
        g = self.g
        g.add_funds(100000)
        g.build(30,'R','.')
        g.buy(30,'R',0)
        g.stock['tech'] = [k for k in econ.RESEARCH if not k.startswith('power')]
        self.power(30)
        for tier, hours in enumerate((2,6,12,20,30,42,56),2):
            key = 'power'+str(tier)
            project = econ.RESEARCH[key]
            target = round(hours*1609.344*1.6*1.2)
            self.assertEqual(project['distance'],target)
            g.configure(30,self.cell(30)['uid'],key)
            lab = self.cell(30)
            remaining = project['inputs'].copy()
            while any(remaining.values()):
                before = lab['progress']
                for item, count in remaining.items():
                    amount = min(count,100-lab.get(item,0))
                    for _ in range(amount):
                        self.assertTrue(g.deliver(g.stock,lab,item))
                    remaining[item] -= amount
                g.advance(target*100-before)
                if any(remaining.values()):
                    self.assertGreater(lab['progress'],before)
                    self.assertEqual(g.slots(),tier-1)
            self.assertEqual(g.slots(),tier)
            self.assertEqual(lab['sold'],0)
            self.assertFalse(any(lab.get(k,0) for k in remaining))

    def test_all_research_projects_and_recipes(self):
        g = self.g
        g.stock['coins'] = 50000000
        g.build(52,'R','.')
        uid = self.cell(52)['uid']
        self.power(52)
        # Prioritize forge/lab storage before projects requiring larger supplies.
        order = ['iron_mining','forge0','forge1','forge2','forge3','forge4','forge5']
        order.extend(k for k in econ.RESEARCH if k not in order)
        for name in order:
            project = econ.RESEARCH[name]
            while max(project['inputs'].values()) > econ.FORGE_CAPACITIES[self.cell(52)['level']]:
                g.buy(52,'R',self.cell(52)['level'])
            g.configure(52,uid,name)
            for item,n in project['inputs'].items():
                for _ in range(n):
                    self.assertTrue(g.deliver(g.stock,self.cell(52),item))
            g.advance(project['distance']*100)
            self.assertIn(name,g.stock['tech'])
        self.assertEqual(g.slots(),8)
        self.assertFalse(self.cell(49)['locked'])
        for tile, recipes in econ.MACHINES.items():
            g.build(54,tile,'.')
            self.power(54)
            g.build(55,'B','.')
            for output in recipes:
                g.configure(54,self.cell(54)['uid'],output)
                self.assertFalse(g.snapshot(0)['factory']['cells']['54']['loaded'])
                self.walk(1)
                self.assertEqual(self.cell(54)['progress'],0)
                for item,amount in econ.RECIPES[output].items():
                    for _ in range(amount):
                        self.assertTrue(g.deliver(g.stock,self.cell(54),item))
                self.walk(10)
                self.assertEqual(self.cell(55)[output],1)
                g.empty_chest(55,g.stock.get('empty_serial',0))
            g.build(55,'.','B')
            g.build(54,'.',tile)

    def test_gold_is_permanent_and_not_a_recipe(self):
        g = self.g
        with self.assertRaises(ValueError):
            g.buy_gold(1,0)
        g.stock['coins'] = econ.GOLD_GOAL*econ.GOLD_PRICE
        g.buy_gold(10,0)
        with self.assertRaises(ValueError):
            g.buy_gold(10,0)
        with self.assertRaises(ValueError):
            g.build(83,'.','X')
        self.assertNotIn('gold_bar',econ.RECIPES)
        g.buy_gold(econ.GOLD_GOAL-10,10)
        self.assertEqual(Game(Store(self.path)).stock['gold'],econ.GOLD_GOAL)
        self.assertEqual(g.stock['coins'],0)
        with self.assertRaises(ValueError):
            g.buy_gold(1,econ.GOLD_GOAL)

    def test_capture(self):
        packet = bytes.fromhex('9C25 6000 8000 0000 0000 0000 0000 000E 0000 0000 00EE 01C2 0100')
        self.assertEqual(decode(packet), dict(distance_m=128, incline=0, speed_kmh=.96,
                                              elapsed_s=494, steps=450, tail_hex='c20100'))
        with self.assertRaises(ValueError):
            decode(packet[:6])

    def cell(self, pos):
        return self.g.stock['cells'][str(pos)]

    def walk(self, metres):
        self.sim.control(dict(add=metres), 0)

    def test_walk_time(self):
        def check(now, session, total):
            pad = self.g.snapshot(now)['pad']
            self.assertEqual((pad['session_elapsed_s'], pad.get('elapsed_s')), (session, total))
        self.sim.control(dict(speed=1), 0)
        self.sim.control(dict(speed=0), 1500)
        self.sim.tick(5000)
        check(5000, 1, 1)
        self.g.new_walk()
        check(5000, 0, 1)
        self.sim.control(dict(speed=1), 5000)
        self.sim.control(dict(connected=False), 7000)
        check(7000, 2, None)
        self.sim.control(dict(connected=True), 12000)
        self.sim.tick(13000)
        check(13000, 3, 9)

    def test_chest_overflow_history(self):
        g = self.g
        self.walk(180)
        g.empty_chest(28, 0)
        self.assertEqual(self.cell(28)['overflow_earned'], 2 * econ.overflow_price('coal'))
        for _ in range(17):
            self.assertTrue(g.deliver(g.stock, self.cell(28), 'iron'))
        g.move(28, 29, 'B')
        restored = Game(Store(self.path))
        chest = restored.stock['cells']['29']
        expected = 2 * econ.overflow_price('coal') + econ.overflow_price('iron')
        self.assertEqual(chest['overflow_earned'], expected)
        self.assertEqual(chest['earned'], expected + 16 * econ.overflow_price('coal'))

    def test_daily_walk_totals(self):
        g = self.g
        self.walk(2)
        g.sync_day(100, 11000)
        self.sim.control(dict(speed=3.6), 0)
        self.sim.tick(10000)
        g.new_walk()
        self.sim.tick(11000)
        def totals(game, prefix):
            pad = game.snapshot(11000)['pad']
            return tuple(pad[prefix + k] for k in ('distance_m', 'elapsed_s', 'steps'))
        self.assertEqual(totals(g, 'previous_'), (12, 10, 24))
        self.assertEqual(totals(g, 'today_'), (1, 1, 2))
        g.checkpoint()
        restored = Game(Store(self.path))
        Simulator(restored, 0).control(dict(add=3), 0)
        restored.sync_day(101, 50000)
        restored.sync_day(101, 50000)
        self.assertEqual(totals(restored, 'today_'), (4, 1, 8))
        self.assertEqual(totals(restored, 'previous_'), (12, 10, 24))
        restored.sync_day(103, 50000)
        self.assertEqual(totals(restored, 'today_'), (0, 0, 0))
        self.assertEqual(totals(restored, 'previous_'), (4, 1, 8))
        self.assertEqual(totals(restored, 'lifetime_'), (16, 11, 32))

    def test_previous_active_day_across_power_cycles(self):
        g = self.g
        g.sync_day(100, 86400000)
        self.walk(20)
        self.assertNotIn('previous_day', g.snapshot(0)['pad'])
        g.checkpoint()
        # Boot after two days off and start walking before opening the UI.
        g = Game(Store(self.path))
        Simulator(g, 0).control(dict(add=7), 0)
        g.sync_day(103, 86400000)
        pad = g.snapshot(0)['pad']
        self.assertEqual((pad['previous_day'], pad['previous_distance_m'],
                          pad['today_distance_m']), (100, 20, 7))
        # Leave the board on through multiple inactive midnights.
        for day in (1, 2, 5):
            pad = g.snapshot(day * 86400000)['pad']
            self.assertEqual((pad['previous_day'], pad['previous_distance_m'],
                              pad['previous_steps'], pad['today_distance_m']), (103, 7, 14, 0))
        g.checkpoint()
        g = Game(Store(self.path))
        g.sync_day(111, 86400000)
        Simulator(g, 0).control(dict(add=8), 0)
        pad = g.snapshot(0)['pad']
        self.assertEqual((pad['previous_day'], pad['previous_distance_m'],
                          pad['today_distance_m']), (103, 7, 8))

    def test_walk_reboot(self):
        def check(game, session, lifetime):
            pad = game.snapshot(0)['pad']
            for prefix, expected in [('session_', session), ('lifetime_', lifetime)]:
                self.assertEqual(tuple(pad[prefix + k] for k in
                                       ('distance_m', 'elapsed_s', 'steps')), expected)

        self.sim.control(dict(speed=3.6), 0)
        self.sim.tick(12000)
        self.g.checkpoint()
        g = Game(Store(self.path))
        check(g, (12, 12, 24), (12, 12, 24))
        sim = Simulator(g, 0)
        sim.control(dict(add=3), 0)
        check(g, (15, 12, 30), (15, 12, 30))
        g.new_walk()
        g.checkpoint()
        g = Game(Store(self.path))
        check(g, (0, 0, 0), (15, 12, 30))
        g.link('connected')
        for n in (500, 500, 503):
            g.receive(bytes.fromhex('0120') + n.to_bytes(3, 'little'), 0)
        g.checkpoint()
        check(Game(Store(self.path)), (0, 0, 3), (15, 12, 33))

    def test_step_counter(self):
        g = Game(Store(self.path))
        def reading(n):
            g.receive(bytes.fromhex('0120') + n.to_bytes(3, 'little'), 0)
        g.link('connected')
        self.assertIsNone(g.snapshot(0)['pad']['session_steps'])
        reading(999)
        reading(1000)
        g.receive(bytes.fromhex('00000000'), 0)
        reading(1000)
        reading(1004)
        self.assertEqual(g.snapshot(0)['pad']['session_steps'], 5)
        g.new_walk()
        reading(1006)
        self.assertEqual(g.session_steps, 2)
        g.link('connected')
        reading(1235)
        self.assertEqual(g.session_steps, 2)
        self.assertNotIn('steps', decode(bytes.fromhex('0100010203')))
        self.assertNotIn('steps', decode(bytes.fromhex('01200102')))

    def test_example_and_recovery(self):
        g = self.g
        self.walk(160)
        self.walk(33)
        self.assertEqual((self.cell(28)['coal'], g.stock['coins']), (16,30))
        g.stock['coins'] = 500
        g.buy(28, 'B', 0)
        g.buy(28, 'B', 0)
        self.assertEqual(g.stock['coins'], 0)
        self.walk(7)
        self.assertEqual(self.cell(28)['coal'], 17)
        g.checkpoint()
        restored = Game(Store(self.path))
        self.assertEqual(restored.stock, g.stock)
        self.assertIsNone(restored.base)
        Path(self.path+'0').write_text('[5,2,')
        fallback = Game(Store(self.path))
        self.assertEqual(fallback.stock['cells']['28']['coal'], 16)
        self.assertEqual(fallback.stock['cells']['16']['progress'], 300)


    def test_session(self):
        self.sim.control(dict(speed=3.6, incline=0), 0)
        self.sim.tick(9000)
        g = self.g
        self.assertEqual(g.fields['incline'], 0)
        g.receive(bytes.fromhex('00006400'), 9001)
        self.assertEqual(g.base, 9)
        self.assertTrue(g.snapshot(15000)['pad']['stale'])
        self.sim.tick(10000)
        self.sim.tick(10000)
        self.assertEqual(g.session, 10)
        self.sim.control(dict(connected=False), 11000)
        self.sim.control(dict(connected=True), 21000)
        self.assertEqual(g.session, 11)
        self.sim.distance = 0
        self.sim.tick(21000)
        self.assertEqual(g.session, 0)
        self.sim.tick(30000)
        self.assertEqual(self.cell(28)['coal'], 2)

    def test_replay(self):
        path = self.path+'.jsonl'
        Path(path).write_text(''.join(json.dumps(dict(t_ms=t, hex='0500'+d.to_bytes(3,'little').hex()))+'\n'
                                     for t,d in enumerate([100,120,120,150,183])))
        asyncio.run(replay(self.g, lambda: 100, path, 100))
        self.assertEqual(self.g.session, 83)
        self.assertEqual(self.cell(28)['coal'], 8)
        self.assertEqual(self.g.stock['coins'], 0)

    def test_independent_chests(self):
        self.developed()
        self.cell(28)['level'] = 1
        self.walk(1000)
        self.walk(30)
        self.g.stock['coins'] = 3500
        g = self.g
        g.build(29, 'E', '.')
        self.power(29)
        g.build(30, 'B', '.')
        self.cell(30)['level'] = 1
        self.cell(30).update(coal=95)
        self.walk(4)
        self.assertEqual(self.cell(28)['coal'], 99)
        self.assertEqual(self.cell(29)['cargo'], 'coal')
        self.assertEqual(self.cell(30)['coal'], 95)
        self.walk(1)
        self.assertEqual(self.cell(30)['coal'], 96)
        self.walk(25)
        self.assertEqual(self.cell(30)['sold'], 1)
        self.assertEqual(self.cell(28)['sold'], 3)
        self.assertEqual(self.cell(30)['earned'], 10)
        self.assertEqual(g.stock['coins'], 1510)
        g.checkpoint()
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_blocked_belt_and_shop(self):
        self.developed()
        g = self.g
        self.walk(60)
        g.stock['coins'] = 1500
        g.build(29, 'E', '.')
        self.power(29)
        self.walk(10)
        self.assertEqual(self.cell(29)['progress'], 500)
        self.assertEqual(self.cell(29)['delivered'], 0)
        g.stock['coins'] = 3499
        with self.assertRaises(ValueError):
            g.build(30, '$', '.')
        g.stock['coins'] = 3500
        g.build(30, '$', '.')
        self.assertEqual(g.stock['coins'], 100)
        self.assertEqual(self.cell(29)['cargo'], '')
        self.assertEqual(Game(Store(self.path)).stock, g.stock)
        self.walk(1)
        self.assertEqual(g.stock['coins'], 100)
        self.assertEqual(self.cell(30)['sold'], 1)

    def test_move_preserves_chest_stock_and_clears_belt(self):
        self.developed()
        g = self.g
        g.move(28, 40, 'B')
        self.assertEqual(g.stock['coins'], 0)
        g.move(40, 28, 'B')
        g.add_funds(100000)
        g.buy(28, 'B', 0)
        self.walk(200)
        g.build(29, 'E', '.')
        self.power(29)
        self.walk(3)
        g.buy(29, 'E', 0)
        self.assertEqual(self.cell(29)['cargo'], 'coal')
        self.assertGreater(self.cell(29)['progress'], 0)
        self.assertGreater(self.cell(28)['coal'], 0)
        coins = g.stock['coins']
        for pos, dest, tile in ((29, 13, 'E'), (28, 14, 'B')):
            before = self.cell(pos).copy()
            if tile == 'E':
                before.update(cargo='', progress=0)
            g.move(pos, dest, tile)
            self.assertNotIn(str(pos), g.stock['cells'])
            self.assertEqual(g.stock['tiles'][pos], '.')
            self.assertEqual(g.stock['tiles'][dest], tile)
            self.assertEqual(self.cell(dest), before)
        self.assertEqual(g.stock['coins'], coins)
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_moved_blocked_belt_does_not_sell_old_cargo(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        self.walk(80)
        g.build(29, 'E', '.')
        self.power(29)
        g.build(31, '$', '.')
        self.walk(5)
        coins = g.stock['coins']
        with self.assertRaises(ValueError):
            g.move(29, 31, 'E')
        self.assertEqual(self.cell(29)['cargo'], 'coal')
        g.move(29, 30, 'E')
        self.assertEqual(self.cell(30)['cargo'], '')
        self.assertEqual(self.cell(30)['progress'], 0)
        self.assertEqual(self.cell(31)['sold'], 0)
        self.assertEqual(g.stock['coins'], coins)

    def test_move_shop_clears_blocked_cargo(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        self.walk(80)
        g.build(29, 'E', '.')
        self.power(29)
        g.build(31, '$', '.')
        self.walk(5)
        coins = g.stock['coins']
        g.move(31, 30, '$')
        self.assertEqual(self.cell(29)['cargo'], '')
        self.assertEqual(self.cell(30)['sold'], 1)
        g.move(30, 31, '$')
        self.assertEqual(self.cell(31)['sold'], 1)
        self.assertEqual(g.stock['coins'], coins + self.cell(31)['earned'])

    def test_invalid_moves_do_not_change_layout(self):
        g = self.g
        g.add_funds(100000)
        g.build(29, 'E', '.')
        before = json.dumps(g.stock)
        for args in ((16, 48, 'C'), (21, 22, 'I'), (28, 16, 'B'),
                     (28, 29, 'B'), (29, 35, 'E'), (30, 31, '.'),
                     (28, 31, '$'), (28, -1, 'B'), (28, 84, 'B'),
                     (28, 28, 'B'), (28, True, 'B'), (None, 31, 'B')):
            with self.assertRaises(ValueError):
                g.move(*args)
            self.assertEqual(json.dumps(g.stock), before)

    def test_placement_clears_finished_queue(self):
        self.developed()
        g = self.g
        self.walk(100)
        g.stock['coins'] = 5000
        g.build(29, 'E', '.')
        self.power(29)
        g.build(30, 'S', '.')
        self.walk(10)
        self.assertEqual(self.cell(29)['progress'], 500)
        self.assertEqual(self.cell(30)['progress'], 500)
        before = self.cell(28)['coal']
        g.build(42, 'B', '.')
        self.assertEqual(self.cell(42)['coal'], 1)
        self.assertEqual(self.cell(30)['cargo'], 'coal')
        self.assertEqual(self.cell(30)['progress'], 0)
        self.assertEqual(self.cell(29)['cargo'], '')
        self.assertEqual(self.cell(28)['coal'], before)
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_placement_does_not_finish_partial_cargo(self):
        self.developed()
        self.walk(80)
        self.g.stock['coins'] = 3500
        self.g.build(29, 'E', '.')
        self.power(29)
        self.walk(4)
        self.g.build(30, 'B', '.')
        self.assertEqual(self.cell(29)['progress'], 400)
        self.assertEqual(self.cell(30)['coal'], 0)
        self.walk(1)
        self.assertEqual(self.cell(30)['coal'], 1)

    def test_belt_tiers_and_incline(self):
        self.developed()
        self.walk(50)
        self.g.stock['coins'] = 200000
        self.g.build(29, 'E', '.')
        self.power(29)
        self.g.build(30, 'B', '.')
        self.walk(5)
        self.g.buy(29, 'E', 0)
        self.walk(5)
        self.assertEqual(self.cell(29)['delivered'], 4)
        self.g.buy(29, 'E', 1)
        self.walk(5)
        self.assertEqual(self.cell(29)['delivered'], 6)  # supply limited
        self.assertEqual(self.cell(29)['cargo'], '')
        self.sim.control(dict(incline=9, add=10), 0)
        self.assertEqual(self.cell(16)['progress'], 400)
        self.assertEqual(self.g.session, 75)
        with self.assertRaises(ValueError):
            self.sim.control(dict(incline=10), 0)

    def test_from_coal_to_power_ii(self):
        g = self.g
        self.walk(660)
        g.buy(28,'B',0)
        for distance in (1000,1000,340):
            self.walk(distance)
        g.build(29,'E','.')
        for distance in (1000,1000,1000,500):
            self.walk(distance)
        g.build(30,'$','.')
        self.power(29)
        self.walk(500)
        self.assertEqual(g.stock['coins'], 10000)
        g.move(30,31,'$')
        g.build(30,'R','.')
        uid = self.cell(30)['uid']
        g.buy(30,'R',0)
        with self.assertRaises(ValueError):
            g.configure(30,uid,'power2')
        g.configure(30,uid,'iron_mining')
        self.power(16)
        self.walk(1000)
        self.power(29)
        self.walk(500)
        self.assertEqual(self.cell(30)['coal'], 100)
        self.power(30)
        for distance in (1000,1000,1000,218):
            self.walk(distance)
        self.assertTrue(self.cell(21)['locked'])
        self.walk(1)
        self.assertFalse(self.cell(21)['locked'])
        self.assertEqual(g.session,11719)
        g.build(33,'B','.')
        g.build(45,'S','.')
        g.move(30,57,'R')
        g.buy(33,'B',0)
        g.configure(57,uid,'power2')
        for batch, amount in enumerate((100,100,50)):
            self.power(21)
            self.walk(amount*10)
            self.power(45)
            self.walk(amount*5)
            self.assertEqual(self.cell(57)['iron'],amount)
            self.power(57)
            if batch < 2:
                for metres in (1000,1000,472):
                    self.walk(metres)
                self.assertEqual(self.cell(57)['progress'],247200*(batch+1))
                self.assertEqual(self.cell(57)['iron'],0)
            else:
                self.walk(1000)
                self.walk(235)
        self.assertEqual(g.slots(),1)
        self.walk(1)
        self.assertEqual(g.slots(),2)
        self.assertEqual(g.session,21649)
        self.power(16)
        self.assertEqual(len(g.stock['power']),2)
        self.assertEqual(Game(Store(self.path)).slots(),2)


    def test_forge_from_both_mines_to_shop(self):
        self.developed()
        g = self.g
        g.add_funds(1000000)
        for pos, tile in [(33, 'B'), (32, 'W'), (29, 'E'), (30, 'E'),
                          (31, 'F'), (43, 'S'), (55, '$')]:
            g.build(pos, tile, '.')
        self.power(21,32,29,31,43)
        self.walk(29)
        self.assertEqual(self.cell(31)['progress'], 900)
        g.checkpoint()
        restored = Game(Store(self.path))
        self.assertEqual(restored.stock, g.stock)
        self.walk(1)
        self.assertEqual(self.cell(43)['cargo'], 'iron_bar')
        self.walk(5)
        self.assertEqual(self.cell(55)['earned'], 500)
        self.walk(100)
        self.assertEqual(self.cell(55)['sold'], 11)
        sim = Simulator(restored, 0)
        for _ in range(106):
            sim.control(dict(add=1), 0)
        self.assertEqual(restored.stock, g.stock)

    def test_forge_stockpiles_while_blocked_and_releases_to_chest(self):
        self.developed()
        g = self.g
        g.add_funds(1000000)
        g.build(54, 'F', '.')
        g.buy(54,'F',0)
        g.build(28, '.', 'B')  # Isolate the balance from starting chest overflow.
        self.power(54)
        forge = self.cell(54)
        balance = g.stock['coins']
        for _ in range(101):
            self.assertTrue(g.deliver(g.stock, forge, 'iron'))
        self.walk(30)
        self.assertEqual((forge['iron'], forge['progress']), (100, 0))
        self.assertFalse(g.deliver(g.stock, forge, 'iron_bar'))
        for _ in range(5):
            g.deliver(g.stock, forge, 'coal')
        self.walk(50)
        for _ in range(97):
            self.assertTrue(g.deliver(g.stock, forge, 'coal'))
        self.walk(100)
        self.assertEqual((forge['bars'], forge['ready'], forge['coal'], forge['iron']), (1, 1, 100, 99))
        self.assertEqual((forge['sold'], forge['earned']), (2, 30))
        self.assertEqual(g.stock['coins'], balance + 30)
        g.checkpoint()
        self.assertEqual(Game(Store(self.path)).stock, g.stock)
        g.move(54, 55, 'F')
        g.build(56, 'B', '.')
        self.assertEqual(self.cell(56)['iron_bar'], 1)
        self.walk(40)
        self.assertEqual(self.cell(56)['iron_bar'], 5)
        self.assertEqual(self.cell(55)['ready'], 0)
        before = g.stock['coins']
        g.empty_chest(56, 0)
        self.assertEqual(g.stock['coins'] - before, 250)
        g.build(55, '.', 'F')
        self.assertEqual(g.stock['coins'] - before, 250 + 131400)

    def test_one_time_chest_resize(self):
        from resize_chests import resize_chests
        g = self.g
        self.developed()
        g.add_funds(1000000)
        for pos, tile in [(30,'B'), (32,'B'), (35,'B'), (42,'R')]:
            g.build(pos,tile,'.')
        for pos in (28,30,32):
            g.buy(pos,'B',0)
        g.buy(32,'B',1)
        g.buy(42,'R',0)
        self.walk(730)
        g.checkpoint()
        balance = g.stock['coins']
        self.assertEqual(resize_chests(self.path), 2)
        g = Game(Store(self.path))
        view = g.snapshot(0)['factory']['cells']
        self.assertEqual([view[k]['capacity'] for k in ('28','30','32','35','42')],
                         [16,16,250,16,100])
        self.assertEqual(view['28']['count'],73)
        g.advance(1000)
        self.assertEqual(g.stock['coins'],balance+10)
        g.buy(28,'B',0)
        self.assertEqual(resize_chests(self.path),0)
        self.assertEqual(Game(Store(self.path)).stock,g.stock)

    def test_resize_older_save_and_skip_missing_save(self):
        from resize_chests import resize_chests
        self.assertEqual(resize_chests(self.path),0)
        slot = Path(self.path+'1')
        self.assertFalse(slot.exists())
        slot.write_text('invalid')
        with self.assertRaises(ValueError):
            resize_chests(self.path)
        old = initial()
        del old['storage_base']
        old['cells']['28']['coal'] = 100
        slot.write_text(json.dumps([5,1,old]))
        self.assertEqual(resize_chests(self.path),1)
        view = Game(Store(self.path)).snapshot(0)['factory']['cells']['28']
        self.assertEqual((view['count'],view['capacity']),(100,16))
        self.assertEqual(json.loads(slot.read_text())[2],old)

    def test_board_save_cleanup(self):
        from unittest.mock import patch
        import cleanup_saves
        with patch.object(cleanup_saves.os, 'remove', side_effect=FileNotFoundError(2,'gone')) as remove:
            cleanup_saves.remove_old_saves()
        self.assertEqual([c.args[0] for c in remove.call_args_list],
                         ['/factory.save0','/factory.save1','/factory.save4-0','/factory.save4-1'])


    def test_cleanup_keeps_current_slots_and_unrelated_files(self):
        from unittest.mock import patch
        import cleanup_saves
        root = Path(self.path).parent
        keep = {'factory.save5-0','factory.save5-1','settings.py','factory.save4-0.backup'}
        for name in keep | {'factory.save0','factory.save4-1'}:
            (root/name).touch()
        with patch.object(cleanup_saves.os,'remove',lambda name:(root/name.lstrip('/')).unlink()):
            cleanup_saves.remove_old_saves()
            cleanup_saves.remove_old_saves()
        self.assertEqual({p.name for p in root.iterdir()},keep)

    def test_forge_storage_upgrades(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 10000000
        g.build(54, 'F', '.')
        self.cell(54).update(coal=10, iron=10)
        for level, capacity in enumerate((100, 250, 500, 1000, 2500, 5000, 10000)):
            view = g.snapshot(0)['factory']['cells']['54']
            self.assertEqual(view['next_capacity'], capacity)
            before = g.stock['coins']
            g.buy(54, 'F', level)
            g.buy(54, 'F', level)
            self.assertEqual(g.stock['coins'], before - view['price'])
            self.assertEqual(g.snapshot(0)['factory']['cells']['54']['capacity'], capacity)
            for item in ('coal', 'iron'):
                g.deliver(g.stock, self.cell(54), item)
                self.assertEqual(self.cell(54)[item], 11 + level)
        self.assertIsNone(g.snapshot(0)['factory']['cells']['54']['price'])
        self.assertEqual(Game(Store(self.path)).stock['cells']['54']['level'], 7)

    def test_mines_and_iron(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 200000
        g.build(33, 'B', '.')
        self.walk(10)
        self.assertEqual(self.cell(33)['iron'], 0)
        self.power(21)
        g.buy(16, 'C', 0)
        self.walk(60)
        self.assertEqual(self.cell(33)['iron'], 6)
        self.assertEqual(self.cell(33)['earned'], 0)
        self.assertEqual(self.cell(16)['depth'], 10)
        self.assertEqual(self.cell(21)['depth'], 6)
        self.assertEqual(g.stock['coins'], 189500)

    def test_dismantle_and_pause(self):
        g = self.g
        for args in [(0,'W','.'),(11,'E','.'),(16,'.','C'),(21,'.','I'),(3,'Z','.')]:
            with self.assertRaises(ValueError):
                g.build(*args)
        self.walk(6)
        g.build(28, '.', 'B')
        self.walk(10)
        self.assertEqual(self.cell(16)['progress'], 600)
        self.assertEqual(g.stock['coins'], 450)
        g.add_funds(1000)
        g.build(15, 'B', '.')
        self.walk(4)
        self.assertEqual(self.cell(15)['coal'], 1)
        self.assertNotIn('28', g.stock['cells'])

    def test_refunds_and_rotation(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        g.build(29, 'E', '.')
        g.build(29, 'S', 'E')
        self.assertEqual(g.stock['coins'], 98500)
        g.build(29, '.', 'S')
        g = Game(Store(self.path))
        self.assertEqual(g.stock['coins'], 99850)
        g.add_funds(100000)
        g.build(30, 'B', '.')
        g.buy(30, 'B', 0)
        g.buy(30, 'B', 1)
        g.buy(30,'B',2)
        view = g.snapshot(0)['factory']['cells']['30']
        self.assertEqual((view['capacity'], view['next_capacity']), (500, 1000))
        self.assertEqual(view['refund'], 135900)
        g.build(30, '.', 'B')
        self.assertEqual(g.stock['coins'], 184750)

    def test_shop_and_upgraded_belt_refunds(self):
        self.developed()
        g = self.g
        g.add_funds(1000000)
        g.build(30, '$', '.')
        g.build(30, '.', '$')
        self.assertEqual(g.stock['coins'], 999650)
        g.build(29, 'E', '.')
        g.buy(29, 'E', 0)
        g.buy(29, 'E', 1)
        g.build(29, '.', 'E')
        self.assertEqual(g.stock['coins'], 988000)

    def test_first_storage_upgrade_from_overflow(self):
        self.sim.control(dict(speed=1.6*1.609344, incline=2), 0)
        self.sim.tick(768000)
        self.assertEqual(self.g.stock['coins'], 490)
        with self.assertRaises(ValueError):
            self.g.buy(28,'B',0)
        self.sim.tick(769000)
        self.assertEqual(self.g.stock['coins'], 500)
        self.g.buy(28,'B',0)
        self.assertEqual(self.g.stock['coins'], 0)
        self.assertEqual(self.cell(28)['coal'], 16)

    def test_first_purchases_at_one_mph(self):
        self.sim.control(dict(speed=1.609344), 0)
        for second in range(1, 16001):
            self.sim.tick(second*1000)
            if self.cell(28)['level'] == 0 and self.g.stock['coins'] >= 500:
                self.assertEqual(second, 1477)
                self.g.buy(28,'B',0)
            if self.g.stock['tiles'][29] == '.':
                if self.g.stock['coins'] >= 1500:
                    self.assertEqual(second, 6711)
                    self.g.build(29, 'E', '.')
            elif self.g.stock['coins'] >= 3500:
                self.assertEqual(second, 14541)
                self.g.build(30, '$', '.')
                self.assertEqual(self.cell(30)['earned'], 0)
                break
        else:
            self.fail('Shop never affordable')

    def test_efficiency_gates_and_independent_storage(self):
        g = self.g
        g.stock['coins'] = 4000000
        g.buy(16,'C',0)
        with self.assertRaisesRegex(ValueError,'Mine efficiency'):
            g.buy(16,'C',1)
        g.stock['tech'].extend(['iron_mining','mine3'])
        g.buy(16,'C',1)
        for pos,tile,branch in [(52,'F','smelting'),(53,'A','assembly')]:
            g.build(pos,tile,'.')
            uid = self.cell(pos)['uid']
            g.buy_efficiency(pos,uid,0)
            with self.assertRaisesRegex(ValueError,'efficiency'):
                g.buy_efficiency(pos,uid,1)
            g.stock['tech'].append(branch+'3')
            g.buy_efficiency(pos,uid,1)
            self.assertEqual(self.cell(pos)['level'],0)
            self.assertEqual(self.cell(pos)['efficiency'],2)
            self.assertIn(branch+'3',econ.RESEARCH[branch+'4']['requires'])
            before = g.stock['coins']
            g.buy_efficiency(pos,uid,1)
            self.assertEqual(before,g.stock['coins'])
            g.build(pos,'.',tile)
            self.assertEqual(g.stock['coins']-before,
                             (econ.BUILD_COSTS['forge' if tile=='F' else 'assembly_machine']
                              + sum(econ.MINE_UPGRADES[:2]))*90//100)

    def test_processor_speed_and_toy_sales(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 4000000
        for pos,tile in [(52,'F'),(53,'B'),(56,'A'),(57,'E'),(58,'$')]:
            g.build(pos,tile,'.')
        self.power(52,56,57)
        for pos in (52,56):
            g.buy_efficiency(pos,self.cell(pos)['uid'],0)
        g.configure(56,self.cell(56)['uid'],'steel_toy')
        self.cell(52).update(iron=3,coal=3)
        self.cell(56)['steel_gear'] = 6
        self.walk(20)
        self.assertEqual(self.cell(53)['iron_bar'],3)
        self.assertEqual(self.cell(56)['bars'],3)
        self.walk(5)
        self.assertEqual(self.cell(58)['earned'],3*econ.PRICES['steel_toy'])

    def test_splitter_placement_rotation_and_reload(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 2999
        with self.assertRaisesRegex(ValueError,'Insufficient funds'):
            g.build(29,'E','.',splitter=True)
        g.stock['coins'] = 3000
        g.build(29,'E','.',splitter=True)
        g.build(29,'S','E')
        g.move(29,30,'S')
        saved = Game(Store(self.path))
        self.assertTrue(saved.stock['cells']['30']['splitter'])
        self.assertEqual(saved.stock['coins'],0)
        saved.build(30,'.','S')
        self.assertEqual(saved.stock['coins'],2700)

    def test_splitter_fairness_blockage_and_power(self):
        g = self.g
        g.add_funds(100000)
        with self.assertRaisesRegex(ValueError,'splitter'):
            g.build(29,'E','.',splitter=True)
        self.developed()
        before = g.stock['coins']
        g.build(29,'E','.',splitter=True)
        self.assertEqual(before-g.stock['coins'],3000)
        for pos,tile in [(30,'E'),(31,'$'),(41,'S'),(53,'$')]:
            g.build(pos,tile,'.')
        self.power(29)
        self.assertEqual(g.units[41],g.units[29])
        self.cell(28)['coal'] = 16
        g.assign(g.units[16],False)
        self.walk(45)
        self.assertEqual([self.cell(i)['sold'] for i in (31,53)],[4,4])
        g.build(53,'.','$')
        self.walk(40)
        self.assertEqual(self.cell(41)['cargo'],'coal')
        self.assertEqual(self.cell(31)['sold'],11)
        before = g.stock['coins']
        g.build(29,'.','E')
        self.assertEqual(g.stock['coins']-before,2700)
        g.build(29,'E','.')
        with self.assertRaisesRegex(ValueError,'Unknown recipe'):
            g.configure(29,self.cell(29)['uid'],'splitter')
        self.assertNotEqual(g.units[41],g.units[29])

    def test_all_mine_rates(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 200000000
        for level, expected in enumerate((10, 15, 20, 30, 40, 60, 80, 120, 160, 240)):
            if level:
                g.buy(16, 'C', level-1)
            before = self.cell(16)['depth']
            self.walk(100)
            self.assertEqual(self.cell(16)['depth'] - before, expected)
        self.assertIsNone(g.snapshot(0)['factory']['cells']['16']['price'])

    def test_batched_with_bend(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 200000
        for i,t in [(29,'E'),(30,'S'),(42,'B'),(43,'E'),(44,'B')]:
            g.build(i,t,'.')
        g.buy(44,'B',0)
        self.power(29,43)
        g.buy(29,'E',0)
        g.buy(16,'C',0)
        other = Game(Store(self.path))
        for _ in range(100):
            other.advance(127)
        g.advance(12700)
        self.assertEqual(g.stock, other.stock)
        self.assertEqual(self.cell(44)['coal'], 17)

    def test_reset(self):
        g = self.g
        g.stock['coins'] = 200000
        g.build(29, 'E', '.')
        g.build(30, 'B', '.')
        g.buy(30, 'B', 0)
        self.walk(31)
        g.reset_inventory()
        self.assertEqual(g.stock, initial())
        self.assertEqual((g.session, g.session_steps), (0, 0))
        self.assertEqual(g.status, 'connected')
        self.assertFalse(g.dirty)
        for slot in ('0', '1'):
            self.assertFalse(Path(self.path + slot).exists())
        self.assertEqual(Game(Store(self.path)).stock, initial())
        self.walk(10)
        self.assertEqual(self.cell(28)['coal'], 1)
        self.assertEqual(g.session, 10)
        g.checkpoint()
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_large_capacity(self):
        self.developed()
        g = self.g
        g.stock['coins'] = 5000000
        for level in range(7):
            g.buy(28, 'B', level)
        g.advance(10100 * 1000)
        self.assertEqual(self.cell(28)['coal'], 10000)

    def test_signal_samples(self):
        from types import SimpleNamespace
        from unittest.mock import Mock

        class Scanner:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                pass

            async def __aiter__(self):
                yield SimpleNamespace(device='other', rssi=-20)
                yield SimpleNamespace(device='pad', rssi=-64)

        scan = Mock(return_value=Scanner())
        asyncio.run(sample_pad_signal(self.g, lambda: 2000, 'pad', scan))
        asyncio.run(sample_pad_signal(self.g, lambda: 7000, 'missing', scan))
        pad = self.g.snapshot(9000)['pad']
        self.assertEqual((pad['rssi'], pad['signal_age_s']), (-64, 7))
        self.assertEqual(pad['status'], 'connected')
        wlan = Mock()
        wlan.status.side_effect = [-68, -53, OSError()]
        for now in (1000, 6000, 11000):
            main.sample_wifi(wlan, now)
        self.assertEqual((main.wifi_rssi, main.wifi_seen), (-53, 6000))

    def test_chest_sale_and_blocked_iron(self):
        self.developed()
        g = self.g
        g.add_funds(100000)
        g.build(29, 'W', '.')
        self.power(29)
        self.walk(53)
        # Iron cannot enter a full coal chest, even as an overflow sale.
        self.cell(29).update(cargo='iron', progress=500)
        before = g.stock['coins']
        self.walk(1)
        self.assertEqual(self.cell(29)['cargo'], 'iron')
        self.assertEqual(g.stock['coins'], before)
        self.assertEqual(g.snapshot(0)['factory']['cells']['28']['payout'], 50)
        g.empty_chest(28, 0)
        self.assertEqual(g.stock['coins'], before + 50)
        self.assertEqual(self.cell(28)['iron'], 1)
        self.assertEqual(self.cell(28)['coal'], 0)
        self.assertEqual(self.cell(29)['cargo'], '')
        self.assertEqual(Game(Store(self.path)).stock, g.stock)
        with self.assertRaises(ValueError):
            g.empty_chest(28, 0)
        self.assertEqual(self.cell(28)['iron'], 1)
        self.walk(6)
        self.assertEqual(self.cell(16)['progress'], 1000)
        g.empty_chest(28, 1)
        self.assertEqual(g.stock['coins'], before + 70)
        self.walk(1)
        self.assertEqual(self.cell(28)['coal'], 1)

    def test_drained_and_future_materials(self):
        self.developed()
        g = self.g
        self.walk(10)
        g.add_funds(100000)
        g.build(29, 'E', '.')
        self.power(29)
        self.walk(1)
        chest = self.cell(28)
        self.assertEqual(chest['coal'], 0)
        self.assertFalse(g.deliver(g.stock, chest, 'motor'))
        g.empty_chest(28, 0)
        self.assertTrue(g.deliver(g.stock, self.cell(28), 'motor'))
        self.assertFalse(g.deliver(g.stock, self.cell(28), 'coal'))
        before = g.stock['coins']
        g.empty_chest(28, 1)
        self.assertEqual(g.stock['coins'] - before, 2000)

    def test_timed_work_with_coarse_distance(self):
        import struct
        g = Game(Store(self.path), use_pad_time=True)
        g.link('connected')
        def reading(t, meters, now, speed=289):
            packet = struct.pack('<HH', 0x40c, speed) + meters.to_bytes(3, 'little')
            g.receive(packet + struct.pack('<hhH', 20, 0, t), now)
        def work():
            mine = g.stock['cells']['16']
            return mine['depth'] * 1000 + mine['progress']
        for t in range(41):
            reading(t, 16*(t//20), t*1000)
            self.assertEqual(work(), 289*t*120//360)
            reading(t, 16*(t//20), t*1000+400)
            self.assertEqual(work(), 289*t*120//360)
        self.assertEqual(g.session, 32)
        before = work()
        reading(41, 32, 41000, 0)
        reading(42, 32, 42000)
        reading(50, 48, 50000)
        g.link('disconnected')
        g.link('connected')
        reading(51, 48, 51000)
        reading(0, 0, 52000)
        self.assertEqual(work(), before)
        reading(1, 0, 53000)
        self.assertEqual(work(), before + 96)

    def test_mine_readings_at_two_percent_incline(self):
        self.sim.control(dict(speed=2.89, incline=2), 0)
        for meters in range(1, 10):
            now = meters * 1250
            self.sim.tick(now)
            self.sim.tick(now + 100)
            snapshot = self.g.snapshot(now + 150)
            mine = snapshot['factory']['cells']['16']
            self.assertEqual((mine['depth'], mine['progress']), divmod(120*meters, 1000))
            pad = snapshot['pad']
            self.assertEqual(pad['packet_age_ms'], 50)
            self.assertEqual(pad['distance_delta_m'], 1)
            self.assertEqual(pad['distance_age_ms'], 150)
        self.sim.control(dict(add=4), now + 200)
        self.assertEqual(self.g.snapshot(now + 200)['pad']['distance_delta_m'], 4)
        self.g.link('disconnected')
        self.assertIsNone(self.g.snapshot(now + 300)['pad']['distance_age_ms'])

    def test_loop_busy_fallback(self):
        from unittest.mock import Mock, patch
        queue = Mock()
        wait = queue.wait_io_event
        wait.return_value = 7
        with patch.object(main, 'clock', side_effect=[0, 20, 100, 110, 180]):
            meter = main.LoopMeter(queue)
            self.assertEqual(queue.wait_io_event(0), 7)
            queue.wait_io_event(100)
            queue.wait_io_event(80)
            self.assertEqual(meter.sample(200), 25)
            self.assertEqual(meter.sample(400), 100)
            self.assertEqual(wait.call_count, 3)

    def test_cpu_sampling(self):
        from unittest.mock import patch

        def sample(idle, game):
            return None, [(1, 'IDLE0', 0, 0, idle), (2, 'mp_task', 0, 1, game)]

        readings = [sample(0xfffffff0, 100), sample(59, 125), sample(59, 225),
                    sample(59, 225), sample(None, None), OSError()]
        with patch.object(main, 'cpu_previous', None), patch.object(main, 'cpu_percent', None), \
             patch.object(main, 'idf_task_info', side_effect=readings):
            for expected in (None, 25, 100, None, None, None):
                main.sample_cpu()
                self.assertEqual(main.cpu_percent, expected)

    def test_board_temperature(self):
        from unittest.mock import Mock, patch
        sensor = Mock(side_effect=[43, OSError('sensor unavailable'), 0])
        with patch.object(main, 'BOARD', True), patch.object(main, 'chip_c', None), \
             patch.object(main, 'mcu_temperature', sensor), \
             patch.object(main, 'machine', Mock(freq=lambda: 160000000), create=True), \
             patch.object(main.gc, 'mem_free', lambda: 90000, create=True), \
             patch.object(main, 'flash_space', return_value=(10000,20000)):
            for expected in (43, None, 0):
                main.sample_temperature()
                self.assertEqual(main.stats()['chip_c'],expected)
                self.assertEqual(main.stats()['chip_c'],expected)
            self.assertEqual(sensor.call_count,3)
            main.mcu_temperature = None
            main.sample_temperature()
            self.assertIsNone(main.stats()['chip_c'])
        self.assertNotIn('chip_c', main.stats())

    def test_storage_report(self):
        from unittest.mock import patch
        dirs = {'/': [('lib', 0x4000, 0), ('factory.py', 0x8000, 0, 400),
                      ('factory.save5-0', 0x8000, 0, 101), ('factory.save5-1', 0x8000, 0, 102),
                      ('index.html', 0x8000, 0, 500), ('misc', 0x8000, 0, 200)],
                '/lib/': [('aioble.py', 0x8000, 0, 1200)]}
        with patch.object(main, 'game', self.g, create=True), \
             patch.object(main.os, 'ilistdir', dirs.get, create=True), \
             patch.object(main.os, 'statvfs', return_value=(4096, 512, 200, 100)):
            report = main.storage_report()
        self.assertEqual(report, dict(free=51200, total=102400, code=400,
                                     web=500, saves=203, libraries=1200, other=200,
                                     files=6, writes=0))

    def test_save_file_count(self):
        for _ in range(100):
            self.walk(100)
            self.g.checkpoint()
        files = list(Path(self.path).parent.iterdir())
        self.assertEqual(len(files), 2)
        self.assertLess(sum(p.stat().st_size for p in files), 2048)

    def test_http(self):
        main.game, main.sim, main.mode, main.revision = self.g, self.sim, 'Simulator', 0

        class Output:
            data = b''
            def write(self, chunk):
                self.data += chunk
            async def drain(self):
                pass

        async def call(path, body=None, status=200):
            reader, writer = asyncio.StreamReader(), Output()
            payload = json.dumps(body) if body else ''
            method = 'POST' if body else 'GET'
            reader.feed_data((f'{method} {path} HTTP/1.1\r\nContent-Type: application/json\r\n'
                              'X-Walk-Day: 21000,60000000\r\n'
                              f'Content-Length: {len(payload)}\r\n\r\n{payload}').encode())
            reader.feed_eof()
            await main.request(reader, writer)
            header, data = writer.data.split(b'\r\n\r\n')
            self.assertEqual(int(header.split()[1]), status)
            if path in main.ASSETS:
                self.assertEqual(data, Path(main.ASSETS[path][0]).read_bytes())
            else:
                return json.loads(data)

        async def run():
            for path in main.ASSETS:
                await call(path)
            await call('/api/pad', dict(action='enable', pin='123456'), 400)
            self.assertNotIn('treadmill', await call('/api/state'))
            self.assertEqual(main.game.day, 21000)
            buy = dict(pos=28, tile='B', level=0, price=0)
            await call('/api/upgrade', buy, 400)
            await call('/api/upgrade', dict(id='unknown'), 400)
            await call('/api/cash', dict(units=100000))
            a,b = await asyncio.gather(call('/api/upgrade', buy), call('/api/upgrade', buy))
            self.assertEqual(a['factory'], b['factory'])
            self.assertEqual(a['factory']['coins'], 99500)
            self.assertEqual(a['factory']['cells']['28']['capacity'], 100)
            await call('/api/cash', dict(units=100000))
            await call('/api/sim', dict(add=80))
            belt = dict(pos=29, tile='E', previous='.')
            belt_state = await call('/api/build', belt)
            await call('/api/build', belt)
            await call('/api/power',dict(uid=belt_state['factory']['cells']['29']['unit'], on=True))
            await call('/api/build', dict(pos=30, tile='B', previous='.'))
            sale = await call('/api/sim', dict(add=10))
            self.assertEqual(sale['factory']['cells']['30']['coal'], 2)
            await call('/api/empty', dict(pos=29, serial=0), 400)
            result = await call('/api/empty', dict(pos=30, serial=0))
            self.assertEqual(result['factory']['cells']['30']['count'], 0)
            self.assertEqual(result['factory']['coins'], sale['factory']['coins'] + 20)
            await call('/api/empty', dict(pos=30, serial=0), 400)
            moved = await call('/api/move', dict(pos=30, dest=54, tile='B'))
            self.assertEqual(moved['factory']['tiles'][54], 'B')
            await call('/api/move', dict(pos=16, dest=52, tile='C'), 400)
            await call('/api/walk', {'reset':True})
            self.assertEqual((await call('/api/state'))['pad']['session_distance_m'], 0)
            await call('/api/reset', dict(confirm=False), 400)
            result = await call('/api/reset', dict(confirm=True))
            self.assertEqual(set(result['factory']['cells']), {'16', '21', '49', '28', '83'})
            self.assertEqual(result['factory']['cells']['28']['coal'], 0)
            self.assertEqual(result['pad']['steps'], 0)
            self.assertEqual(result['controls'], dict(speed=0, incline=0))
            await call('/api/slots',dict(count=3))
            self.assertEqual((await call('/api/state'))['factory']['slots'],3)
            await call('/api/cash', dict(units=-1), 400)
            for units in (100, 1000, 100000, 1000000):
                result = await call('/api/cash', dict(units=units))
            self.assertEqual(result['factory']['coins'], 1101100)
            self.assertEqual(Game(Store(self.path)).stock['coins'], 1101100)
            main.sim = None
            main.hardware_debug = True
            try:
                self.g.receive(bytes.fromhex('00006000'), 200)
                result = await call('/api/cash', dict(units=100000))
                self.assertTrue(result['debug'])
                self.assertNotIn('controls', result)
                self.assertEqual(result['factory']['coins'], 1201100)
                await call('/api/sim', dict(speed=0), 400)
                await call('/api/reset', dict(confirm=False), 400)
                cleared = await call('/api/reset', dict(confirm=True))
                self.assertEqual(cleared['factory']['coins'], 0)
                self.assertEqual(self.g.fields['speed_kmh'], .96)
                self.assertEqual(cleared['pad']['status'], 'connected')
            finally:
                main.hardware_debug = False
            self.assertFalse((await call('/api/state'))['debug'])
            await call('/api/slots',dict(count=2),400)
            self.assertEqual((await call('/api/state'))['factory']['slots'],1)
            await call('/api/cash', dict(units=100000), 400)
            await call('/api/reset', dict(confirm=True), 400)
        asyncio.run(run())


if __name__ == '__main__':
    unittest.main()
