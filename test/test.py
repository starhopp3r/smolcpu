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
