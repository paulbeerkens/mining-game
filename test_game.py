import asyncio
import json
import tempfile
import unittest
from pathlib import Path
import main
from factory import Game, Store, decode, initial
from inputs import Simulator, replay, sample_pad_signal


class Tests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = folder.name + '/save'
        self.g = Game(Store(self.path))
        self.sim = Simulator(self.g, 0)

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

    def test_step_counter(self):
        g = self.g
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
        self.assertEqual(g.stock['tiles'][49:52], 'CB.')
        self.walk(53)
        self.assertEqual((self.cell(50)['coal'], g.stock['coins'], self.cell(49)['progress']), (5,0,300))
        self.walk(30)
        self.assertEqual(g.stock['coins'], 30)
        self.walk(1000)
        self.walk(1000)
        self.walk(470)
        self.assertEqual(g.stock['coins'], 2500)
        g.buy(50, 'B', 0)
        g.buy(50, 'B', 0)
        self.assertEqual(g.stock['coins'], 0)
        self.walk(7)
        self.assertEqual(self.cell(50)['coal'], 6)
        g.checkpoint()
        restored = Game(Store(self.path))
        self.assertEqual(restored.stock, g.stock)
        self.assertIsNone(restored.base)
        Path(self.path+'0').write_text('[4,2,')
        fallback = Game(Store(self.path))
        self.assertEqual(fallback.stock['cells']['50']['coal'], 5)
        self.assertEqual(fallback.stock['cells']['49']['progress'], 300)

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
        self.assertEqual(self.cell(50)['coal'], 2)

    def test_replay(self):
        path = self.path+'.jsonl'
        Path(path).write_text(''.join(json.dumps(dict(t_ms=t, hex='0500'+d.to_bytes(3,'little').hex()))+'\n'
                                     for t,d in enumerate([100,120,120,150,183])))
        asyncio.run(replay(self.g, lambda: 100, path, 100))
        self.assertEqual(self.g.session, 83)
        self.assertEqual(self.g.stock['coins'], 30)

    def test_independent_chests(self):
        self.walk(80)
        self.g.stock['coins'] = 3500
        g = self.g
        g.build(51, 'E', '.')
        g.build(52, 'B', '.')
        self.walk(4)
        self.assertEqual(self.cell(50)['coal'], 4)
        self.assertEqual(self.cell(51)['cargo'], 'coal')
        self.assertEqual(self.cell(52)['coal'], 0)
        self.walk(1)
        self.assertEqual(self.cell(52)['coal'], 1)
        self.walk(25)
        self.assertEqual(self.cell(52)['sold'], 1)
        self.assertEqual(self.cell(50)['sold'], 3)
        self.assertEqual(self.cell(52)['earned'], 10)
        self.assertEqual(g.stock['coins'], 1510)
        g.checkpoint()
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_blocked_belt_and_shop(self):
        g = self.g
        self.walk(60)
        g.stock['coins'] = 1500
        g.build(51, 'E', '.')
        self.walk(10)
        self.assertEqual(self.cell(51)['progress'], 500)
        self.assertEqual(self.cell(51)['delivered'], 0)
        g.stock['coins'] = 3499
        with self.assertRaises(ValueError):
            g.build(52, '$', '.')
        g.stock['coins'] = 3500
        g.build(52, '$', '.')
        self.assertEqual(g.stock['coins'], 100)
        self.assertEqual(self.cell(51)['cargo'], '')
        self.assertEqual(Game(Store(self.path)).stock, g.stock)
        self.walk(1)
        self.assertEqual(g.stock['coins'], 100)
        self.assertEqual(self.cell(52)['sold'], 1)

    def test_move_preserves_chest_stock_and_clears_belt(self):
        g = self.g
        g.move(50, 38, 'B')
        self.assertEqual(g.stock['coins'], 0)
        g.move(38, 50, 'B')
        g.add_funds(100000)
        g.buy(50, 'B', 0)
        self.walk(200)
        g.build(51, 'E', '.')
        self.walk(3)
        g.buy(51, 'E', 0)
        self.assertEqual(self.cell(51)['cargo'], 'coal')
        self.assertGreater(self.cell(51)['progress'], 0)
        self.assertGreater(self.cell(50)['coal'], 0)
        coins = g.stock['coins']
        for pos, dest, tile in ((51, 13, 'E'), (50, 14, 'B')):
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
        g = self.g
        g.add_funds(100000)
        self.walk(80)
        g.build(51, 'E', '.')
        g.build(53, '$', '.')
        self.walk(5)
        coins = g.stock['coins']
        with self.assertRaises(ValueError):
            g.move(51, 53, 'E')
        self.assertEqual(self.cell(51)['cargo'], 'coal')
        g.move(51, 52, 'E')
        self.assertEqual(self.cell(52)['cargo'], '')
        self.assertEqual(self.cell(52)['progress'], 0)
        self.assertEqual(self.cell(53)['sold'], 0)
        self.assertEqual(g.stock['coins'], coins)

    def test_move_shop_clears_blocked_cargo(self):
        g = self.g
        g.add_funds(100000)
        self.walk(80)
        g.build(51, 'E', '.')
        g.build(53, '$', '.')
        self.walk(5)
        coins = g.stock['coins']
        g.move(53, 52, '$')
        self.assertEqual(self.cell(51)['cargo'], '')
        self.assertEqual(self.cell(52)['sold'], 1)
        g.move(52, 53, '$')
        self.assertEqual(self.cell(53)['sold'], 1)
        self.assertEqual(g.stock['coins'], coins + self.cell(53)['earned'])

    def test_invalid_moves_do_not_change_layout(self):
        g = self.g
        g.add_funds(100000)
        g.build(51, 'E', '.')
        before = json.dumps(g.stock)
        for args in ((49, 48, 'C'), (21, 22, 'I'), (50, 49, 'B'),
                     (50, 51, 'B'), (51, 59, 'E'), (52, 53, '.'),
                     (50, 53, '$'), (50, -1, 'B'), (50, 84, 'B'),
                     (50, 50, 'B'), (50, True, 'B'), (None, 53, 'B')):
            with self.assertRaises(ValueError):
                g.move(*args)
            self.assertEqual(json.dumps(g.stock), before)

    def test_placement_clears_finished_queue(self):
        g = self.g
        self.walk(100)
        g.stock['coins'] = 5000
        g.build(51, 'E', '.')
        g.build(52, 'S', '.')
        self.walk(10)
        self.assertEqual(self.cell(51)['progress'], 500)
        self.assertEqual(self.cell(52)['progress'], 500)
        before = self.cell(50)['coal']
        g.build(64, 'B', '.')
        self.assertEqual(self.cell(64)['coal'], 1)
        self.assertEqual(self.cell(52)['cargo'], 'coal')
        self.assertEqual(self.cell(52)['progress'], 0)
        self.assertEqual(self.cell(51)['cargo'], '')
        self.assertEqual(self.cell(50)['coal'], before)
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_placement_does_not_finish_partial_cargo(self):
        self.walk(80)
        self.g.stock['coins'] = 3500
        self.g.build(51, 'E', '.')
        self.walk(4)
        self.g.build(52, 'B', '.')
        self.assertEqual(self.cell(51)['progress'], 400)
        self.assertEqual(self.cell(52)['coal'], 0)
        self.walk(1)
        self.assertEqual(self.cell(52)['coal'], 1)

    def test_belt_tiers_and_incline(self):
        self.walk(50)
        self.g.stock['coins'] = 200000
        self.g.build(51, 'E', '.')
        self.g.build(52, 'B', '.')
        self.walk(5)
        self.g.buy(51, 'E', 0)
        self.walk(5)
        self.assertEqual(self.cell(51)['delivered'], 4)
        self.g.buy(51, 'E', 1)
        self.walk(5)
        self.assertEqual(self.cell(51)['delivered'], 6)  # supply limited
        self.assertEqual(self.cell(51)['cargo'], '')
        self.sim.control(dict(incline=9, add=10), 0)
        self.assertEqual(self.cell(49)['progress'], 400)
        self.assertEqual(self.g.session, 75)
        with self.assertRaises(ValueError):
            self.sim.control(dict(incline=10), 0)

    def test_coal_and_iron_sales_progression(self):
        g = self.g
        self.walk(1000)
        self.walk(550)
        g.build(51, 'E', '.')  # 1,550 m
        for distance in (1000, 1000, 1000, 510):
            self.walk(distance)
        g.build(52, '$', '.')  # 5,060 m
        self.walk(1000)
        self.walk(1000)
        self.walk(1000)
        self.walk(214)
        with self.assertRaisesRegex(ValueError, 'Insufficient funds'):
            g.buy(21, 'I', 0, True)
        self.walk(1)
        self.assertEqual(g.session, 8275)
        g.buy(21, 'I', 0, True)
        self.assertEqual(g.stock['coins'], 0)

        self.walk(50)
        g.build(33, 'B', '.')  # 8,325 m
        self.assertEqual(g.stock['coins'], 0)
        self.walk(140)
        g.build(45, 'S', '.')  # 8,465 m
        self.walk(289)
        with self.assertRaisesRegex(ValueError, 'Insufficient funds'):
            g.build(57, '$', '.')
        self.walk(1)
        g.build(57, '$', '.')
        self.assertEqual(g.session, 8755)
        self.assertEqual(self.cell(33)['earned'], 740)
        self.assertEqual(self.cell(57)['earned'], 200)

        # Both shops keep selling for just under three miles at 1 mph.
        for distance in (1000, 1000, 1000, 1000, 814):
            self.walk(distance)
        with self.assertRaisesRegex(ValueError, 'Insufficient funds'):
            g.build(54, 'F', '.')
        self.walk(1)
        g.build(54, 'F', '.')
        self.assertEqual(g.session, 13570)
        self.assertEqual(g.stock['coins'], 40)

    def test_forge_from_both_mines_to_shop(self):
        g = self.g
        g.add_funds(1000000)
        g.buy(21, 'I', 0, True)
        for pos, tile in [(33, 'B'), (45, 'S'), (57, 'W'), (56, 'W'), (55, 'W'),
                          (51, 'E'), (52, 'E'), (53, 'E'), (54, 'F'), (66, 'S'), (78, '$')]:
            g.build(pos, tile, '.')
        self.walk(39)
        self.assertEqual(self.cell(54)['progress'], 900)
        g.checkpoint()
        restored = Game(Store(self.path))
        self.assertEqual(restored.stock, g.stock)
        self.walk(1)
        self.assertEqual(self.cell(66)['cargo'], 'iron_bar')
        self.walk(5)
        self.assertEqual(self.cell(78)['earned'], 500)
        self.walk(100)
        self.assertEqual(self.cell(78)['sold'], 11)
        for _ in range(106):
            restored.advance(100)
        self.assertEqual(restored.stock, g.stock)

    def test_forge_stockpiles_while_blocked_and_releases_to_chest(self):
        g = self.g
        g.add_funds(1000000)
        g.build(54, 'F', '.')
        g.build(50, '.', 'B')  # Isolate the balance from starting chest overflow.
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
        self.assertEqual(g.stock['coins'] - before, 250 + 130950)

    def test_legacy_forge_preserves_excess_stock(self):
        state = initial()
        state['tiles'] = state['tiles'][:54] + 'F' + state['tiles'][55:]
        state['cells']['54'] = dict(coal=1250, iron=100, progress=0, bars=0, ready=0)
        Path(self.path+'1').write_text(json.dumps([4, 1, state]))
        g = Game(Store(self.path))
        forge = g.stock['cells']['54']
        self.assertEqual((forge['level'], forge['coal']), (0, 1250))
        g.deliver(g.stock, forge, 'coal')
        self.assertEqual((forge['coal'], forge['earned']), (1250, 10))
        g.advance(1000)
        self.assertEqual(forge['coal'], 1249)

    def test_forge_storage_upgrades(self):
        g = self.g
        g.stock['coins'] = 10000000
        g.build(54, 'F', '.')
        self.cell(54).update(coal=100, iron=100)
        for level, capacity in enumerate((250, 500, 1000, 2500, 5000, 10000)):
            view = g.snapshot(0)['factory']['cells']['54']
            self.assertEqual(view['next_capacity'], capacity)
            before = g.stock['coins']
            g.buy(54, 'F', level)
            g.buy(54, 'F', level)
            self.assertEqual(g.stock['coins'], before - view['price'])
            self.assertEqual(g.snapshot(0)['factory']['cells']['54']['capacity'], capacity)
            for item in ('coal', 'iron'):
                g.deliver(g.stock, self.cell(54), item)
                self.assertEqual(self.cell(54)[item], 101 + level)
        self.assertIsNone(g.snapshot(0)['factory']['cells']['54']['price'])
        self.assertEqual(Game(Store(self.path)).stock['cells']['54']['level'], 6)

    def test_mines_and_iron(self):
        g = self.g
        g.stock['coins'] = 200000
        g.build(33, 'B', '.')
        self.walk(10)
        self.assertEqual(self.cell(33)['iron'], 0)
        g.buy(21, 'I', 0, True)
        g.buy(21, 'I', 0, True)
        g.buy(49, 'C', 0)
        self.walk(60)
        self.assertEqual(self.cell(33)['iron'], 5)
        self.assertEqual(self.cell(33)['earned'], 20)
        self.assertEqual(self.cell(49)['depth'], 10)
        self.assertEqual(self.cell(21)['depth'], 6)
        self.assertEqual(g.stock['coins'], 156870)

    def test_dismantle_and_pause(self):
        g = self.g
        for args in [(0,'W','.'),(11,'E','.'),(49,'.','C'),(21,'.','I'),(3,'Z','.')]:
            with self.assertRaises(ValueError):
                g.build(*args)
        self.walk(6)
        g.build(50, '.', 'B')
        self.walk(10)
        self.assertEqual(self.cell(49)['progress'], 600)
        self.assertEqual(g.stock['coins'], 450)
        g.add_funds(1000)
        g.build(37, 'B', '.')
        self.walk(4)
        self.assertEqual(self.cell(37)['coal'], 1)
        self.assertNotIn('50', g.stock['cells'])

    def test_refunds_and_rotation(self):
        g = self.g
        g.add_funds(100000)
        g.build(51, 'E', '.')
        g.build(51, 'S', 'E')
        self.assertEqual(g.stock['coins'], 98500)
        g.build(51, '.', 'S')
        g = Game(Store(self.path))
        self.assertEqual(g.stock['coins'], 99850)
        g.build(52, 'B', '.')
        g.buy(52, 'B', 0)
        g.buy(52, 'B', 1)
        view = g.snapshot(0)['factory']['cells']['52']
        self.assertEqual((view['capacity'], view['next_capacity']), (25, 50))
        self.assertEqual(view['refund'], 7200)
        g.build(52, '.', 'B')
        self.assertEqual(g.stock['coins'], 99050)

    def test_shop_and_upgraded_belt_refunds(self):
        g = self.g
        g.add_funds(1000000)
        g.build(51, '$', '.')
        g.build(51, '.', '$')
        self.assertEqual(g.stock['coins'], 999650)
        g.build(51, 'E', '.')
        g.buy(51, 'E', 0)
        g.buy(51, 'E', 1)
        g.build(51, '.', 'E')
        self.assertEqual(g.stock['coins'], 988000)

    def test_first_purchases_at_one_mph(self):
        self.sim.control(dict(speed=1.609344), 0)
        for second in range(1, 12001):
            self.sim.tick(second*1000)
            if self.g.stock['tiles'][51] == '.':
                if self.g.stock['coins'] >= 1500:
                    self.assertEqual(second, 3468)
                    self.g.build(51, 'E', '.')
            elif self.g.stock['coins'] >= 3500:
                self.assertEqual(second, 11319)
                self.g.build(52, '$', '.')
                self.assertEqual(self.cell(52)['earned'], 100)
                break
        else:
            self.fail('Shop never affordable')

    def test_all_mine_rates(self):
        g = self.g
        g.stock['coins'] = 200000000
        for level, expected in enumerate((10, 15, 20, 30, 40, 60, 80, 120, 160, 240)):
            if level:
                g.buy(49, 'C', level-1)
            before = self.cell(49)['depth']
            self.walk(100)
            self.assertEqual(self.cell(49)['depth'] - before, expected)
        self.assertIsNone(g.snapshot(0)['factory']['cells']['49']['price'])

    def test_batched_with_bend(self):
        g = self.g
        g.stock['coins'] = 200000
        for i,t in [(51,'E'),(52,'S'),(64,'B'),(65,'E'),(66,'B')]:
            g.build(i,t,'.')
        g.buy(51,'E',0)
        g.buy(49,'C',0)
        other = Game(Store(self.path))
        for _ in range(100):
            other.advance(127)
        g.advance(12700)
        self.assertEqual(g.stock, other.stock)
        self.assertEqual(self.cell(66)['coal'], 5)

    def test_reset(self):
        g = self.g
        g.stock['coins'] = 200000
        g.build(51, 'E', '.')
        g.build(52, 'B', '.')
        g.buy(52, 'B', 0)
        g.buy(21, 'I', 0, True)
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
        self.assertEqual(self.cell(50)['coal'], 1)
        self.assertEqual(g.session, 10)
        g.checkpoint()
        self.assertEqual(Game(Store(self.path)).stock, g.stock)

    def test_large_capacity(self):
        g = self.g
        g.stock['coins'] = 5000000
        for level in range(10):
            g.buy(50, 'B', level)
        g.advance(10100 * 1000)
        self.assertEqual(self.cell(50)['coal'], 10000)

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
        g = self.g
        g.add_funds(100000)
        g.build(51, 'W', '.')
        self.walk(53)
        # Iron cannot enter a full coal chest, even as an overflow sale.
        self.cell(51).update(cargo='iron', progress=500)
        before = g.stock['coins']
        self.walk(1)
        self.assertEqual(self.cell(51)['cargo'], 'iron')
        self.assertEqual(g.stock['coins'], before)
        self.assertEqual(g.snapshot(0)['factory']['cells']['50']['payout'], 50)
        g.empty_chest(50, 0)
        self.assertEqual(g.stock['coins'], before + 50)
        self.assertEqual(self.cell(50)['iron'], 1)
        self.assertEqual(self.cell(50)['coal'], 0)
        self.assertEqual(self.cell(51)['cargo'], '')
        self.assertEqual(Game(Store(self.path)).stock, g.stock)
        with self.assertRaises(ValueError):
            g.empty_chest(50, 0)
        self.assertEqual(self.cell(50)['iron'], 1)
        self.walk(6)
        self.assertEqual(self.cell(49)['progress'], 1000)
        g.empty_chest(50, 1)
        self.assertEqual(g.stock['coins'], before + 70)
        self.walk(1)
        self.assertEqual(self.cell(50)['coal'], 1)

    def test_drained_and_future_materials(self):
        g = self.g
        self.walk(10)
        g.add_funds(100000)
        g.build(51, 'E', '.')
        self.walk(1)
        chest = self.cell(50)
        self.assertEqual(chest['coal'], 0)
        self.assertFalse(g.deliver(g.stock, chest, 'motor'))
        g.empty_chest(50, 0)
        self.assertTrue(g.deliver(g.stock, self.cell(50), 'motor'))
        self.assertFalse(g.deliver(g.stock, self.cell(50), 'coal'))
        before = g.stock['coins']
        g.empty_chest(50, 1)
        self.assertEqual(g.stock['coins'] - before, 1500)

    def test_storage_report(self):
        from unittest.mock import patch
        dirs = {'/': [('lib', 0x4000, 0), ('factory.py', 0x8000, 0, 400),
                      ('factory.save4-0', 0x8000, 0, 101), ('factory.save4-1', 0x8000, 0, 102),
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
            buy = dict(pos=50, tile='B', level=0, price=0)
            await call('/api/upgrade', buy, 400)
            await call('/api/upgrade', dict(id='unknown'), 400)
            for distance in (1000, 1000, 550):
                await call('/api/sim', dict(add=distance))
            a,b = await asyncio.gather(call('/api/upgrade', buy), call('/api/upgrade', buy))
            self.assertEqual(a['factory'], b['factory'])
            self.assertEqual(a['factory']['coins'], 0)
            self.assertEqual(a['factory']['cells']['50']['capacity'], 10)
            await call('/api/cash', dict(units=100000))
            await call('/api/sim', dict(add=80))
            belt = dict(pos=51, tile='E', previous='.')
            await call('/api/build', belt)
            await call('/api/build', belt)
            await call('/api/build', dict(pos=52, tile='B', previous='.'))
            sale = await call('/api/sim', dict(add=10))
            self.assertEqual(sale['factory']['cells']['52']['coal'], 2)
            await call('/api/empty', dict(pos=51, serial=0), 400)
            result = await call('/api/empty', dict(pos=52, serial=0))
            self.assertEqual(result['factory']['cells']['52']['count'], 0)
            self.assertEqual(result['factory']['coins'], sale['factory']['coins'] + 20)
            await call('/api/empty', dict(pos=52, serial=0), 400)
            moved = await call('/api/move', dict(pos=52, dest=54, tile='B'))
            self.assertEqual(moved['factory']['tiles'][54], 'B')
            await call('/api/move', dict(pos=49, dest=52, tile='C'), 400)
            await call('/api/walk', {'reset':True})
            self.assertEqual((await call('/api/state'))['pad']['session_distance_m'], 0)
            await call('/api/reset', dict(confirm=False), 400)
            result = await call('/api/reset', dict(confirm=True))
            self.assertEqual(set(result['factory']['cells']), {'21', '49', '50'})
            self.assertEqual(result['factory']['cells']['50']['coal'], 0)
            self.assertEqual(result['pad']['steps'], 0)
            self.assertEqual(result['controls'], dict(speed=0, incline=0))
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
            await call('/api/cash', dict(units=100000), 400)
            await call('/api/reset', dict(confirm=True), 400)
        asyncio.run(run())


if __name__ == '__main__':
    unittest.main()
