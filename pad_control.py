"""Manual FTMS control for the connected pad. No queued or automatic writes."""
import asyncio
import binascii
import os
import struct

from factory import RULES

POINT = 0x2AD9
FEATURE = 0x2ACC
SPEED = 0x2AD4
GRADE = 0x2AD5
DATA = 0x2ACD
WRITE_TIMEOUT = 1800
INDICATION_TIMEOUT = 3000
URTM_SPEED = (96, 643, 16)


# Absolute targets for the remote's 0.6 through 4.0 mph settings.
URTM_TARGETS = tuple(min(URTM_SPEED[1], (v * 1609344 + 99999) // 100000)
                     for v in range(6, 41, 2))


def speed_targets(current, limits):
    if limits != URTM_SPEED:
        return targets(current, limits)
    # Select the adjacent remote setting in tenths of mph. Repeated 0.16
    # km/h steps undershoot each mph boundary, e.g. 1.92 is only 1.193 mph.
    # One tenth mph is 16.09344 FTMS units. Round up once at the wire boundary.
    tenths = round(current / 16.09344)
    return [URTM_TARGETS[(v - 6) // 2]
            if v is not None else None for v in targets(tenths, (6, 40, 2))]


def describe(name, raw):
    if raw is None:
        return 'no fresh reading'
    if name == 'speed':
        return '%.1f mph (%.2f km/h)' % (raw / 160.9344, raw / 100)
    return '%.1f%%' % (raw / 10)


def targets(current, limits):
    """Adjacent valid grid points in the pad's integer wire units."""
    low, high, step = limits
    below = low + ((current - low - 1) // step) * step
    above = low + ((current - low) // step + 1) * step
    return [v if low <= v <= high else None for v in (below, above)]


class PadControl:
    def __init__(self, game, clock, pin):
        self.game = game
        self.clock = clock
        self.require_pin = pin is not None
        self.pin = pin if (isinstance(pin, str) and 4 <= len(pin) <= 12
                           and all('0' <= c <= '9' for c in pin)) else None
        self.retry_at = 0
        self.busy = False
        self.disconnect()

    def receive(self, packet):
        now = self.clock()
        self.game.receive(packet, now)
        if self.paused and self.reading('speed') != 0:
            self.paused = False

    def disconnect(self):
        self.paused = False
        self.point = self.token = None
        self.ranges = {}
        self.message = 'Waiting for pad'
        self.pending = None
        self.hold = False

    async def discover(self, chars):
        self.disconnect()
        point = chars.get(POINT)
        if point is None or point.properties & 0x28 != 0x28:
            self.message = 'Pad control unavailable'
            return
        # Failure to read a range disables only that target.
        try:
            raw = await chars[FEATURE].read()
            flags = struct.unpack('<II', raw)[1]
        except Exception:
            flags = 0
        for name, code, mask, fmt in (('speed', SPEED, 1, '<HHH'),
                                       ('incline', GRADE, 2, '<hhH')):
            if not flags & mask or code not in chars:
                continue
            try:
                raw = await chars[code].read()
                low, high, step = struct.unpack(fmt, raw)
                if low < high and 0 < step <= high - low:
                    self.ranges[name] = (low, high, step)
            except Exception as err:
                print('Pad range unavailable', name, err)
        await point.subscribe(notify=False, indicate=True)
        self.point = point
        self.message = 'Locked'

    def fresh(self, timestamp):
        return timestamp is not None and self.clock() - timestamp < RULES['stale_ms']

    def options(self):
        if self.require_pin and self.pin is None:
            return dict(ready=False, enabled=False, busy=False, config_error=True,
                        message='Set PAD_CONTROL_PIN in settings.py to 4–12 quoted digits.')
        g = self.game
        now = self.clock()
        ready = self.point is not None and g.status == 'connected' and self.fresh(g.last)
        if self.token and (not ready or now >= self.expires):
            self.token = self.pending = None
            self.hold = False
            self.message = 'Controls expired. Enable again.'
        result = dict(require_pin=self.require_pin, ready=ready, enabled=bool(self.token), busy=self.busy,
                      hold=self.hold, message=self.message)
        if not ready:
            return result
        if self.pending:
            action, target, previous, deadline, missing, initial = self.pending
            name = 'incline' if action == 'incline' else 'speed'
            key = 'incline' if name == 'incline' else 'speed_kmh'
            sample_time = g.field_times.get(key)
            fresh_sample = sample_time is not None and sample_time != previous
            actual = self.reading(name) if fresh_sample else None
            tolerance = 4 if action == 'speed' and self.ranges[name] == URTM_SPEED else 0
            if action == 'resume_belt':
                detail = 'Resume requested, measured %s.' % describe(name, actual)
                matched = actual is not None and actual > 0
            else:
                detail = 'Requested %s, measured %s.' % (describe(name, target), describe(name, actual))
                matched = actual is not None and abs(actual - target) <= tolerance
            # A late sample can describe current speed, but cannot confirm in time.
            if matched and sample_time <= deadline:
                self.pending = None
                if action == 'resume_belt':
                    detail = 'Belt moving at %s.' % describe(name, actual)
                elif action == 'pause' and initial and not missing:
                    self.paused = True
                    detail = 'Belt paused (0 mph).'
                elif action in ('pause', 'stop'):
                    detail = 'Belt stopped (0 mph).'
                self.message = result['message'] = detail + (
                    ' No %s. Re-enable to continue.' % missing if missing else ' Verified by pad.')
            elif now >= deadline:
                self.pending = self.token = None
                self.hold = False
                outcome = 'Unconfirmed.'
                if action == 'speed' and actual is not None and initial is not None:
                    if actual == initial:
                        outcome = 'Speed unchanged.'
                    elif min(initial, target) < actual < max(initial, target) and abs(actual - target) > tolerance:
                        outcome = 'Partial change from %s.' % describe(name, initial)
                self.message = result['message'] = detail + ' ' + outcome + ' Check console and enable again.'
                result.update(enabled=False, hold=False)
                return result
            else:
                result['waiting'] = True
                result['message'] = ('No %s. ' % missing if missing else 'Pad accepted command. ') + detail
                return result
        if self.hold:
            return result
        speed = self.reading('speed')
        if not speed:
            if speed is None or not self.token:
                self.paused = False
            result['can_resume'] = self.paused
            return result
        self.paused = False
        if self.ranges.get('speed') == URTM_SPEED:
            result['speed_choices'] = URTM_TARGETS
        for name, limits in self.ranges.items():
            value = self.reading(name)
            if value is not None:
                result[name] = speed_targets(value, limits) if name == 'speed' else targets(value, limits)
        return result

    def reading(self, name):
        key, scale = ('speed_kmh', 100) if name == 'speed' else ('incline', 10)
        if self.fresh(self.game.field_times.get(key)):
            return round(self.game.fields[key] * scale)
        return None

    async def command(self, data):
        if self.busy:
            raise ValueError('Another command is pending')
        options = self.options()
        if not options['ready']:
            raise ValueError('No live pad connection')
        action = data.get('action')
        target = data.get('target')
        if action == 'enable':
            if self.clock() < self.retry_at:
                raise ValueError('Wait before trying another PIN')
            if self.require_pin and data.get('pin') != self.pin:
                self.retry_at = self.clock() + 3000
                raise ValueError('Incorrect control PIN')
            self.token = self.pending = None
            self.hold = False
            payload = b'\x00'
        elif not self.token or data.get('token') != self.token:
            raise ValueError('Enable controls again')
        elif action == 'lock':
            self.token = self.pending = None
            self.hold = False
            self.message = 'Locked'
            return {}
        elif self.hold:
            if self.pending or action != 'resume':
                raise ValueError('Check pad and re-enable controls')
            payload = b'\x00'
        elif action == 'resume_belt':
            if not options.get('can_resume'):
                raise ValueError('Resume requires a confirmed pause')
            payload = b'\x07'
        elif action in ('pause', 'stop'):
            payload = b'\x08\x02' if action == 'pause' else b'\x08\x01'
        elif action in ('speed', 'set_speed', 'incline'):
            choices = options.get('speed_choices' if action == 'set_speed' else action, ())
            if action == 'set_speed':
                action = 'speed'
            if type(target) != int or target not in choices:
                raise ValueError('Target unavailable. Check current readings.')
            if action == 'speed' and target <= 0:
                raise ValueError('Use Stop to stop the belt')
            # URTM024 appears to discard hundredths before converting to mph.
            # Round only the wire command, keeping the measured target intact.
            wire_target = target
            if action == 'speed' and self.ranges['speed'] == URTM_SPEED:
                wire_target = min(URTM_SPEED[1], ((target + 9) // 10) * 10)
            payload = struct.pack('<BH' if action == 'speed' else '<Bh',
                                  2 if action == 'speed' else 3, wire_target)
        else:
            raise ValueError('Unknown pad command')

        self.busy = True
        point = self.point
        completed = False
        stage = 'write acknowledgement'
        key = 'incline' if action == 'incline' else 'speed_kmh'
        previous = self.game.field_times.get(key)
        initial = self.reading('speed') if action in ('speed', 'pause') else None
        self.paused = False
        if action in ('pause', 'stop'):
            target = 0
        try:
            missing = None
            try:
                await point.write(payload, response=True, timeout_ms=WRITE_TIMEOUT)
                stage = 'FTMS indication'
                reply = await point.indicated(timeout_ms=INDICATION_TIMEOUT)
            except asyncio.TimeoutError:
                if action in ('enable', 'resume'):
                    raise ValueError('%s: timed out waiting for %s. Check console.' % (action, stage))
                missing = stage
            if point is not self.point or not self.fresh(self.game.last):
                raise ValueError('Pad connection changed or readings went stale')
            if not missing and reply != bytes((0x80, payload[0], 1)):
                raise ValueError('%s: unexpected FTMS reply %s. Check console.' %
                                 (action, binascii.hexlify(reply).decode()))
            self.hold = bool(missing)
            if action in ('enable', 'resume'):
                self.message = 'Manual controls enabled'
            else:
                self.message = 'Waiting for pad reading.'
                self.pending = (action, target, previous, self.clock() + 10000, missing, initial)
            self.expires = self.clock() + 120000
            # Consume each authorization once. Never publish it in shared snapshots.
            self.token = binascii.hexlify(os.urandom(16)).decode()
            completed = True
            return dict(token=self.token, message=self.message)
        except ValueError:
            raise
        except Exception as err:
            print('FTMS', action, stage, repr(err))
            raise ValueError('%s: %s failed (%s). Check console.' %
                             (action, stage, type(err).__name__))
        finally:
            self.busy = False
            if not completed and point is self.point:
                self.token = self.pending = None
                self.hold = False
                self.message = 'Control lost. Check console and enable again.'
