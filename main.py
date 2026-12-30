import asyncio
import gc
import economy as econ
import json
import os
import sys
import time
from factory import Game, Store, RULES
from inputs import Simulator, replay, bluetooth_input

BOARD = sys.implementation.name == 'micropython'
hardware_debug = False
pad_control = None
ASSETS = {'/': ('index.html', 'text/html; charset=utf-8'),
          '/game.js': ('game.js', 'application/javascript'),
          '/style.css': ('style.css', 'text/css')}


idf_task_info = None
mcu_temperature = None
if BOARD:
    try:
        from esp32 import mcu_temperature
    except ImportError:
        pass
    try:
        from esp32 import idf_task_info
    except ImportError:
        pass
    import machine
    import network
    previous = time.ticks_ms()
    elapsed = 0

    def clock():
        global previous, elapsed
        now = time.ticks_ms()
        elapsed += time.ticks_diff(now, previous)
        previous = now
        return elapsed
else:
    start = time.monotonic()

    def clock():
        return int((time.monotonic()-start)*1000)


wifi_rssi = wifi_seen = chip_c = None
flash_at_start = None


cpu_previous = cpu_percent = loop_lag_ms = None


loop_meter = loop_busy = None


class LoopMeter:
    """Estimate time outside MicroPython asyncio's blocking I/O waits."""
    def __init__(self, queue):
        self.wait = queue.wait_io_event
        self.start = clock()
        self.waited = 0
        queue.wait_io_event = self.measure

    def measure(self, timeout):
        if timeout == 0:
            return self.wait(timeout)
        start = clock()
        try:
            return self.wait(timeout)
        finally:
            self.waited += clock() - start

    def sample(self, now):
        elapsed = now - self.start
        busy = max(0, elapsed - self.waited)
        self.start, self.waited = now, 0
        return (100 * busy + elapsed // 2) // elapsed if elapsed else None


def sample_cpu():
    # Single-core C5. Use per-task deltas because the total counter may
    # truncate on some builds. Missing runtime stats are not zero load.
    global cpu_previous, cpu_percent
    cpu_percent = None
    if idf_task_info is None:
        return
    try:
        _, tasks = idf_task_info()
        current = {}
        busy = total = 0
        idle_seen = False
        for task in tasks:
            key = (task[0], task[1])
            ticks = task[4]
            if ticks is None:
                cpu_previous = None
                return
            current[key] = ticks
            if cpu_previous and key in cpu_previous:
                delta = (ticks - cpu_previous[key]) & 0xffffffff
                total += delta
                if task[1] in ('IDLE', 'IDLE0'):
                    idle_seen = True
                else:
                    busy += delta
        cpu_previous = current
        if idle_seen and total:
            cpu_percent = (100 * busy + total // 2) // total
    except (OSError, RuntimeError, MemoryError, TypeError, IndexError, ValueError):
        cpu_previous = None


def sample_wifi(wlan, now):
    global wifi_rssi, wifi_seen
    try:
        value = wlan.status('rssi') if wlan.isconnected() else None
    except OSError:
        return
    if value is not None:
        wifi_rssi, wifi_seen = value, now


def sample_temperature():
    global chip_c
    try:
        chip_c = mcu_temperature() if mcu_temperature is not None else None
    except (OSError, RuntimeError, ValueError):
        chip_c = None


def flash_space():
    disk = os.statvfs('/')
    unit = disk[1] or disk[0]
    return unit * disk[3], unit * disk[2]


def storage_report():
    # Read metadata on demand only. Do not expose filenames or file contents.
    free, total = flash_space()
    report = dict(free=free, total=total, code=0, web=0, saves=0, libraries=0,
                  other=0, files=0, writes=game.store.generation)
    folders = ['/']
    while folders:
        folder = folders.pop()
        for entry in os.ilistdir(folder):
            path = folder + entry[0]
            if entry[1] == 0x4000:
                folders.append(path + '/')
                continue
            size = entry[3] if len(entry) > 3 else os.stat(path)[6]
            if path.startswith('/lib/'):
                group = 'libraries'
            elif path in ('/factory.save5-0', '/factory.save5-1'):
                group = 'saves'
            elif path in ('/index.html', '/style.css', '/game.js'):
                group = 'web'
            elif path in ('/factory.py', '/power.py', '/cleanup_saves.py', '/economy.py', '/main.py', '/inputs.py', '/pad_control.py', '/settings.py'):
                group = 'code'
            else:
                group = 'other'
            report[group] += size
            report['files'] += 1
    return report


def stats():
    info = dict(uptime=clock()//1000)
    if BOARD:
        free, total = flash_space()
        info.update(cpu_percent=cpu_percent, loop_busy=loop_busy, loop_lag_ms=loop_lag_ms,
                    chip_c=chip_c, heap=gc.mem_free(), flash=free, flash_total=total,
                    flash_at_start=flash_at_start, mhz=machine.freq()//1000000,
                    wifi=wifi_rssi, wifi_age_s=None if wifi_seen is None else (clock()-wifi_seen)//1000)
    return info


async def send(writer, status, mime, body=None, path=None):
    size = len(body) if body is not None else os.stat(path)[6]
    header = ('HTTP/1.0 %s\r\nContent-Type: %s\r\nContent-Length: %d\r\n'
              'Cache-Control: no-store\r\nConnection: close\r\n\r\n')
    writer.write((header % (status, mime, size)).encode())
    if path:
        with open(path, 'rb') as f:
            while True:
                chunk = f.read(1024)
                if not chunk:
                    break
                writer.write(chunk)
                await writer.drain()
    else:
        writer.write(body)
    await writer.drain()


async def request(reader, writer):
    global revision
    method, path, _ = (await reader.readline()).decode().split()
    length = 0
    mime = ''
    calendar = None
    for _ in range(48):
        line = await reader.readline()
        if line == b'\r\n':
            break
        key, val = line.decode().lower().split(':', 1)
        if key == 'x-walk-day':
            calendar = val.strip()
        if key == 'content-length':
            length = int(val)
        if key == 'content-type':
            mime = val.strip().split(';')[0]
    else:
        raise ValueError('headers')
    if method == 'GET' and path in ASSETS:
        file, kind = ASSETS[path]
        await send(writer, '200 OK', kind, path=file)
        return
    debug = sim is not None or hardware_debug
    status = '200 OK'
    try:
        if calendar and path == '/api/state' and method == 'GET':
            day, remaining = map(int, calendar.split(','))
            if 0 < day < 100000 and 0 < remaining <= 90000000:
                game.sync_day(day, clock() + remaining)
        if not debug and game.override is not None:
            game.set_slots(None)
        if method == 'GET' and path == '/api/catalog':
            catalog = dict(research=econ.RESEARCH, recipes=econ.RECIPES, machines=econ.MACHINES,
                           gates=econ.RECIPE_TECH, costs=econ.BUILD_COSTS,
                           gold_price=econ.GOLD_PRICE, goal=econ.GOLD_GOAL)
            await send(writer, status, 'application/json', json.dumps(catalog).encode())
            return
        if method == 'GET' and path == '/api/storage' and BOARD and hardware_debug:
            await send(writer, status, 'application/json', json.dumps(storage_report()).encode())
            return
        if method == 'POST':
            if mime != 'application/json' or not 0 < length <= 256:
                raise ValueError('Expected small JSON body')
            data = json.loads((await reader.readexactly(length)).decode())
            if not isinstance(data, dict):
                raise ValueError('Expected object')
            if path == '/api/pad' and pad_control is not None:
                reply = await pad_control.command(data)
                await send(writer, status, 'application/json', json.dumps(reply).encode())
                return
            if path == '/api/power':
                game.assign(data.get('uid'), data.get('on'), data.get('replace'))
            elif path == '/api/slots' and debug and 'count' in data:
                game.set_slots(data['count'])
            elif path == '/api/configure':
                game.configure(data.get('pos'), data.get('uid'), data.get('choice'))
            elif path == '/api/gold':
                game.buy_gold(data.get('count'), data.get('previous'))
            elif path == '/api/efficiency':
                game.buy_efficiency(data.get('pos'), data.get('uid'), data.get('level'))
            elif path == '/api/upgrade':
                game.buy(data.get('pos'), data.get('tile'), data.get('level'), data.get('locked', False))
            elif path == '/api/empty':
                game.empty_chest(data.get('pos'), data.get('serial'), data.get('item'),
                                 data.get('amount'), data.get('uid'))
            elif path == '/api/cash' and debug:
                game.add_funds(data.get('units'))
            elif path == '/api/reset' and debug and data.get('confirm') is True:
                game.reset_inventory()
                if sim is not None:
                    sim.reset(clock())
            elif path == '/api/move':
                game.move(data.get('pos'), data.get('dest'), data.get('tile'))
            elif path == '/api/build':
                game.build(data.get('pos'), data.get('tile'), data.get('previous'),
                           data.get('splitter', False))
            elif path == '/api/walk':
                game.new_walk()
                game.checkpoint()
            elif path == '/api/sim' and sim:
                sim.control(data, clock())
            else:
                raise ValueError('Unknown action')
        elif method != 'GET' or path != '/api/state':
            await send(writer, '404 Not Found', 'text/plain', b'Not found')
            return
        revision += 1
        result = game.snapshot(clock())
        result.update(revision=revision, mode=mode, system=stats(), debug=debug)
        if pad_control is not None:
            result['treadmill'] = pad_control.options()
        if sim:
            result['controls'] = dict(speed=sim.speed, incline=sim.incline)
    except ValueError as err:
        status, result = '400 Bad Request', dict(error=str(err))
    except OSError as err:
        print(err)
        status, result = '500 Server Error', dict(error='Storage or device error')
    await send(writer, status, 'application/json', json.dumps(result).encode())


async def client(reader, writer):
    try:
        await asyncio.wait_for(request(reader, writer), 6)
    except (ValueError, OSError, EOFError, asyncio.TimeoutError):
        pass
    finally:
        writer.close()
        await writer.wait_closed()


async def main():
    global loop_lag_ms, loop_meter, loop_busy
    global game, sim, mode, revision, wlan, hardware_debug, flash_at_start, pad_control
    sim = None
    revision = 0
    if BOARD:
        import settings
        from cleanup_saves import remove_old_saves
        remove_old_saves()
        flash_at_start = flash_space()[0]
        hardware_debug = getattr(settings, 'DEBUG_TOOLS', True)
        host, port, prefix, mode = '0.0.0.0', 80, 'factory.save5-', 'ESP32-C5'
        # DHCP and mDNS read the hostname when Wi-Fi starts.
        hostname = getattr(settings, 'HOSTNAME', 'mining-game')
        network.hostname(hostname)
        wlan = network.WLAN(network.WLAN.IF_STA)
        wlan.active(True)
        wlan.connect(settings.SSID, settings.PASSWORD)
    else:
        import argparse
        p = argparse.ArgumentParser()
        p.add_argument('--port', type=int, default=8000)
        p.add_argument('--save', default='factory.save5-')
        p.add_argument('--replay')
        p.add_argument('--rate', type=float, default=1)
        args = p.parse_args()
        if args.rate <= 0:
            p.error('rate must be positive')
        host, port, prefix = '127.0.0.1', args.port, args.save
        mode = 'Replay' if args.replay else 'Simulator'
    game = Game(Store(prefix), use_pad_time=mode != 'Simulator')
    server = await asyncio.start_server(client, host, port)
    if BOARD:
        from pad_control import PadControl
        pin = getattr(settings, 'PAD_CONTROL_PIN', '') if getattr(settings, 'PAD_REQUIRE_PIN', False) else None
        if pin == '':
            pin = '%06d' % (int.from_bytes(os.urandom(4), 'little') % 1000000)
            print('Temporary treadmill PIN:', pin)
        pad_control = PadControl(game, clock, pin)
        source = asyncio.create_task(bluetooth_input(game, clock, settings.PAD_NAME, pad_control))
    else:
        print('http://%s:%d' % (host, port))
        if args.replay:
            source = asyncio.create_task(replay(game, clock, args.replay, args.rate))
        else:
            sim = Simulator(game, clock())
    last_save = clock()
    address = None
    next_wifi_sample = 0
    previous_tick = last_save
    peak_lag = 0
    try:
        while True:
            now = clock()
            if sim:
                sim.tick(now)
            if BOARD:
                peak_lag = max(peak_lag, now - previous_tick - 200)
                previous_tick = now
                ip = wlan.ifconfig()[0] if wlan.isconnected() else None
                if ip and (ip != address or now >= next_wifi_sample):
                    sample_wifi(wlan, now)
                    sample_temperature()
                    sample_cpu()
                    if loop_meter is not None:
                        loop_busy = loop_meter.sample(now)
                    elif cpu_percent is None and cpu_previous is None:
                        # Optional fallback. Private queue hooks vary by firmware.
                        try:
                            from asyncio import core
                            loop_meter = LoopMeter(core._io_queue)
                        except (ImportError, AttributeError, TypeError):
                            pass
                    loop_lag_ms, peak_lag = peak_lag, 0
                    next_wifi_sample = now + 5000
                if ip != address:
                    address = ip
                    print('Wi-Fi:', ip)
                    if ip:
                        print('Local URL: http://%s.local/' % hostname)
            if now - last_save >= RULES['checkpoint_ms']:
                last_save = now
                try:
                    game.checkpoint()
                except OSError as err:
                    print('Checkpoint failed', err)
            await asyncio.sleep(0.2)
    finally:
        game.checkpoint()


if __name__ == '__main__':
    asyncio.run(main())
