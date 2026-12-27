"""Recorded capabilities and a fake 2AD9. No hardware writes."""
import asyncio
import tempfile
import unittest

from factory import Game, Store
from pad_control import PadControl, FEATURE, SPEED, GRADE, POINT, targets, speed_targets


class ReadOnly:
    def __init__(self, value):
        self.value = bytes.fromhex(value)

    async def read(self):
        return self.value


class ControlPoint:
    properties = 0x28
    response = None
    subscribed = False

    def __init__(self):
        self.writes = []

    async def subscribe(self, notify, indicate):
        self.subscribed = indicate and not notify

    async def write(self, payload, response, timeout_ms):
        assert self.subscribed and response and timeout_ms
        self.writes.append(payload)

    async def indicated(self, timeout_ms):
        if self.response == 'timeout':
            raise asyncio.TimeoutError
        return self.response or bytes((128, self.writes[-1][0], 1))


class PadTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.game = Game(Store(folder.name+'/game'))
        self.game.link('connected')
        self.now = 0
        self.game.receive(bytes.fromhex('0800 a000 1400 0000'), self.now)
        self.pad = PadControl(self.game, lambda: self.now, '123456')
        self.point = ControlPoint()
        self.chars = {POINT: self.point, FEATURE: ReadOnly('5c16000003000000'),
                      SPEED: ReadOnly('600083021000'), GRADE: ReadOnly('00005a000a00')}
        await self.pad.discover(self.chars)

    async def send_command(self, action, **data):
        return await self.pad.command(dict(action=action, token=self.pad.token, **data))

    async def enable(self):
        await self.send_command('enable', pin='123456')

    async def test_pinless_quiet_minimum_speed(self):
        from contextlib import redirect_stdout
        from io import StringIO
        out = StringIO()
        self.pad = PadControl(self.game, lambda: self.now, None)
        with redirect_stdout(out):
            await self.pad.discover(self.chars)
            self.pad.receive(bytes.fromhex('00006000'))
            self.assertFalse(self.pad.options()['require_pin'])
            with self.assertRaises(ValueError):
                await self.send_command('speed', target=129)
            await self.send_command('enable')
            await self.send_command('speed', target=self.pad.options()['speed'][1])
            for self.now, raw in [(1000, '6000'), (2000, '8000'), (16000, '8000')]:
                self.pad.receive(bytes.fromhex('0000' + raw))
                self.pad.options()
        self.assertEqual(out.getvalue(), "")
        self.assertIn("Verified by pad", self.pad.options()["message"])
        self.assertEqual(self.point.writes, [bytes.fromhex('00'), bytes.fromhex('028200')])

    async def test_no_automatic_writes_and_limits(self):
        self.assertEqual(self.point.writes, [])
        self.assertEqual(self.pad.options()['speed'], [129, 194])
        self.assertEqual(self.pad.options()['incline'], [10, 30])
        self.assertEqual(targets(640, self.pad.ranges['speed']), [624, None])
        self.assertEqual(targets(643, self.pad.ranges['speed']), [640, None])
        await self.enable()
        for target in (0, 161, 176, 192, 643, 800, None, '176'):
            with self.assertRaises(ValueError):
                await self.send_command('speed', target=target)
        self.assertEqual(self.point.writes, [b'\x00'])
        token = self.pad.token
        await self.send_command('speed', target=194)
        self.assertNotIn('speed', self.pad.options())
        with self.assertRaises(ValueError):
            await self.pad.command(dict(action='pause', token=token))
        self.now += 100
        self.game.receive(bytes.fromhex('0000 c100'), self.now)
        self.assertEqual(self.pad.options()['speed'], [161, 226])
        await self.send_command('incline', target=30)
        await self.send_command('pause')
        await self.send_command('stop')
        self.assertEqual(self.point.writes, [bytes.fromhex(h) for h in
                         ('00', '02c800', '031e00', '0802', '0801')])

    async def test_recorded_metric_rounding(self):
        limits = self.pad.ranges['speed']
        for raw, pair in [(96, [None, 129]), (193, [161, 226]), (225, [194, 258]),
                          (257, [226, 290]), (643, [612, None]), (112, [97, 129])]:
            self.assertEqual(speed_targets(raw, limits), pair)
        self.assertEqual(speed_targets(160, (100, 600, 10)), [150, 170])
        await self.enable()
        for target, actual in ((194,193), (226,225), (258,257), (226,225)):
            await self.send_command('speed', target=target)
            self.now += 100
            self.game.receive(bytes(2) + actual.to_bytes(2, 'little'), self.now)
            self.assertIn('Verified by pad', self.pad.options()['message'])
        self.assertEqual(self.point.writes[3], bytes.fromhex('020401'))

    async def test_urtm_speed_from_1_1_mph(self):
        self.pad.receive(bytes.fromhex('0000 b000'))
        await self.enable()
        await self.send_command('speed', target=self.pad.options()['speed'][1])
        self.assertEqual(self.point.writes[-1], bytes.fromhex('02c800'))
        self.now = 1000
        self.pad.receive(bytes.fromhex('0000 c100'))
        self.assertIn('Verified by pad', self.pad.options()['message'])

    async def test_urtm_wire_targets_up_and_down(self):
        await self.enable()
        speeds = [100, 130, 170, 200, 230, 260, 290, 330, 360,
                  390, 420, 460, 490, 520, 550, 580, 620, 643]
        for indices, direction in ((range(1, 18), 1), (range(16, -1, -1), 0)):
            for i in indices:
                self.now += 100
                start = i - 1 if direction else i + 1
                raw = int((6 + 2 * start) * 16.09344)
                self.pad.receive(bytes(2) + raw.to_bytes(2, 'little'))
                target = self.pad.options()['speed'][direction]
                await self.send_command('speed', target=target)
                self.assertEqual(self.point.writes[-1], b'\x02' + speeds[i].to_bytes(2, 'little'))
                self.now += 100
                measured = int((6 + 2 * i) * 16.09344)
                self.pad.receive(bytes(2) + measured.to_bytes(2, 'little'))
                self.assertIn('Verified by pad', self.pad.options()['message'])

    async def test_reported_one_tenth_shortfall(self):
        await self.enable()
        await self.send_command('speed', target=self.pad.options()['speed'][1])
        self.assertEqual(self.point.writes[-1], bytes.fromhex('02c800'))
        self.now = 1000
        self.pad.receive(bytes.fromhex('0000 b000'))
        self.assertTrue(self.pad.options()['waiting'])
        self.now = 10001
        self.pad.receive(bytes.fromhex('0000 b000'))
        status = self.pad.options()
        self.assertIn('measured 1.1 mph', status['message'])
        self.assertIn('Partial change from 1.0 mph', status['message'])
        self.assertFalse(status['enabled'])
        self.assertEqual(len(self.point.writes), 2)
        self.assertEqual(speed_targets(176, self.pad.ranges['speed']), [161, 194])

    async def test_low_speed_steps(self):
        self.game.receive(bytes.fromhex('0000 6000'), self.now)
        await self.enable()
        with self.assertRaises(ValueError):
            await self.send_command('speed', target=112)
        for speed in (129, 161, 129, 97):
            self.assertIn(speed, self.pad.options()['speed'])
            await self.send_command('speed', target=speed)
            self.now += 1000
            self.game.receive(bytes((0, 0, speed, 0)), self.now)
            state = self.pad.options()
            self.assertTrue(state['enabled'])
            self.assertIn('Verified by pad', state['message'])
        self.assertEqual(self.point.writes, [bytes.fromhex(h) for h in
                         ('00', '028200', '02aa00', '028200', '026400')])

    async def test_indication_timeout_diagnostic(self):
        self.point.response = 'timeout'
        with self.assertRaisesRegex(ValueError, 'enable: timed out waiting for FTMS indication'):
            await self.enable()
        self.assertFalse(self.pad.options()['enabled'])

    async def test_four_digit_pin_and_invalid_config(self):
        for pin in ('123', '1234567890123', 1234, '12ab'):
            pad = PadControl(self.game, lambda: self.now, pin)
            await pad.discover(self.chars)
            self.assertTrue(pad.options()['config_error'])
            with self.assertRaises(ValueError):
                await pad.command(dict(action='enable', pin=pin))
        self.assertEqual(self.point.writes, [])
        pad = PadControl(self.game, lambda: self.now, '0123')
        await pad.discover(self.chars)
        await pad.command(dict(action='enable', pin='0123'))
        self.assertTrue(pad.options()['enabled'])
        self.assertEqual(self.point.writes, [b'\x00'])

    async def test_bad_pin_and_lost_connection(self):
        with self.assertRaises(ValueError):
            await self.send_command('enable', pin='wrong')
        with self.assertRaises(ValueError):
            await self.send_command('pause')
        self.assertEqual(self.point.writes, [])
        self.now = 3100
        await self.enable()
        self.assertNotIn('token', self.pad.options())
        self.pad.disconnect()
        with self.assertRaises(ValueError):
            await self.send_command('stop')
        self.assertFalse(self.pad.options()['ready'])

    async def test_failed_confirmation_locks_without_retry(self):
        for response in (b'\x80\x08\x05', b'\x80\x02\x01'):
            self.point.response = None
            await self.enable()
            self.point.response = response
            with self.assertRaises(ValueError):
                await self.send_command('pause')
            self.assertFalse(self.pad.options()['enabled'])
            with self.assertRaises(ValueError):
                await self.send_command('pause')
        self.assertEqual(len(self.point.writes), 4)

    async def test_motion_without_indication(self):
        await self.enable()
        self.point.response = 'timeout'
        await self.send_command('speed', target=194)
        self.assertTrue(self.pad.options()['waiting'])
        with self.assertRaises(ValueError):
            await self.send_command('resume')
        self.now += 1000
        self.game.receive(bytes.fromhex('0000 c100'), self.now)
        status = self.pad.options()
        self.assertIn('1.93 km/h', status['message'])
        self.assertTrue(status['hold'])
        self.assertNotIn('waiting', status)
        with self.assertRaises(ValueError):
            await self.send_command('speed', target=226)
        self.point.response = None
        await self.send_command('resume')
        self.assertFalse(self.pad.options()['hold'])
        self.point.response = 'timeout'
        await self.send_command('stop')
        self.now += 1000
        self.game.receive(bytes.fromhex('0000 0000'), self.now)
        self.assertIn('Belt stopped', self.pad.options()['message'])
        self.assertEqual(self.point.writes, [bytes.fromhex(h) for h in
                         ('00', '02c800', '00', '0801')])

    async def test_no_reply_and_no_movement_expires(self):
        await self.enable()
        self.point.response = 'timeout'
        await self.send_command('stop')
        self.now += 10001
        self.game.receive(bytes.fromhex('0000 a000'), self.now)
        self.assertFalse(self.pad.options()['enabled'])
        with self.assertRaises(ValueError):
            await self.send_command('resume')
        self.assertEqual(len(self.point.writes), 2)

    async def test_missing_ranges_stationary_and_stale(self):
        del self.chars[GRADE]
        self.chars[SPEED] = ReadOnly('600083020000')
        await self.pad.discover(self.chars)
        self.assertNotIn('incline', self.pad.options())
        self.assertNotIn('speed', self.pad.options())
        self.chars[SPEED] = ReadOnly('600083021000')
        await self.pad.discover(self.chars)
        await self.enable()
        self.game.receive(bytes.fromhex('0000 0000'), 0)
        with self.assertRaises(ValueError):
            await self.send_command('speed', target=96)
        self.now = 5001
        with self.assertRaises(ValueError):
            await self.send_command('stop')
        self.assertFalse(self.pad.options()['enabled'])
        self.assertEqual(self.point.writes, [b'\x00'])

    async def test_unconfirmed_motion_and_stale_fields(self):
        await self.enable()
        await self.send_command('speed', target=194)
        for self.now in (9800, 10171):
            self.pad.receive(bytes.fromhex('0000 a000'))
        self.now = 10647
        status = self.pad.options()
        self.assertFalse(status['enabled'])
        self.assertIn('measured 1.0 mph (1.60 km/h)', status['message'])
        self.assertIn('Speed unchanged', status['message'])

        await self.enable()
        await self.send_command('speed', target=194)
        self.now += 10001
        self.pad.receive(bytes.fromhex('0000 c000'))
        self.assertFalse(self.pad.options()['enabled'])
        self.assertNotIn('incline', self.pad.options())
        self.assertEqual(len(self.point.writes), 4)

    async def confirmed_pause(self):
        await self.enable()
        await self.send_command('pause')
        with self.assertRaises(ValueError):
            await self.send_command('resume_belt')
        self.now += 500
        self.pad.receive(bytes.fromhex('00000000'))
        self.assertTrue(self.pad.options()['can_resume'])

    async def test_resume_after_pause(self):
        await self.confirmed_pause()
        await self.send_command('resume_belt')
        self.assertTrue(self.pad.options()['waiting'])
        self.now += 500
        self.pad.receive(bytes.fromhex('00006000'))
        self.assertIn('Belt moving', self.pad.options()['message'])
        with self.assertRaises(ValueError):
            await self.send_command('resume_belt')
        self.assertEqual(self.point.writes, [bytes.fromhex(h) for h in ('00','0802','07')])

    async def test_stop_cancels_resume(self):
        await self.confirmed_pause()
        await self.send_command('stop')
        self.now += 500
        self.pad.receive(bytes.fromhex('00000000'))
        with self.assertRaises(ValueError):
            await self.send_command('resume_belt')
        self.assertEqual(self.point.writes[-1], bytes.fromhex('0801'))

    async def test_stale_pause_cannot_resume(self):
        await self.confirmed_pause()
        self.now += 6000
        with self.assertRaises(ValueError):
            await self.send_command('resume_belt')
        self.pad.receive(bytes.fromhex('00000000'))
        await self.enable()
        with self.assertRaises(ValueError):
            await self.send_command('resume_belt')

    async def test_direct_speed_one_write(self):
        await self.enable()
        for invalid in (0, 300, 644, '322'):
            with self.assertRaises(ValueError):
                await self.send_command('set_speed', target=invalid)
        await self.send_command('set_speed', target=322)
        with self.assertRaises(ValueError):
            await self.send_command('set_speed', target=194)
        self.assertEqual(self.point.writes, [bytes.fromhex('00'), bytes.fromhex('024a01')])
        self.now += 1000
        self.pad.receive(bytes.fromhex('00004101'))
        self.assertIn('Verified by pad', self.pad.options()['message'])

    async def test_busy_and_expired(self):
        await self.enable()
        self.pad.busy = True
        with self.assertRaises(ValueError):
            await self.send_command('stop')
        self.pad.busy = False
        self.now = 120001
        self.game.receive(bytes.fromhex('0000 a000'), self.now)
        self.assertFalse(self.pad.options()['enabled'])
        self.assertEqual(self.point.writes, [b'\x00'])
