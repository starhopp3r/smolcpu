# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Event, FallingEdge, RisingEdge, Timer

from spi_bus import Flash, RamA, SpiMonitor
from spi_pins import SpiPins


@cocotb.test()
async def first_instruction_word_program(dut):
    # Spec's LDI R1,0x2A; OUT R1; HLT, independent of the assembler.
    image = bytes.fromhex('11 2A 63 10 64 00')
    headers = [bytes.fromhex(h) for h in ('03 00 00 00', '03 00 00 02', '03 00 00 04')]
    monitor = SpiMonitor()
    stop = Event()

    async def tick():
        await RisingEdge(dut.clk)
        await Timer(10, unit='ns')  # settle, and drive inputs off the active edge

    def idle(out):
        assert int(dut.uio_oe.value) == 0xFB, 'only MISO must be an input'
        assert int(dut.uio_out.value) == 0xF1, 'SPI must be idle'
        assert int(dut.uo_out.value) == out

    async def check_program(first_frame):
        for _ in range(200):  # 3 × 48 pulses plus CPU sequencing
            await tick()
            if len(monitor.frames) >= first_frame + 3:
                break
        frames = monitor.frames[first_frame:]
        assert [f.header for f in frames] == headers
        for frame, offset in zip(frames, (0, 2, 4)):
            assert (frame.device, frame.pulses, len(frame.falls_ps), frame.aborted) == (
                'flash', 48, 48, False)
            assert frame.miso_bits[32:] == [
                (byte >> bit) & 1 for byte in image[offset:offset + 2] for bit in range(7, -1, -1)
            ]
        # Stay stopped longer than an entire fetch; check both completed and active frames.
        for _ in range(60):
            await tick()
            idle(0x2A)
            assert monitor.active is None and len(monitor.frames) == first_frame + 3

    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    cocotb.start_soon(Clock(dut.clk, 100, unit='ns').start(start_high=False))
    for _ in range(2):
        await RisingEdge(dut.clk)  # exclude the initial X-to-low transition
        await FallingEdge(dut.clk)  # finish the entire 100 ns reset cycle
        await Timer(10, unit='ns')
        idle(0)
    service = cocotb.start_soon(SpiPins(dut, Flash(image), RamA(), monitor).run(stop))
    dut.rst_n.value = 1
    await check_program(0)

    dut.ui_in.value = 0x80
    await tick()
    idle(0x2A)  # first synchronizer stage only
    await tick()
    idle(2)     # HLT holds its own word address
    dut.ui_in.value = 0
    await tick()
    idle(2)
    await tick()
    idle(0x2A)  # debug did not overwrite OUT

    dut.rst_n.value = 0
    await Timer(5, unit='ns')
    idle(0x2A)  # reset is synchronous
    for _ in range(2):
        await tick()
        idle(0)
    dut.rst_n.value = 1
    dut.ui_in.value = 0x80
    await tick()
    await tick()
    assert int(dut.uo_out.value) == 0, 'reset must restore word PC to zero'
    dut.ui_in.value = 0
    await check_program(3)
    stop.set()
    await service


async def check_flash_trace(dut, words, trace):
    """Check each (word PC, OUT before that instruction retires) at the pins."""
    image = bytearray(bytes.fromhex('64 00') * (max(words) + 1))
    for pc, word in words.items():
        image[2 * pc:2 * pc + 2] = word.to_bytes(2, 'big')
    monitor = SpiMonitor()
    stop = Event()

    async def tick():
        await RisingEdge(dut.clk)
        await Timer(10, unit='ns')

    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    cocotb.start_soon(Clock(dut.clk, 100, unit='ns').start(start_high=False))
    for _ in range(2):
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        await Timer(10, unit='ns')
    service = cocotb.start_soon(SpiPins(dut, Flash(bytes(image)), RamA(), monitor).run(stop))
    dut.rst_n.value = 1

    for index, (pc, out) in enumerate(trace):
        for _ in range(60):  # one 48-pulse fetch plus boundary, decode and execute
            await tick()
            if len(monitor.frames) > index:
                break
        assert len(monitor.frames) == index + 1, f'fetch missing at word {pc:03X}'
        frame = monitor.frames[index]
        header = b'\x03' + (2 * pc).to_bytes(3, 'big')
        assert frame.header == header, f'expected word {pc:03X}, got header {frame.header.hex()}'
        assert (frame.device, frame.pulses, len(frame.falls_ps), frame.aborted) == (
            'flash', 48, 48, False)
        assert int(dut.uo_out.value) == out, f'word {pc:03X}: expected OUT={out:02X}'

    for _ in range(60):
        await tick()
        assert int(dut.uio_out.value) == 0xF1, 'SPI must remain idle after HLT'
        assert monitor.active is None and len(monitor.frames) == len(trace)
        assert int(dut.uo_out.value) == trace[-1][1]
    stop.set()
    await service


@cocotb.test()
async def arithmetic_results_and_compare_no_writeback(dut):
    # R0 = FF+01 = 00, then 00-01 = FF. R1 doubles using its old value twice.
    # Equal CMP/CMPI leave their distinct, nonzero destination bytes alone.
    words = dict(enumerate((
        0x10FF, 0x1101, 0x0001, 0x6300, 0x0101, 0x6300,
        0x0011, 0x6310, 0x22FE, 0x2203, 0x6320,
        0x1302, 0x0613, 0x6310, 0x3201, 0x6320, 0x6400,
    )))
    await check_flash_trace(dut, words, list(enumerate((
        0, 0, 0, 0, 0, 0, 0xFF, 0xFF, 2, 2, 2, 1, 1, 1, 2, 2, 1,
    ))))


@cocotb.test()
async def branch_on_arithmetic_flags_and_wrap_word_pc(dut):
    words = {
        # Reset clears both flags; the first two branches must fall through.
        0x000: 0x9081, 0x001: 0xB090, 0x002: 0x8123, 0x080: 0x6400,
        0x081: 0xB084, 0x084: 0x6400,
        # FF+01 = 00, Z=C=1. The JMP to 123 fetches header 03 00 02 46.
        0x123: 0x10FF, 0x124: 0x1101, 0x125: 0x0001, 0x126: 0x6300,
        0x127: 0xA080, 0x128: 0xC080, 0x129: 0x912C, 0x12C: 0xB110,
        # 00-01 = FF, Z=C=0. OUT preserves those flags.
        0x110: 0x0101, 0x111: 0x6300, 0x112: 0x9080, 0x113: 0xB080,
        0x114: 0xA117, 0x117: 0xC100,
        # Register compare equality sets both flags. LDI must preserve both.
        0x100: 0x0611, 0x101: 0xA080, 0x102: 0xC080, 0x103: 0x9106,
        0x106: 0x13AA, 0x107: 0xA080, 0x108: 0xB150,
        # Register CMP 01<FF clears both flags. SUB AA-01 sets only C.
        0x150: 0x0610, 0x151: 0x9080, 0x152: 0xB080, 0x153: 0xA156,
        0x156: 0x0131, 0x157: 0x9080, 0x158: 0xC080, 0x159: 0xB130,
        # Compare 01<02 (Z=C=0), then FF+01 immediate (Z=C=1).
        0x130: 0x3102, 0x131: 0x9080, 0x132: 0xB080, 0x133: 0xA136,
        0x136: 0xC140, 0x139: 0x2001, 0x13A: 0xC080, 0x13B: 0xA080,
        0x13C: 0x8FFF,
        # Distinguish the flags: 01>00 (Z=0,C=1); 00+00 (Z=1,C=0).
        0x140: 0x3100, 0x141: 0x13AA, 0x142: 0x9080, 0x143: 0xB146,
        0x146: 0x2200, 0x147: 0xB080, 0x148: 0x9139,
        # OUT R1 at FFF wraps to 000. JZ and JC see both flags across JMP and OUT.
        0xFFF: 0x6310,
    }
    trace = (
        [(pc, 0) for pc in (0x000, 0x001, 0x002, 0x123, 0x124, 0x125,
                            0x126, 0x127, 0x128, 0x129, 0x12C, 0x110, 0x111)]
        + [(pc, 0xFF) for pc in (0x112, 0x113, 0x114, 0x117, 0x100, 0x101,
                                0x102, 0x103, 0x106, 0x107, 0x108, 0x150, 0x151,
                                0x152, 0x153, 0x156, 0x157, 0x158, 0x159, 0x130,
                                0x131, 0x132, 0x133, 0x136, 0x140, 0x141, 0x142,
                                0x143, 0x146, 0x147, 0x148, 0x139, 0x13A, 0x13B,
                                0x13C, 0xFFF)]
        + [(0x000, 1), (0x081, 1), (0x084, 1)]
    )
    await check_flash_trace(dut, words, trace)


async def check_ram_program(dut, program, expected_ram_frames, expected_out, initial, writes, delay_ps):
    """Run sequential words to HLT; key the expected RAM frames by word PC."""
    image = b''.join(word.to_bytes(2, 'big') for word in program)
    ram = RamA(initial, delay_ps=delay_ps)
    final_ram = bytes(writes.get(addr, byte) for addr, byte in enumerate(ram.data))
    monitor = SpiMonitor()
    stop = Event()

    async def tick():
        await RisingEdge(dut.clk)
        await Timer(10, unit='ns')

    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    cocotb.start_soon(Clock(dut.clk, 100, unit='ns').start(start_high=False))
    for _ in range(2):
        await RisingEdge(dut.clk)
        await FallingEdge(dut.clk)
        await Timer(10, unit='ns')
    service = cocotb.start_soon(SpiPins(dut, Flash(image), ram, monitor).run(stop))
    dut.rst_n.value = 1

    async def next_frame(index):
        for _ in range(60):  # one 48-pulse fetch or 40-pulse RAM frame plus sequencing
            if len(monitor.frames) > index:
                return monitor.frames[index]
            await tick()
        assert False, f'frame {index} never completed'

    index = 0
    for pc in range(len(program)):
        flash = await next_frame(index)
        assert flash.device == 'flash' and not flash.aborted
        assert flash.header == b'\x03' + (2 * pc).to_bytes(3, 'big')
        assert flash.recovery_ps is None or flash.recovery_ps >= 100_000
        if pc in expected_out:
            assert int(dut.uo_out.value) == expected_out[pc], f'OUT before word {pc}'
        index += 1
        if pc not in expected_ram_frames:
            continue

        # Select debug view before RAM starts. PC must still identify this word
        # throughout the burst and final hold, not the next fetch.
        dut.ui_in.value = 0x80
        for cycle in range(60):
            await tick()
            if len(monitor.frames) > index:
                break
            if cycle >= 1:
                assert int(dut.uo_out.value) == pc, f'word {pc} retired before RAM release'
        assert len(monitor.frames) == index + 1, f'missing RAM frame at word {pc}'
        frame = monitor.frames[index]
        mosi, read_byte = expected_ram_frames[pc]
        assert frame.device == 'ram' and not frame.aborted
        assert frame.pulses == len(frame.falls_ps) == 40
        assert frame.mosi_bytes[:len(mosi)] == mosi
        # Exact nominal schedule from spec / research F2.2; the monitor also
        # checks every phase, both CS transitions, and the active 8 us watchdog.
        assert frame.setup_ps == 50_000
        assert frame.low_ps == 4_100_000 <= SpiMonitor.RAM_MAX_LOW_PS
        assert frame.hold_ps == 100_000 and frame.recovery_ps >= 100_000
        if read_byte is not None:
            assert frame.end_ps - frame.last_rise_ps == 150_000
            assert frame.miso_bits[32:] == [(read_byte >> bit) & 1 for bit in range(7, -1, -1)]
        dut.ui_in.value = 0
        index += 1

    for _ in range(60):
        await tick()
        assert monitor.active is None and len(monitor.frames) == index
        assert int(dut.uio_out.value) == 0xF1
    assert bytes(ram.data) == final_ram, 'unexpected RAM byte changes'
    stop.set()
    await service


@cocotb.test()
async def absolute_ram_store_then_load(dut):
    # LDI R1,96; ST R1,[E1]; LD R2,[E1]; OUT R2; HLT.
    initial = bytearray(256)
    initial[0xE0:0xE3] = bytes.fromhex('5A 0F A5')
    await check_ram_program(
        dut, (0x1196, 0x51E1, 0x42E1, 0x6320, 0x6400),
        {1: (bytes.fromhex('02 00 00 E1 96'), None),
         2: (bytes.fromhex('03 00 00 E1'), 0x96)},
        {4: 0x96}, initial, {0xE1: 0x96}, delay_ps=1500,
    )


@cocotb.test()
async def indirect_ram_cross_modes_and_aliased_load(dut):
    initial = bytearray(256)
    initial[0:2] = bytes.fromhex('34 7C')
    initial[0xE0:0xE3] = bytes.fromhex('5A 0F A5')
    initial[0xFE:] = bytes.fromhex('81 A7')
    await check_ram_program(
        dut, (0x1196, 0x12E1, 0x6112, 0x43E1, 0x6330,  # indirect store, absolute load
              0x13FF, 0x6033, 0x6330,                   # independent preloaded read, Rd=Rs
              0x5100, 0x6000, 0x6300, 0x6400),         # absolute store, indirect load at 00
        {2: (bytes.fromhex('02 00 00 E1 96'), None),
         3: (bytes.fromhex('03 00 00 E1'), 0x96),
         6: (bytes.fromhex('03 00 00 FF'), 0xA7),
         8: (bytes.fromhex('02 00 00 00 96'), None),
         9: (bytes.fromhex('03 00 00 00'), 0x96)},
        {5: 0x96, 8: 0xA7, 11: 0x96}, initial, {0xE1: 0x96, 0: 0x96},
        delay_ps=44_000,  # deliberate late-launch stress; not a board-delay guarantee
    )


@cocotb.test()
async def ram_loads_and_stores_preserve_flags(dut):
    # After each RAM access, a change to either flag would fetch erased flash
    # at word FFF instead of continuing the sequential trace.
    await check_ram_program(
        dut, (0x3000,                          # CMP 0,0: Z=C=1
              0x4100, 0xAFFF, 0xCFFF,         # absolute load; JNZ/JNC not taken
              0x5100, 0xAFFF, 0xCFFF,         # absolute store; JNZ/JNC not taken
              0x3001,                          # CMP 0,1: Z=C=0
              0x6020, 0x9FFF, 0xBFFF,         # indirect load; JZ/JC not taken
              0x6120, 0x9FFF, 0xBFFF, 0x6400), # indirect store; JZ/JC not taken
        {1: (bytes.fromhex('03 00 00 00'), 0x96),
         4: (bytes.fromhex('02 00 00 00 96'), None),
         8: (bytes.fromhex('03 00 00 00'), 0x96),
         11: (bytes.fromhex('02 00 00 00 96'), None)},
        {}, b'\x96', {}, delay_ps=5500,
    )
