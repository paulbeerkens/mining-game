import asyncio
import binascii
import json
import struct


class Simulator:
    def __init__(self, game, now):
        self.game = game
        self.reset(now)

    def reset(self, now):
        self.speed = self.incline = self.distance = self.elapsed_ms = 0
        self.previous = now
        self.game.link('connected')
        self.tick(now)

    def tick(self, now):
        if self.speed > 0:
            self.elapsed_ms += now - self.previous
        self.distance += (now-self.previous) * self.speed / 3600
        self.previous = now
        if self.game.status == 'connected':
            self.game.signal, self.game.seen = -58, now
            packet = struct.pack('<HH', 0x240c, round(self.speed*100))
            packet += int(self.distance).to_bytes(3, 'little')
            packet += struct.pack('<hhH', round(self.incline*10), 0, (self.elapsed_ms // 1000) % 65536)
            # Simulated half-metre steps for testing the pad counter.
            packet += (int(self.distance * 2) % (1 << 24)).to_bytes(3, 'little')
            self.game.receive(packet, now)

    def control(self, data, now):
        self.tick(now)
        for key, low, high in [('speed', 0, 24), ('incline', 0, 9), ('add', 0, 1000)]:
            value = data.get(key, 0)
            if type(value) not in (float, int) or not low <= value <= high:
                raise ValueError('Invalid ' + key)
        self.speed = data.get('speed', self.speed)
        self.incline = data.get('incline', self.incline)
        self.distance += data.get('add', 0)
        if 'connected' in data:
            self.game.link('connected' if data['connected'] else 'disconnected')
        self.tick(now)


async def replay(game, clock, path, rate):
    game.link('connected')
    start = clock()
    with open(path) as f:
        for line in f:
            row = json.loads(line)
            await asyncio.sleep(max(0, (row['t_ms']/rate - (clock()-start))/1000))
            game.receive(binascii.unhexlify(row['hex']), clock())
    game.status = 'replay complete'


async def sample_pad_signal(game, clock, target, scan):
    # Match the connected device even if passive advertisements omit its name.
    async with scan(2000, interval_us=100000, window_us=30000, active=False) as scanner:
        async for result in scanner:
            if result.device == target:
                game.signal, game.seen = result.rssi, clock()
                break


async def refresh_pad_signal(game, clock, target, scan):
    while True:
        await asyncio.sleep(15)
        try:
            await sample_pad_signal(game, clock, target, scan)
        except Exception as err:
            # Scanning may be unavailable during a connection on some boards.
            print('BLE signal scan:', err)


async def bluetooth_input(game, clock, name, control):
    import pad_control as ftms
    import aioble
    import bluetooth
    while True:
        game.link('scanning')
        try:
            target = None
            async with aioble.scan(8000, interval_us=30000, window_us=30000,
                                   active=True) as scanner:
                async for result in scanner:
                    if result.name() == name:
                        game.signal, game.seen = result.rssi, clock()
                        target = result.device
                        break
            if target is None:
                continue
            game.link('connecting')
            async with await target.connect(timeout_ms=10000) as connection:
                service = None
                async for candidate in connection.services():
                    if candidate.uuid == bluetooth.UUID(0x1826):
                        service = candidate
                if service is None:
                    raise ValueError('No FTMS')
                chars = {}
                async for char in service.characteristics():
                    for code in (ftms.DATA, ftms.POINT, ftms.FEATURE, ftms.SPEED, ftms.GRADE):
                        if char.uuid == bluetooth.UUID(code):
                            chars[code] = char
                data = chars.get(ftms.DATA)
                if data is None:
                    raise ValueError('No treadmill data')
                await data.subscribe(notify=True)
                try:
                    await control.discover(chars)
                except Exception as err:
                    control.disconnect()
                    control.message = 'Pad control unavailable'
                    print('FTMS control unavailable:', err)
                game.link('connected')
                monitor = asyncio.create_task(refresh_pad_signal(game, clock, target, aioble.scan))
                try:
                    while connection.is_connected():
                        try:
                            control.receive(await data.notified(timeout_ms=15000))
                        except asyncio.TimeoutError:
                            continue
                        except ValueError as err:
                            print('Packet:', err)
                finally:
                    control.disconnect()
                    monitor.cancel()
                    try:
                        await monitor
                    except asyncio.CancelledError:
                        pass
        except Exception as err:
            print('BLE:', err)
        control.disconnect()
        game.link('disconnected')
        await asyncio.sleep(2)
