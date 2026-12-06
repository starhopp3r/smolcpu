# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.triggers import Event, Timer, with_timeout
from cocotb.utils import get_sim_time
from pytest import raises


@cocotb.test(timeout_time=100, timeout_unit='us')
async def flash_fetch_from_wire_address(_dut):
    from spi_bus import Flash, SpiMonitor

    flash = Flash(bytes.fromhex('00 00 00 00 A6 39'))
    monitor = SpiMonitor()
    header = bytes.fromhex('03 00 00 04')
    observed = []

    def pins(ns, out):
        monitor.observe(ns * 1000, out, 0xFB)
        flash.observe(ns * 1000, out)

    pins(0, 0xF1)
    pins(100, 0xF0)
    for i, bit in enumerate(wire_bits(header) + [0] * 16):
        pins(100 + i * 100, 0xF0 | bit << 1)
        if i >= 32:
            observed.append(flash.miso((150 + i * 100) * 1000))
        pins(150 + i * 100, 0xF8 | bit << 1)
        pins(200 + i * 100, 0xF0 | bit << 1)
    pins(5000, 0xF1)
    assert observed == wire_bits(bytes.fromhex('A6 39'))
    frame, = monitor.frames
    assert (frame.device, frame.header, frame.pulses) == ('flash', header, 48)
    assert (frame.start_ps, frame.first_rise_ps, frame.last_rise_ps,
            frame.last_fall_ps, frame.end_ps) == (100_000, 150_000, 4_850_000,
                                                  4_900_000, 5_000_000)
    assert (frame.setup_ps, frame.hold_ps, frame.low_ps) == (50_000, 100_000, 4_900_000)
    assert flash.miso(5_000_000) is None


@cocotb.test(timeout_time=100, timeout_unit='us')
async def pin_fixture_flash_to_ram_write_read_to_flash(dut):
    from spi_bus import Flash, RamA, SpiMonitor
    from spi_pins import SpiPins

    pins = dut.spi_fixture
    pins.clk.value = 0
    pins.rst_n.value = 1
    pins.uio_out.value = 0xF1
    pins.uio_oe.value = 0xFB
    pins.uio_in.value = 0
    await Timer(1, unit='ns')
    flash = Flash(bytes.fromhex('81 23'))
    ram = RamA(bytes([0x56] * 256))
    monitor = SpiMonitor()
    stop = Event()
    service = cocotb.start_soon(SpiPins(pins, flash, ram, monitor).run(stop))

    async def transfer(selected, tx, rx_bits=0):
        bits = wire_bits(tx) + [0] * rx_bits
        await Timer(100, unit='ns')
        received = []
        for i, bit in enumerate(bits):
            low = selected | bit << 1
            pins.uio_out.value = low
            await Timer(50, unit='ns')
            if i >= len(tx) * 8:
                received.append((int(pins.uio_in.value) >> 2) & 1)
            pins.uio_out.value = low | 8
            await Timer(50, unit='ns')
            pins.uio_out.value = low
        await Timer(100, unit='ns')
        pins.uio_out.value = 0xF1
        await Timer(1, unit='ps')
        return received

    read = bytes.fromhex('03 00 00 E1')
    write = bytes.fromhex('02 00 00 E1 96')
    fetch = bytes.fromhex('03 00 00 00')
    assert await transfer(0xF0, fetch, 16) == wire_bits(bytes.fromhex('81 23'))
    assert await transfer(0xB1, read, 8) == wire_bits(bytes.fromhex('56'))
    assert not await transfer(0xB1, write)
    assert await transfer(0xB1, read, 8) == wire_bits(bytes.fromhex('96'))
    assert await transfer(0xF0, fetch, 16) == wire_bits(bytes.fromhex('81 23'))
    stop.set()
    await service
    assert ram.data[0xE0:0xE3] == bytes.fromhex('56 96 56')
    assert [f.header for f in monitor.frames] == [fetch, read, write[:4], read, fetch]
    assert monitor.frames[2].mosi_bytes == write
    for f in monitor.frames[1:4]:
        assert (f.pulses, len(f.falls_ps), f.setup_ps, f.hold_ps, f.low_ps, f.recovery_ps) == (
            40, 40, 50_000, 100_000, 4_100_000, 100_001)
    assert monitor.frames[-1].recovery_ps == 100_001
    assert monitor.frames[3].miso_bits[32:] == wire_bits(bytes.fromhex('96'))


@cocotb.test(timeout_time=100, timeout_unit='us')
async def detects_invalid_pins_and_extra_edge(_dut):
    from spi_bus import SpiMonitor, SpiViolation

    for out, oe, error in [(0xB0, 0xFB, 'simultaneous'), (0xF1, 0xFF, 'uio_oe'),
                           (0xE1, 0xFB, 'sidebands'), (0xD1, 0xFB, 'sidebands'),
                           (0x71, 0xFB, 'sidebands'), (0xF5, 0xFB, 'sidebands'),
                           (0xF3, 0xFB, 'idle'), (0xF9, 0xFB, 'idle')]:
        with raises(SpiViolation, match=error):
            SpiMonitor().observe(0, out, oe)

    def ram_frame(monitor, header, nbits):
        monitor.observe(0, 0xB1, 0xFB)
        for i, bit in enumerate((wire_bits(header) + [0] * nbits)[:nbits]):
            low = 0xB1 | bit << 1
            monitor.observe(i * 100_000, low, 0xFB)
            monitor.observe(i * 100_000 + 50_000, low | 8, 0xFB)
            monitor.observe((i + 1) * 100_000, low, 0xFB)

    with raises(SpiViolation, match='extra SCK rising edge'):
        ram_frame(SpiMonitor(), bytes.fromhex('03 00 00 FF'), 41)
    with raises(SpiViolation, match='invalid RAM header'):
        ram_frame(SpiMonitor(), bytes.fromhex('03 00 01 FF'), 32)
    mon = SpiMonitor()
    ram_frame(mon, bytes.fromhex('03 00 00 FF'), 40)
    with raises(SpiViolation, match='CS hold'):
        mon.observe(4_099_999, 0xF1, 0xFB)
    mon = SpiMonitor()
    ram_frame(mon, bytes.fromhex('03 00 00 FF'), 40)
    mon.observe(4_100_000, 0xF1, 0xFB)
    with raises(SpiViolation, match='CS recovery'):
        mon.observe(4_199_999, 0xF0, 0xFB)


@cocotb.test(timeout_time=100, timeout_unit='us')
async def frozen_ram_select_times_out_before_deselect(dut):
    from spi_bus import Flash, RamA, SpiMonitor, SpiViolation
    from spi_pins import SpiPins

    pins = dut.spi_fixture
    pins.clk.value = 0
    pins.rst_n.value = 1
    pins.uio_out.value = 0xF1
    pins.uio_oe.value = 0xFB
    pins.uio_in.value = 0
    await Timer(1, unit='ns')
    selected = round(get_sim_time(unit='ps')) + 100_000

    async def freeze_select():
        await Timer(100, unit='ns')
        pins.uio_out.value = 0xB1

    cocotb.start_soon(freeze_select())
    monitor = SpiMonitor()
    with raises(SpiViolation, match='RAM CS-low timeout'):
        await with_timeout(SpiPins(pins, Flash(b''), RamA(), monitor).run(Event()), 9, 'us')
    assert round(get_sim_time(unit='ps')) - selected == 8_000_001
    assert int(pins.uio_out.value) == 0xB1
    assert monitor.active.low_ps is None and not monitor.frames


@cocotb.test(timeout_time=100, timeout_unit='us')
async def sampled_reset_aborts_a_store_without_requiring_complete_frame(_dut):
    from spi_bus import RamA, SpiMonitor, SpiViolation

    for sampled in (False, True):
        monitor = SpiMonitor()
        ram = RamA(bytes.fromhex('D7'))

        def drive(ps, out, reset=False):
            monitor.observe(ps, out, 0xFB, reset_sampled=reset)
            ram.observe(ps, out, reset_sampled=reset)

        tx = wire_bits(bytes.fromhex('02 00 00 00 39'))
        for i, bit in enumerate(tx[:-1]):
            low = 0xB1 | bit << 1
            drive(i * 100_000, low)
            drive(i * 100_000 + 50_000, low | 8)
            drive((i + 1) * 100_000, low)
        if not sampled:
            with raises(SpiViolation, match='incomplete SPI frame'):
                drive(3_900_000, 0xF1)
        else:
            drive(3_900_000, 0xF1, reset=True)
            frame, = monitor.frames
            assert frame.aborted and frame.pulses == 39 and frame.hold_ps == 0
            # Deterministic model policy only; hardware gives no rollback guarantee.
            assert ram.data[0] == 0xD7 and ram.miso(3_900_000) is None


@cocotb.test(timeout_time=100, timeout_unit='us')
async def early_and_late_read_bits_launch_after_falling_edge(_dut):
    from spi_bus import Flash, RamA

    for mem, selected, delay in (
        (Flash(b'\x80\x00', delay_ps=1500), 0xF0, 1500),
        (Flash(b'\x80\x00'), 0xF0, 6000),
        (RamA(b'\x80', delay_ps=1500), 0xB1, 1500),
        (RamA(b'\x80'), 0xB1, 5500),
    ):
        for i, bit in enumerate(wire_bits(bytes.fromhex('03 00 00 00'))):
            low = selected | bit << 1
            mem.observe(i * 100_000, low)
            mem.observe(i * 100_000 + 50_000, low | 8)
            assert mem.miso(i * 100_000 + 50_000) is None
            mem.observe((i + 1) * 100_000, low)
        assert mem.miso(3_200_000 + delay - 1) is None
        assert mem.miso(3_200_000 + delay) == 1
        mem.observe(3_250_000, selected | 8)
        mem.observe(3_300_000, selected)
        assert mem.miso(3_300_000 + delay - 1) == 1
        assert mem.miso(3_300_000 + delay) == 0
        mem.observe(3_350_000, selected | 8)
        mem.observe(3_400_000, selected)
        mem.observe(3_400_001, 0xF1, reset_sampled=True)
        assert mem.miso(3_400_000 + delay) is None  # no stale delayed output after abort


@cocotb.test(timeout_time=100, timeout_unit='us')
async def pin_fixture_sampled_reset_must_end_active_select(dut):
    from spi_bus import Flash, RamA, SpiMonitor, SpiViolation
    from spi_pins import SpiPins

    pins = dut.spi_fixture
    for stuck in (False, True):
        pins.clk.value = 0
        pins.rst_n.value = 1
        pins.uio_out.value = 0xF1
        pins.uio_oe.value = 0xFB
        pins.uio_in.value = 0
        await Timer(1, unit='ns')
        stop = Event()
        monitor = SpiMonitor()

        async def master():
            await Timer(100, unit='ns')
            pins.uio_out.value = 0xF0
            await Timer(25, unit='ns')
            pins.rst_n.value = 0  # off-edge; assertion alone must not cause an abort
            await Timer(25, unit='ns')
            pins.uio_out.value = 0xF8
            await Timer(49, unit='ns')
            assert monitor.active.pulses == 1 and not monitor.active.aborted
            await Timer(1, unit='ns')
            pins.clk.value = 1
            pins.uio_out.value = 0xF0 if stuck else 0xF1
            if not stuck:
                await Timer(50, unit='ns')
                stop.set()

        stimulus = cocotb.start_soon(master())
        pins_service = SpiPins(pins, Flash(b''), RamA(), monitor)
        if stuck:
            with raises(SpiViolation, match='not idle after sampled reset'):
                await with_timeout(pins_service.run(stop), 1, 'us')
            assert int(pins.uio_out.value) == 0xF0
        else:
            await with_timeout(pins_service.run(stop), 1, 'us')
            frame, = monitor.frames
            assert frame.aborted and frame.pulses == 1
            assert frame.last_fall_ps == frame.end_ps
        await stimulus


@cocotb.test(timeout_time=100, timeout_unit='us')
async def pin_fixture_detects_short_pulse_and_unknown_output(dut):
    from cocotb.types import LogicArray
    from spi_bus import Flash, RamA, SpiMonitor, SpiViolation
    from spi_pins import SpiPins

    pins = dut.spi_fixture
    for unknown in (False, True):
        pins.clk.value = 0
        pins.rst_n.value = 1
        pins.uio_out.value = 0xF1
        pins.uio_oe.value = 0xFB
        pins.uio_in.value = 0
        await Timer(1, unit='ns')
        monitor = SpiMonitor()

        async def inject():
            await Timer(100, unit='ns')
            if unknown:
                pins.uio_out.value = LogicArray('1111X001')
            else:
                pins.uio_out.value = 0xB1
                await Timer(50, unit='ns')
                pins.uio_out.value = 0xB9
                await Timer(1, unit='ns')
                pins.uio_out.value = 0xB1

        stimulus = cocotb.start_soon(inject())
        message = 'unknown SPI/clock/reset pin' if unknown else 'SCK high: 1000 ps'
        with raises(SpiViolation, match=message):
            await with_timeout(SpiPins(pins, Flash(b''), RamA(), monitor).run(Event()), 1, 'us')
        await stimulus


def wire_bits(data):
    return [int(bit) for byte in data for bit in f'{byte:08b}']
