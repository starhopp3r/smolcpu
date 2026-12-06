# SPDX-License-Identifier: Apache-2.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Event, FallingEdge, RisingEdge, Timer

from spi_bus import CpuSpiMonitor, Flash, RamA, SpiMonitor
from spi_pins import SpiPins


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def first_instruction_word_program(dut):
    # Spec's LDI R1,0x2A; OUT R1; HLT, independent of the assembler.
    image = bytes.fromhex('11 2A 63 10 64 00')
    headers = [bytes.fromhex(h) for h in ('03 00 00 00', '03 00 00 04')]
    monitor = CpuSpiMonitor()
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
        assert len(frames) == 3
        for pc, frame in enumerate(frames):
            check_fetch_word(frame, pc)
        raw = monitor.physical.frames[(first_frame // 3) * 2:]
        assert [f.header for f in raw] == headers
        for frame, data, pulses in zip(raw, (image[:4], image[4:]), (64, 48)):
            assert (frame.device, frame.pulses, len(frame.falls_ps), frame.aborted) == (
                'flash', pulses, pulses, False)
            assert frame.miso_bits[32:] == [
                (byte >> bit) & 1 for byte in data for bit in range(7, -1, -1)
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
    """Check each (word PC, OUT before that instruction retires) at the pins.

    A paired fresh OUT has already retired when its logical frame is reported;
    in that case use the expected OUT carried by the successor in the trace.
    """
    image = bytearray(bytes.fromhex('64 00') * (max(words) + 1))
    for pc, word in words.items():
        image[2 * pc:2 * pc + 2] = word.to_bytes(2, 'big')
    monitor = CpuSpiMonitor()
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
        check_fetch_word(frame, pc)
        if words[pc] >> 8 == 0x63 and frame.continuation_address is None and pc != 0xFFF:
            next_pc, out = trace[index + 1]
            assert next_pc == pc + 1
        assert int(dut.uo_out.value) == out, f'word {pc:03X}: expected OUT={out:02X}'

    for _ in range(60):
        await tick()
        assert int(dut.uio_out.value) == 0xF1, 'SPI must remain idle after HLT'
        assert monitor.active is None and len(monitor.frames) == len(trace)
        assert int(dut.uo_out.value) == trace[-1][1]
    stop.set()
    await service


@cocotb.test(timeout_time=1, timeout_unit='ms')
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


@cocotb.test(timeout_time=1, timeout_unit='ms')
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


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def register_logic_move_and_shift_out_and_branch_signatures(dut):
    words, trace = {}, []
    out = 0

    def emit(*instructions):
        for word in instructions:
            pc = len(words)
            words[pc] = word
            trace.append((pc, out))

    def signature(rd, value, *, z, c):
        # Wrong flags branch to FFF instead of reaching OUT.
        nonlocal out
        emit(0xAFFF if z else 0x9FFF, 0xCFFF if c else 0xBFFF,
             0x6300 | (rd << 4))
        out = value

    emit(0x10A5, 0x115A, 0x1201, 0x1380)
    emit(0x3000, 0x0201)  # A5 AND 5A = 00, keep C=1
    signature(0, 0x00, z=True, c=True)
    emit(0x0501)          # MOV R0,R1 writes 5A but keeps Z=C=1
    signature(0, 0x5A, z=True, c=True)
    emit(0x0500, 0x0200)  # MOV R0,R0; AND R0,R0 = 5A
    signature(0, 0x5A, z=False, c=True)
    emit(0x305B, 0x133C, 0x0203)  # 5A < 5B; AND 5A & 3C = 18, keep C=0
    signature(0, 0x18, z=False, c=False)
    emit(0x3000, 0x1380, 0x0323)  # 18 > 00; OR R2,R3 = 81, keep C=1
    signature(2, 0x81, z=False, c=True)
    emit(0x3282, 0x0322)  # Compare 81 < 82 then OR R2,R2, preserving C=0
    signature(2, 0x81, z=False, c=False)
    emit(0x3300, 0x0432)  # 80 > 00; XOR R3,R2 = 01, keep C=1
    signature(3, 0x01, z=False, c=True)
    emit(0x315B, 0x0411)  # 5A < 5B; XOR R1,R1 = 00, keep C=0
    signature(1, 0x00, z=True, c=False)
    emit(0x3101, 0x0311)  # Compare 00 < 01, then OR R1,R1 sets Z and keeps C=0
    signature(1, 0x00, z=True, c=False)
    emit(0x0512)          # MOV R1,R2 writes 81 but keeps Z=1 and C=0
    signature(1, 0x81, z=True, c=False)
    emit(0x0730)          # SHR 01 -> 00, shifted-out 1 sets C
    signature(3, 0x00, z=True, c=True)
    emit(0x0710)          # SHR 81 -> 40, not a sign-extending shift
    signature(1, 0x40, z=False, c=True)
    emit(0x0710)          # SHR 40 -> 20, shifted-out 0 clears C
    signature(1, 0x20, z=False, c=False)
    emit(0x3100, 0x0513)  # 20 > 00; MOV R1,R3 writes zero but keeps Z=0, C=1
    signature(1, 0x00, z=False, c=True)
    emit(0x6400)
    await check_flash_trace(dut, words, trace)


async def check_ram_program(dut, program, expected_ram_frames, expected_out, initial, writes, delay_ps):
    """Run sequential words to HLT; key the expected RAM frames by word PC."""
    image = b''.join(word.to_bytes(2, 'big') for word in program)
    ram = RamA(initial, delay_ps=delay_ps)
    final_ram = bytes(writes.get(addr, byte) for addr, byte in enumerate(ram.data))
    monitor = CpuSpiMonitor()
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
        check_fetch_word(flash, pc)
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


@cocotb.test(timeout_time=1, timeout_unit='ms')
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


@cocotb.test(timeout_time=1, timeout_unit='ms')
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


@cocotb.test(timeout_time=1, timeout_unit='ms')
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


def check_fetch_word(frame, pc):
    assert frame.device == 'flash' and not frame.aborted and frame.byte_address == 2 * pc
    if frame.continuation_address is None:
        assert frame.header == b'\x03' + (2 * pc).to_bytes(3, 'big')
        assert frame.pulses == len(frame.falls_ps) == 48
    else:
        assert not frame.header and frame.pulses == len(frame.falls_ps) == 16


class StopBench:
    """Drive the top-level pins and wait on independently decoded SPI traffic."""

    def __init__(self, dut, words, initial_ram=b''):
        self.dut = dut
        image = words if isinstance(words, bytes) else b''.join(word.to_bytes(2, 'big') for word in words)
        self.flash = Flash(image)
        self.ram = RamA(initial_ram)
        self.monitor = CpuSpiMonitor()
        self.stop = Event()

    async def tick(self):
        await RisingEdge(self.dut.clk)
        await Timer(10, unit='ns')

    async def start(self):
        self.dut.ena.value = 1
        self.dut.ui_in.value = 0
        self.dut.uio_in.value = 0
        self.dut.rst_n.value = 0
        cocotb.start_soon(Clock(self.dut.clk, 100, unit='ns').start(start_high=False))
        await self.reset()
        self.service = cocotb.start_soon(
            SpiPins(self.dut, self.flash, self.ram, self.monitor).run(self.stop))

    async def reset(self):
        self.dut.rst_n.value = 0
        for _ in range(2):
            await self.tick()
            self.idle(0)
            await FallingEdge(self.dut.clk)
            await Timer(10, unit='ns')
        self.dut.rst_n.value = 1

    async def close(self):
        self.stop.set()
        await self.service

    def idle(self, out):
        assert int(self.dut.uio_oe.value) == 0xFB
        assert int(self.dut.uio_out.value) == 0xF1, 'SPI must be idle'
        assert int(self.dut.uo_out.value) == out, f'expected display {out:02X}'
        assert self.monitor.active is None

    async def stay_idle(self, count, out, cycles=60):
        for _ in range(cycles):
            await self.tick()
            self.idle(out)
            assert len(self.monitor.frames) == count, 'unexpected additional SPI frame'

    async def frame(self, index):
        for _ in range(60):  # at most one full frame with CPU sequencing
            if len(self.monitor.frames) > index:
                return self.monitor.frames[index]
            await self.tick()
        raise AssertionError(f'frame {index} did not complete')

    async def fetch(self, index, pc):
        frame = await self.frame(index)
        check_fetch_word(frame, pc)

    async def flash_rise(self, pulse):
        for _ in range(60):
            await FallingEdge(self.dut.clk)
            await Timer(10, unit='ns')
            frame = self.monitor.active
            if frame and frame.device == 'flash' and frame.pulses == pulse:
                return frame
        raise AssertionError(f'flash rise {pulse} not seen')

    async def ram_pulse(self, pulse):
        for _ in range(60):
            await FallingEdge(self.dut.clk)  # nominal SCK rising edge during a burst
            await Timer(10, unit='ns')
            frame = self.monitor.active
            if frame and frame.device == 'ram' and frame.pulses == pulse:
                return frame
        raise AssertionError(f'RAM pulse {pulse} not seen')


@cocotb.test(timeout_time=50, timeout_unit='us')
async def mov_continues_one_adjacent_flash_word(dut):
    bench = StopBench(dut, (0x20A5, 0x0510, 0x6310, 0x6400))  # ADDI leaves MOV fresh
    await bench.start()
    await bench.fetch(0, 0)
    await bench.fetch(1, 1)
    assert not int(dut.uio_out.value) & 1, 'MOV must keep CS low for its adjacent word'
    await bench.fetch(2, 2)
    await bench.fetch(3, 3)
    await bench.stay_idle(4, 0xA5)
    raw = bench.monitor.physical.frames
    assert [f.pulses for f in raw] == [48, 64, 48]
    assert raw[1].header == bytes.fromhex('03 00 00 02')
    assert len(raw[1].falls_ps) == 64 and raw[1].hold_ps == 100_000
    assert raw[1].miso_bits[32:] == [int(b) for b in f'{0x05106310:032b}']
    await bench.close()


@cocotb.test(timeout_time=100, timeout_unit='us')
async def ldi_continues_once_and_preserves_flags(dut):
    # CMPI R0,0 sets Z=C=1. For each destination a fresh LDI is followed
    # by another LDI to a different register, then OUT of the first one.
    # That third word must have a new header, even though word two is LDI.
    # Self MOVs occupy the OUT continuations so that each tested LDI stays fresh.
    words = (0x3000, 0x1096, 0x115A, 0x6300, 0x0500, 0x11A5, 0x1269, 0x6310,
             0x0500, 0x123C, 0x13C3, 0x6320, 0x0500, 0x13E1, 0x100F, 0x6330,
             0x9012, 0x6400, 0xB014, 0x6400, 0x6400)
    bench = StopBench(dut, words)
    await bench.start()
    pair_heads = (1, 3, 5, 7, 9, 11, 13, 15)
    for index, pc in enumerate((*range(17), 18, 20)):
        await bench.fetch(index, pc)
        frame = bench.monitor.frames[index]
        assert (frame.continuation_address is not None) == (pc - 1 in pair_heads), (
            f'word {pc}: wrong fresh/continued word')
        if pc in (4, 8, 12, 16):
            assert int(dut.uo_out.value) == {4: 0x96, 8: 0xA5, 12: 0x3C, 16: 0xE1}[pc]
    await bench.stay_idle(19, 0xE1)
    pairs = [frame for frame in bench.monitor.physical.frames if frame.pulses == 64]
    assert [frame.byte_address for frame in pairs] == [2 * pc for pc in pair_heads]
    for frame, pc in zip(pairs, pair_heads):
        assert frame.miso_bits[32:] == [int(bit) for word in words[pc:pc + 2] for bit in f'{word:016b}']
    await bench.close()


@cocotb.test(timeout_time=100, timeout_unit='us')
async def fresh_out_changes_out_at_fall_48(dut):
    await check_fresh_out_at_fall_48(dut, debug=False)


@cocotb.test(timeout_time=100, timeout_unit='us')
async def fresh_out_changes_debug_pc_at_fall_48(dut):
    await check_fresh_out_at_fall_48(dut, debug=True)


async def check_fresh_out_at_fall_48(dut, debug):
    # Initialize four distinct registers, then set both flags with CMPI.
    # Each fresh OUT is followed by a different OUT, which cannot extend CS.
    values = (0x96, 0x5A, 0xC3, 0xE1)
    words = [0x1000 | (r << 8) | value for r, value in enumerate(values)]
    words += [0x3096]
    for r in range(4):
        words += [0x6300 | (r << 4), 0x6300 | (((r + 1) % 4) << 4)]
    words += [0x900F, 0x6400, 0xB011, 0x6400, 0x6400]
    bench = StopBench(dut, words)
    await bench.start()
    if debug:
        dut.ui_in.value = 0x80
    for pc in range(5):
        await bench.fetch(pc, pc)
    held = 0
    for r, pc in enumerate(range(5, 13, 2)):
        raw = await bench.flash_rise(48)
        assert raw.byte_address == 2 * pc and len(raw.falls_ps) == 47
        assert int(dut.uo_out.value) == (pc if debug else held), 'display changed before fall 48'
        await bench.tick()
        assert len(raw.falls_ps) == 48
        assert int(dut.uo_out.value) == (pc + 1 if debug else values[r]), (
            'fresh OUT must retire at fall 48')
        assert int(dut.uio_out.value) & 1 == 0, 'flash deselected at the pair boundary'
        if debug:
            # Reveal the fresh OUT while the adjacent word is still shifting.
            dut.ui_in.value = 0
            await bench.tick()
            assert int(dut.uo_out.value) == pc + 1
            await bench.tick()
            assert int(dut.uo_out.value) == values[r]
            dut.ui_in.value = 0x80
            await bench.tick()
            assert int(dut.uo_out.value) == values[r]
            await bench.tick()
            assert int(dut.uo_out.value) == pc + 1
        await bench.fetch(pc, pc)
        await bench.fetch(pc + 1, pc + 1)
        assert bench.monitor.frames[pc + 1].continuation_address == 2 * (pc + 1)
        assert raw.pulses == len(raw.falls_ps) == 64
        assert raw.miso_bits[32:] == [int(bit) for word in words[pc:pc + 2] for bit in f'{word:016b}']
        assert int(dut.uo_out.value) == (pc + 1 if debug else values[r]), (
            'continued OUT must not retire on fall 64')
        held = values[(r + 1) % 4]
        await bench.tick()  # decode
        assert int(dut.uo_out.value) == (pc + 1 if debug else values[r])
        await bench.tick()  # ordinary retirement of the continuation
        assert int(dut.uo_out.value) == (pc + 2 if debug else held)
    for index, pc in enumerate((13, 15, 17), start=13):
        await bench.fetch(index, pc)  # fresh headers; both flag branches must be taken
        assert bench.monitor.frames[index].continuation_address is None
    await bench.stay_idle(16, 17 if debug else held)
    if debug:
        dut.ui_in.value = 0
        await bench.tick()
        bench.idle(17)
        await bench.tick()
        bench.idle(held)  # debug cannot overwrite OUT, and OUT writes under debug
    await bench.close()


@cocotb.test(timeout_time=100, timeout_unit='us')
async def halt_suppressed_out_writes_only_at_ordinary_retirement(dut):
    bench = StopBench(dut, (0x20A5, 0x6300, 0x6400))
    await bench.start()
    await bench.fetch(0, 0)
    raw = await bench.flash_rise(46)
    assert raw.byte_address == 2
    dut.ui_in.value = 0x40
    for edge in ('fall 46', 'fall 47', 'fall 48', 'release', 'decode'):
        await bench.tick()
        assert int(dut.uo_out.value) == 0, f'suppressed OUT wrote early at {edge}'
    await bench.tick()  # execute, not the pairing edge
    bench.idle(0xA5)
    assert raw.pulses == len(raw.falls_ps) == 48
    await bench.stay_idle(2, 0xA5, cycles=5)
    dut.ui_in.value = 0
    await bench.fetch(2, 2)
    assert bench.monitor.frames[2].continuation_address is None
    await bench.stay_idle(3, 0xA5)
    await bench.close()


@cocotb.test(timeout_time=100, timeout_unit='us')
async def reset_overrides_fresh_out_at_fall_48(dut):
    bench = StopBench(dut, (0x1096, 0x11A5, 0x6300, 0x2201, 0x6310, 0x6400))
    await bench.start()
    for pc in range(4):
        await bench.fetch(pc, pc)
    raw = await bench.flash_rise(48)
    assert raw.byte_address == 8 and len(raw.falls_ps) == 47
    assert int(dut.uo_out.value) == 0x96
    dut.rst_n.value = 0
    await bench.tick()  # same edge that would otherwise display A5 and pair
    bench.idle(0)
    assert len(bench.monitor.frames) == 5
    assert bench.monitor.frames[-1].aborted and raw.pulses == 48
    dut.rst_n.value = 1
    await bench.tick()
    bench.idle(0)
    await bench.tick()
    assert int(dut.uio_out.value) == 0xF0
    await bench.fetch(5, 0)
    await bench.close()


@cocotb.test(timeout_time=200, timeout_unit='us')
@cocotb.parametrize(starter=[0x0510, 0x11A5, 0x6300])
async def paired_fetch_halt_resume_and_reset(dut, starter):
    # Fresh MOV/LDI seed R1; fresh OUT reads the already-seeded R0.
    # HALT on either side must suppress the continuation or drain the store.
    register = 0 if starter == 0x6300 else 1
    bench = StopBench(dut, (0x20A5, starter, 0x50E1 | (register << 8),
                            0x6300 | (register << 4), 0x6400))
    await bench.start()
    # At rise 47 the raw level changes in time for only the first sampling
    # stage before the decision; using raw HALT or ui_meta would stop too soon.
    for pulse, stop_pc in ((44, 2), (46, 2), (47, 3), (49, 3)):
        base = len(bench.monitor.frames)
        bench.ram.data[0xE1] = 0x5A
        dut.ui_in.value = 0x80
        await bench.fetch(base, 0)
        f = await bench.flash_rise(pulse)
        dut.ui_in.value = 0xC0
        checked_edges = 0
        if pulse == 46:
            for _ in range(3):  # falls 46 through 48: no early PC advance
                await bench.tick()
                assert int(dut.uo_out.value) == 1
            await bench.tick()  # release flash
            assert int(dut.uo_out.value) == 1
            await bench.tick()  # decode
            assert int(dut.uo_out.value) == 1
            await bench.tick()  # ordinary retirement
            assert int(dut.uo_out.value) == 2
            checked_edges = 6
        if pulse == 47:
            assert int(dut.uo_out.value) == 1
            await bench.tick()  # fall 47: only ui_meta has sampled HALT
            assert int(dut.uo_out.value) == 1
            await bench.tick()  # fall 48: retire, even as ui_sync samples HALT
            assert int(dut.uo_out.value) == 2, 'PC must advance at the pairing edge'
            checked_edges = 2
        for _ in range(97 - checked_edges):
            await bench.tick()
        n = base + (2 if stop_pc == 2 else 4)
        await bench.stay_idle(n, stop_pc, cycles=4)
        assert bench.ram.data[0xE1] == (0x5A if stop_pc == 2 else 0xA5)
        assert len(f.falls_ps) == f.pulses == (48 if stop_pc == 2 else 64)
        if starter == 0x6300:
            dut.ui_in.value = 0x40
            await bench.tick()
            await bench.tick()
            bench.idle(0xA5)  # including a suppressed OUT, before any later OUT executes
        dut.ui_in.value = 0
        if stop_pc == 2:
            await bench.fetch(base + 2, 2)
            assert bench.monitor.frames[base + 2].continuation_address is None
        store = await bench.frame(base + 3)
        assert store.mosi_bytes == bytes.fromhex('02 00 00 E1 A5')
        await bench.fetch(base + 4, 3)
        await bench.fetch(base + 5, 4)
        await bench.stay_idle(base + 6, 0xA5)
        await bench.reset()
    base = len(bench.monitor.frames)
    await bench.fetch(base, 0)
    await bench.fetch(base + 1, 1)  # continuation is in progress
    dut.rst_n.value = 0
    await bench.tick()
    bench.idle(0)
    assert bench.monitor.frames[-1].aborted and bench.monitor.frames[-1].byte_address == 4
    dut.rst_n.value = 1
    await bench.tick()
    bench.idle(0)
    await bench.tick()
    assert int(dut.uio_out.value) == 0xF0, 'expected first flash select on edge two'
    await bench.fetch(base + 3, 0)
    await bench.close()


@cocotb.test(timeout_time=80, timeout_unit='us')
@cocotb.parametrize(wrap_word=[0x0510, 0x11A5, 0x6300])
async def upper_address_bits_and_pair_opcode_at_wrap_refetch(dut, wrap_word):
    # Walk the upper address lines one at a time. Return to zero with a
    # changed flag so that running the wrap successor is externally visible.
    words = {0: 0x9004, 1: 0x8200, 4: 0x6310, 5: 0x6400,
             0x200: 0x8400, 0x400: 0x8800, 0x800: 0x10A5,
             0x801: 0x30A5, 0x802: 0x8FFF, 0xFFF: wrap_word}
    pcs = (0, 1, 0x200, 0x400, 0x800, 0x801, 0x802, 0xFFF, 0, 4, 5)
    if wrap_word == 0x6300:
        words[4] = 0x6300  # retain the visible result from the wrapping OUT
    await check_flash_trace(dut, words, [
        (pc, 0xA5 if pc == 5 or (wrap_word == 0x6300 and index >= 8) else 0)
        for index, pc in enumerate(pcs)
    ])


@cocotb.test(timeout_time=150, timeout_unit='us')
async def reset_has_unconditional_deselected_cycle(dut):
    # LD R0,[E1]; ST R0,[E2]; HLT. Observe only the pins. Do not assume
    # anything about the addressed RAM byte immediately after a store abort.
    bench = StopBench(dut, (0x40E1, 0x50E2, 0x6400), bytes(225) + b'\x96')
    await bench.start()

    async def restart():
        # Count from the LAST sampled low edge, even on repeated reset.
        await bench.tick()
        bench.idle(0)
        await bench.tick()
        assert int(dut.uio_out.value) == 0xF0, 'expected first flash select on edge two'
        assert bench.monitor.active.device == 'flash'

    async def sampled_reset(edges, active=None):
        prior = int(dut.uio_out.value)
        count = len(bench.monitor.frames)
        dut.rst_n.value = 0
        await Timer(5, unit='ns')
        assert int(dut.uio_out.value) == prior, 'reset acted before a rising edge'
        for _ in range(edges):
            await bench.tick()
            bench.idle(0)
        if active is not None:
            assert bench.monitor.frames[count:] == [active] and active.aborted
        else:
            assert len(bench.monitor.frames) == count
        dut.rst_n.value = 1
        await restart()

    await restart()  # cold, two reset samples
    # Abort the first flash read on an active SCK phase, before its header ends.
    await FallingEdge(dut.clk)
    await Timer(10, unit='ns')
    flash = bench.monitor.active
    assert flash.pulses == 1
    await sampled_reset(1, flash)
    await bench.fetch(1, 0)
    await sampled_reset(1, await bench.ram_pulse(35))  # mid-LD
    await bench.fetch(3, 0)
    load = await bench.frame(4)
    assert load.device == 'ram' and not load.aborted and load.header == bytes.fromhex('03 00 00 E1')
    await bench.fetch(5, 1)
    await sampled_reset(1, await bench.ram_pulse(35))  # mid-ST
    # Execute again from word zero, not the interrupted word's successor.
    await bench.fetch(7, 0)
    await bench.frame(8)
    await bench.fetch(9, 1)
    store = await bench.frame(10)
    assert store.mosi_bytes == bytes.fromhex('02 00 00 E2 96') and not store.aborted
    await bench.fetch(11, 2)
    await bench.stay_idle(12, 0)
    await sampled_reset(1)  # idle, exactly one sampled edge
    await bench.fetch(12, 0)
    await sampled_reset(3, await bench.ram_pulse(2))  # repeated sampled edges
    await bench.fetch(14, 0)
    await bench.close()


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def input_byte_includes_halt_and_debug_and_preserves_flags(dut):
    bench = StopBench(dut, (
        0x3000, 0x6200, 0xAFFF, 0xCFFF, 0x6300,  # Z=C=1; IN R0; OUT R0
        0x3101, 0x6230, 0x9FFF, 0xBFFF, 0x6330,  # Z=C=0; IN R3; OUT R3
        0x6400,
    ))
    await bench.start()
    await bench.fetch(0, 0)
    # Assert halt only once the IN instruction is in flight, then give the
    # switch byte time to settle before execution. Halt must wait for retirement.
    for _ in range(60):
        await bench.tick()
        if bench.monitor.active is not None:
            break
    else:
        raise AssertionError('IN fetch did not start')
    dut.ui_in.value = 0xED
    await bench.fetch(1, 1)
    await bench.tick()  # DECODE or EXECUTE may still be pending when CS rises
    await bench.tick()
    await bench.stay_idle(2, 2)  # debug must show the next PC, not the IN's PC

    dut.ui_in.value = 0x1B  # resume with both control bits clear; exercise all six low bits across the two reads
    for pc in range(2, 11):
        await bench.fetch(pc, pc)
        if pc == 5:
            assert int(dut.uo_out.value) == 0xED, 'IN lost one or more switch bits'
    await bench.stay_idle(11, 0x1B)
    await bench.close()


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def boundary_halt_drains_store_and_resumes_next_word(dut):
    # LDI R1,96; OUT R1; ST R1,[E1]; HLT.
    bench = StopBench(dut, (0x1196, 0x6310, 0x51E1, 0x6400))
    await bench.start()
    for base, pulse in enumerate((1, 16, 40)):  # command, address, final data bit
        start = base * 5
        for pc in range(3):
            await bench.fetch(start + pc, pc)
        await bench.ram_pulse(pulse)
        dut.ui_in.value = 0x40
        store = await bench.frame(start + 3)
        assert store.device == 'ram' and not store.aborted
        assert store.pulses == len(store.falls_ps) == 40
        assert store.mosi_bytes == bytes.fromhex('02 00 00 E1 96')
        assert bench.ram.data[0xE1] == 0x96
        await bench.stay_idle(start + 4, 0x96)

        dut.ui_in.value = 0xC0
        await bench.tick()
        bench.idle(0x96)
        await bench.stay_idle(start + 4, 3, cycles=3)
        dut.ui_in.value = 0x40
        await bench.tick()
        bench.idle(3)
        await bench.stay_idle(start + 4, 0x96, cycles=3)

        dut.ui_in.value = 0
        await bench.fetch(start + 4, 3)
        await bench.stay_idle(start + 5, 0x96)
        if pulse != 40:
            await bench.reset()
    await bench.close()


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def instruction_halt_ignores_release_and_reset_restarts_even_with_ena_low(dut):
    halt_words = (0x6400, 0x7000, 0x0800, 0x6500)  # HLT, reserved primary, undefined subops
    show = (0x6300, 0x6310, 0x6320, 0x6330)  # OUT R0 through OUT R3
    seed = (0x1012, 0x1134, 0x1256, 0x1378)
    halt_pc = len(show + seed + show)

    def program(stop_word):
        return show + seed + show + (stop_word, 0x6300)

    bench = StopBench(dut, program(halt_words[0]))
    await bench.start()
    dut.ena.value = 0  # template selection is not a clock enable inside the CPU
    start = 0
    for case, stop_word in enumerate(halt_words):
        if case:
            bench.flash.image = b''.join(word.to_bytes(2, 'big') for word in program(stop_word))
        for pc in range(halt_pc + 1):
            await bench.fetch(start + pc, pc)
            if pc < 4 or 8 <= pc < 12:
                # Check each OUT directly: a fresh pair has retired at fall 48;
                # a continued OUT retires two edges after the CS release.
                frame = bench.monitor.frames[start + pc]
                if frame.continuation_address is not None:
                    await bench.tick()
                    await bench.tick()
                expected = 0 if pc < 4 else seed[pc - 8] & 0xFF
                assert int(dut.uo_out.value) == expected, f'wrong value for OUT at PC {pc}'
        start += halt_pc + 1
        await bench.stay_idle(start, 0x78)

        dut.ui_in.value = 0xC0
        await bench.tick()
        await bench.stay_idle(start, halt_pc, cycles=3)
        dut.ui_in.value = 0x80  # release boundary HALT without leaving debug view
        await bench.stay_idle(start, halt_pc)
        dut.ui_in.value = 0x40  # request HALT again before the reset
        await bench.tick()
        await bench.stay_idle(start, 0x78, cycles=3)

        dut.rst_n.value = 0
        await Timer(5, unit='ns')
        bench.idle(0x78)  # assertion alone must not affect OUT or the bus
        await bench.reset()  # sampled reset overrides the held HALT input
        dut.ui_in.value = 0
    await bench.fetch(start, 0)  # also verify restart after the final undefined opcode
    await bench.close()


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def unused_out_operand_bits_do_not_decode_as_undefined_suboperation(dut):
    # The current OUT implementation ignores bits the assembler emits as zero.
    # This is a decoder distinction, not a promise of portable noncanonical code.
    await check_flash_trace(dut, {0: 0x1196, 1: 0x631F, 2: 0x6400},
                            [(0, 0), (1, 0), (2, 0x96)])


@cocotb.test(timeout_time=1, timeout_unit='ms')
async def warm_reset_at_boundary_and_mid_ram_frame(dut):
    # JZ/JC would go off-trace if reset left either flag set. OUT R2 exposes
    # stale register state before CMPI sets both flags and LD updates R2.
    words = (0x900C, 0xB00C, 0x6320, 0x3000, 0x42E1, 0x6320, 0x1196, 0x51E1, 0x6400)
    initial = bytearray(256)
    initial[0xE0:0xE3] = bytes.fromhex('5A A7 A5')
    bench = StopBench(dut, words, initial)
    await bench.start()

    async def through_load_fetch(start):
        for pc in range(5):
            await bench.fetch(start + pc, pc)
            assert int(dut.uo_out.value) == 0, 'reset must clear OUT and R2'
        return start + 5

    async def through_store_fetch(load_index, expected):
        load = await bench.frame(load_index)
        assert load.device == 'ram' and load.header == bytes.fromhex('03 00 00 E1')
        assert not load.aborted and load.pulses == len(load.falls_ps) == 40
        for pc in range(5, 8):
            await bench.fetch(load_index + pc - 4, pc)
            if pc == 6:
                assert int(dut.uo_out.value) == expected, 'unexpected completed LD result'
        return load_index + 4

    async def abort_frame(index, pulse, header):
        active = await bench.ram_pulse(pulse)
        assert active.header == header
        pins = int(dut.uio_out.value)
        dut.rst_n.value = 0
        await Timer(5, unit='ns')
        assert int(dut.uio_out.value) == pins, 'reset changed SPI before sampling edge'
        await bench.tick()
        bench.idle(0)
        frame = await bench.frame(index)
        assert frame is active and frame.aborted, 'in-flight RAM frame was not marked aborted'
        assert frame.pulses == len(frame.falls_ps) == pulse
        await bench.stay_idle(index + 1, 0, cycles=3)
        dut.rst_n.value = 1

    load_index = await through_load_fetch(0)
    await abort_frame(load_index, 35, bytes.fromhex('03 00 00 E1'))  # 3 data bits, not a byte
    load_index = await through_load_fetch(load_index + 1)
    store_index = await through_store_fetch(load_index, 0xA7)
    await bench.ram_pulse(40)
    dut.ui_in.value = 0x40
    store = await bench.frame(store_index)
    assert store.device == 'ram' and not store.aborted
    assert store.mosi_bytes == bytes.fromhex('02 00 00 E1 96')
    await bench.stay_idle(store_index + 1, 0xA7)
    await bench.reset()  # orderly reset: the final frame already completed normally
    dut.ui_in.value = 0
    assert bench.ram.data[0xE0:0xE3] == bytes.fromhex('5A 96 A5')

    load_index = await through_load_fetch(store_index + 1)
    store_index = await through_store_fetch(load_index, 0x96)
    await abort_frame(store_index, 35, bytes.fromhex('02 00 00 E1'))
    # An interrupted store has no portable rollback guarantee (ADR 0002).
    await through_load_fetch(store_index + 1)
    await bench.close()
