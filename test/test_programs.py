# SPDX-License-Identifier: Apache-2.0
"""Teaching programs and an independent, pin-level architectural scoreboard."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import sys

import cocotb
from cocotb.triggers import RisingEdge, Timer
from cocotb.utils import get_sim_time

from test import StopBench

# Import the real host assembler, not a duplicate in the simulator.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.assemble import assemble

PROGRAMS = Path(__file__).with_name('programs')
CLOCK_PS = 100_000


def program(name):
    return (PROGRAMS / f'{name}.asm').read_text(encoding='utf-8')


def wire_bits(data):
    return [(byte >> bit) & 1 for byte in data for bit in range(7, -1, -1)]


def clocks(start, end):
    # Both timestamps are rising-edge events; round away functional settling.
    return (end - start + CLOCK_PS // 2) // CLOCK_PS


@dataclass(frozen=True)
class Step:
    pc: int
    op: str
    out: int = 0  # expected held OUT after retirement
    ram: tuple[bytes, bytes] | None = None  # expected MOSI prefix, MISO payload


async def run_trace(dut, image, trace, *, ui=0, initial=bytes(256), final=None,
                    tail_pc=None, endpoint_clocks=None):
    """Check completed frames and OUT. A bin is earned at the checked successor."""
    bench = StopBench(dut, image, initial)
    await bench.start()
    release = int(get_sim_time(unit='ps'))
    # StopBench releases reset 10 ns after a falling edge.
    last_reset_edge = release - 60_000
    dut.ui_in.value = ui
    index, held, previous = 0, 0, None
    bins, durations, outputs = Counter(), defaultdict(set), []
    assert trace, 'expected at least one instruction'

    def starts_pair(step, frame):
        return (frame.continuation_address is None and step.op in ('MOV', 'LDI', 'OUT')
                and step.pc != 0xFFF)

    async def fetch(pc, step=None):
        nonlocal index
        await bench.fetch(index, pc)
        frame = bench.monitor.frames[index]
        # A fresh paired OUT retires before the monitor publishes its word.
        expected = step.out if step and step.op == 'OUT' and starts_pair(step, frame) else held
        assert int(dut.uo_out.value) == expected, f'word {pc:03X}: expected OUT={expected:02X}'
        index += 1
        return frame

    def retire(step, flash, end, successor=None):
        bins[step.op] += 1
        elapsed = clocks(flash.start_ps, end)
        continuation = flash.continuation_address is not None
        # Only an eligible fresh word can share CS with the adjacent word.
        pair = starts_pair(step, flash)
        if successor is not None:
            assert (successor.continuation_address is not None) == pair, 'wrong fresh/continued fetch'
        expected = (49 if step.op == 'HLT' else 48 if pair else
                    LONGEST_INSTRUCTION_AND_RECOVERY if step.ram is not None else 52)
        if continuation:
            expected -= 32
        assert elapsed == expected, f'{step.op} at word {step.pc:03X}: {elapsed} clocks, expected {expected}'
        durations[step.op].add(elapsed)

    for step in trace:
        flash = await fetch(step.pc, step)
        if index >= 3 and bench.monitor.frames[index - 2].device == 'ram':
            previous_ram = bench.monitor.frames[index - 2]
            assert clocks(previous_ram.end_ps, flash.start_ps) == 2, 'RAM recovery must be two clocks'
            assert previous_ram.pulses == 40
            assert clocks(previous_ram.start_ps, previous_ram.end_ps) == 41, 'do not extend active RAM frame'
        if previous is None:
            startup = clocks(last_reset_edge, flash.start_ps)
            assert startup == 2, f'first fetch after {startup} clocks, expected 2'
        else:
            retire(*previous, flash.start_ps, flash)
        if step.ram is not None:
            frame = await bench.frame(index)
            mosi, miso = step.ram
            assert frame.device == 'ram' and not frame.aborted
            assert frame.mosi_bytes[:len(mosi)] == mosi, f'word {step.pc:03X}: wrong RAM request'
            if miso:
                assert frame.miso_bits[32:] == wire_bits(miso), f'word {step.pc:03X}: wrong RAM read byte'
            assert int(dut.uo_out.value) == held, 'RAM access changed OUT'
            index += 1
        if step.op == 'OUT':
            if not starts_pair(step, flash):
                await bench.tick()  # decode after the flash CS release
                await bench.tick()  # ordinary retirement before the next select
            visible = int(dut.uo_out.value)
            assert visible == step.out, f'OUT at word {step.pc:03X}: expected {step.out:02X}'
            outputs.append(visible)  # includes repeated values (e.g. Fibonacci)
        held, previous = step.out, (step, flash)

    if tail_pc is None:
        assert step.op == 'HLT'
        # Release is the externally visible start of idle. No new select is
        # allowed during the following quiet window; HLT execution itself is hidden.
        await bench.stay_idle(index, held)
        retire(*previous, flash.end_ps)
        dut.ui_in.value = 0x80
        await bench.tick()  # first synchronizer stage
        await bench.stay_idle(index, step.pc & 0xFF, cycles=3)
    else:
        tail = await fetch(tail_pc)
        retire(*previous, tail.start_ps, tail)
        elapsed = clocks(bench.monitor.frames[0].start_ps, tail.start_ps)
        dut._log.info('First flash select to checked successor at PC %03X: %d CPU clocks', tail_pc, elapsed)
    if tail_pc is None:
        elapsed = clocks(bench.monitor.frames[0].start_ps, flash.end_ps)
        dut._log.info('First flash select to HLT sustained idle: %d CPU clocks', elapsed)
    if endpoint_clocks is not None:
        assert elapsed == endpoint_clocks, f'endpoint at {elapsed} clocks, expected {endpoint_clocks}'
    assert bytes(bench.ram.data) == (initial if final is None else final), 'wrong final RAM image'
    await bench.close()
    dut._log.info('Startup: %d clock(s); checked bins: %s; clocks per bin: %s',
                  startup, dict(sorted(bins.items())),
                  {op: sorted(values) for op, values in sorted(durations.items())})
    return bins, outputs


async def clocks_to_visible_out(dut, value, limit):
    """Time first select and first visible target at the same clk sample offset."""
    first = None
    for edge in range(limit):
        await RisingEdge(dut.clk)
        await Timer(10, unit='ns')
        if first is None and not (int(dut.uio_out.value) & 1):
            first = edge
        if first is not None and int(dut.uo_out.value) == value:
            return edge - first
    raise AssertionError(f'OUT did not reach {value:02X}')


@cocotb.test(timeout_time=100, timeout_unit='us')
async def assembled_ram_round_trip(dut):
    # Hand-derived trace and sentinels, independent of the emitted flash image.
    initial = bytearray(256)
    initial[0xE0:0xE3] = bytes.fromhex('5A 0F A5')
    final = initial.copy()
    final[0xE1] = 0x96
    timer = cocotb.start_soon(clocks_to_visible_out(dut, 0x96, 400))
    _, outputs = await run_trace(dut, assemble(program('ram_round_trip')), [
        Step(0, 'LDI'), Step(1, 'LDI'),
        Step(2, 'ST abs', ram=(bytes.fromhex('02 00 00 E1 96'), b'')),
        Step(3, 'LD ind', ram=(bytes.fromhex('03 00 00 E1'), b'\x96')),
        Step(4, 'OUT', 0x96), Step(5, 'HLT', 0x96),
    ], initial=bytes(initial), final=bytes(final), endpoint_clocks=321)
    assert outputs == [0x96]
    out_clocks = await timer
    dut._log.info('First flash select to RAM round-trip OUT=96: %d CPU clocks', out_clocks)
    assert out_clocks == 304


@cocotb.test(timeout_time=100, timeout_unit='us')
async def paired_ram_and_halt_cycle_counts(dut):
    # Each MOV opens a pair. Independently time ST, LD and HLT from fall 48,
    # including the actual RAM frames/recovery or the start of sustained idle.
    # OUT consumes a CMPI so that the final MOV can still pair with HLT.
    words = (0x2096, 0x0510, 0x51E1, 0x0520, 0x43E1, 0x6330, 0x3396, 0x0531, 0x6400)
    final = bytearray(256)
    final[0xE1] = 0x96
    _, outputs = await run_trace(dut, words, [
        Step(0, 'ADDI'), Step(1, 'MOV'),
        Step(2, 'ST abs', ram=(bytes.fromhex('02 00 00 E1 96'), b'')),
        Step(3, 'MOV'), Step(4, 'LD abs', ram=(bytes.fromhex('03 00 00 E1'), b'\x96')),
        Step(5, 'OUT', 0x96), Step(6, 'CMPI', 0x96), Step(7, 'MOV', 0x96), Step(8, 'HLT', 0x96),
    ], final=bytes(final))
    assert outputs == [0x96]


def counter_delay_iteration(value, outer, inner_count):
    yield Step(2, 'LDI', value)
    for inner in range(inner_count, 0, -1):
        yield Step(3, 'ADDI', value)
        yield Step(4, 'JNZ taken' if inner > 1 else 'JNZ fallthrough', value)
    yield Step(5, 'ADDI', value)
    yield Step(6, 'JNZ taken' if outer > 1 else 'JNZ fallthrough', value)


@cocotb.test(timeout_time=5, timeout_unit='ms')
async def assembled_counter_board_delay_iteration(dut):
    # Run the actual board image through the first complete 255-count inner
    # loop and check that it enters the next outer iteration, still showing 00.
    trace = [Step(0, 'OUT'), Step(1, 'LDI'), *counter_delay_iteration(0, 40, 255)]
    _, outputs = await run_trace(dut, assemble(program('counter')), trace,
                                 tail_pc=2, endpoint_clocks=26708)
    assert outputs == [0]


@cocotb.test(timeout_time=2, timeout_unit='ms')
async def assembled_software_paced_counter(dut):
    # Keep both taken and untaken delay branches; shrink only loop trip counts
    # for simulation. Also check the board build keeps the full delay operands.
    source = program('counter')
    board = assemble(source)
    assert board[2:6] == bytes.fromhex('12 28 11 FF')
    short = source.replace('LDI R2, 40', 'LDI R2, 2').replace('LDI R1, 255', 'LDI R1, 3')
    trace = []
    for value in range(8):
        trace.append(Step(0, 'OUT', value))
        if value == 7:
            break
        trace.append(Step(1, 'LDI', value))
        for outer in (2, 1):
            trace.extend(counter_delay_iteration(value, outer, 3))
        trace.extend((Step(7, 'ADDI', value), Step(8, 'JMP', value)))
    _, outputs = await run_trace(dut, assemble(short), trace, tail_pc=1, endpoint_clocks=7300)
    assert outputs == list(range(8))


@cocotb.test(timeout_time=500, timeout_unit='us')
async def assembled_fibonacci(dut):
    expected = list(bytes.fromhex('00 01 01 02 03 05 08 0D'))
    trace = [Step(0, 'LDI')]
    for index, value in enumerate(expected):
        trace.append(Step(1, 'OUT', value))
        if index < len(expected) - 1:
            trace.extend(Step(pc, op, value) for pc, op in enumerate(
                ('MOV', 'ADD', 'MOV', 'MOV', 'JMP'), start=2))
    # A protocol-independent timer: sample both events at the same offset from
    # clk. Keep the independent full sequence (including repeated 01) mandatory.
    timer = cocotb.start_soon(clocks_to_visible_out(dut, 0x0D, 3000))
    _, outputs = await run_trace(dut, assemble(program('fibonacci')), trace,
                                 tail_pc=2, endpoint_clocks=1744)
    assert outputs == expected
    out_clocks = await timer
    dut._log.info('First flash select to Fibonacci OUT=0D: %d CPU clocks', out_clocks)
    assert out_clocks == 1744


class DirectedTrace:
    """Pair handwritten canonical words with a separate expected pin trace."""

    def __init__(self):
        self.words = []
        self.trace = []
        self.held = 0

    def emit(self, word, op, *, out=None, ram=None):
        if out is not None:
            self.held = out
        self.trace.append(Step(len(self.words), op, self.held, ram))
        self.words.append(word)

    def show(self, register, value):
        self.emit(0x6300 | register << 4, 'OUT', out=value)

    def branch(self, opcode, op, taken=True):
        self.emit(opcode | (len(self.words) + 2 if taken else 0xFFF),
                  op if op == 'JMP' else f'{op} {"taken" if taken else "fallthrough"}')
        if taken:
            self.words.append(0x6400)  # fallthrough trap; not in the expected trace

    def flags(self, z, c):
        self.branch(0x9000, 'JZ', z)
        self.branch(0xA000, 'JNZ', not z)
        self.branch(0xB000, 'JC', c)
        self.branch(0xC000, 'JNC', not c)

    def image(self):
        return b''.join(word.to_bytes(2, 'big') for word in self.words)


@cocotb.test(timeout_time=3, timeout_unit='ms')
async def isa_reached_and_checked_bins(dut):
    p = DirectedTrace()
    for word in (0x10FF, 0x1101, 0x12E1, 0x13A5):
        p.emit(word, 'LDI')
    p.emit(0x0001, 'ADD')  # FF + 01 -> 00, carry
    p.show(0, 0)
    p.flags(True, True)
    p.emit(0x0101, 'SUB')  # 00 - 01 -> FF, borrow
    p.show(0, 0xFF)
    p.flags(False, False)
    p.emit(0x0203, 'AND')  # FF & A5 -> A5
    p.show(0, 0xA5)
    p.flags(False, False)
    p.emit(0x0313, 'OR')  # 01 | A5 -> A5
    p.show(1, 0xA5)
    p.flags(False, False)
    p.emit(0x0401, 'XOR')  # A5 ^ A5 -> 00
    p.show(0, 0)
    p.flags(True, False)
    p.emit(0x0502, 'MOV')
    p.show(0, 0xE1)
    p.flags(True, False)
    p.emit(0x0602, 'CMP')  # E1 == E1; compare must not overwrite R0
    p.show(0, 0xE1)
    p.flags(True, True)
    p.emit(0x0710, 'SHR')  # A5 -> 52, carry
    p.show(1, 0x52)
    p.flags(False, True)
    p.emit(0x235B, 'ADDI')  # A5 + 5B -> 00, carry
    p.show(3, 0)
    p.flags(True, True)
    p.emit(0x32E1, 'CMPI')
    p.show(2, 0xE1)
    p.flags(True, True)
    p.emit(0x6230, 'IN')
    p.show(3, 0x2D)
    p.flags(True, True)

    # Exercise each memory mode with C and Z both set, then both clear.
    # The aliased load must use old R2 as the address. In each case the
    # data's own zero-ness differs from the flags we expect to preserve.
    p.emit(0x53E1, 'ST abs', ram=(bytes.fromhex('02 00 00 E1 2D'), b''))
    p.flags(True, True)
    p.emit(0x41E1, 'LD abs', ram=(bytes.fromhex('03 00 00 E1'), b'\x2D'))
    p.show(1, 0x2D)
    p.flags(True, True)
    p.emit(0x6112, 'ST ind', ram=(bytes.fromhex('02 00 00 E1 2D'), b''))
    p.flags(True, True)
    p.emit(0x6022, 'LD ind', ram=(bytes.fromhex('03 00 00 E1'), b'\x2D'))
    p.show(2, 0x2D)
    p.flags(True, True)
    p.emit(0x30E2, 'CMPI')
    p.emit(0x1100, 'LDI')
    p.show(1, 0)
    p.flags(False, False)
    p.emit(0x0520, 'MOV')
    p.flags(False, False)
    p.emit(0x6112, 'ST ind', ram=(bytes.fromhex('02 00 00 E1 00'), b''))
    p.flags(False, False)
    p.emit(0x6022, 'LD ind', ram=(bytes.fromhex('03 00 00 E1'), b'\x00'))
    p.show(2, 0)
    p.flags(False, False)
    p.emit(0x52E2, 'ST abs', ram=(bytes.fromhex('02 00 00 E2 00'), b''))
    p.flags(False, False)
    p.emit(0x43E2, 'LD abs', ram=(bytes.fromhex('03 00 00 E2'), b'\x00'))
    p.show(3, 0)
    p.flags(False, False)
    p.branch(0x8000, 'JMP')
    p.emit(0x6400, 'HLT')

    initial = bytearray(256)
    initial[0xE0:0xE4] = bytes.fromhex('5A A7 B8 A5')
    final = initial.copy()
    final[0xE1:0xE3] = b'\0\0'
    bins, _ = await run_trace(dut, p.image(), p.trace, ui=0x2D,
                              initial=bytes(initial), final=bytes(final))
    required = {
        'ADD', 'SUB', 'AND', 'OR', 'XOR', 'MOV', 'CMP', 'SHR', 'LDI',
        'ADDI', 'CMPI', 'LD abs', 'ST abs', 'LD ind', 'ST ind', 'IN', 'OUT',
        'HLT', 'JMP', *(f'{op} {outcome}' for op in ('JZ', 'JNZ', 'JC', 'JNC')
                        for outcome in ('taken', 'fallthrough')),
    }
    assert bins.keys() == required, f'missing bins: {required - bins.keys()}'


# Current schedule, in CPU clocks: 48 flash pulses + one CS tail, two
# decode/execute edges to start RAM, 40 RAM pulses + one CS tail, then
# two deselected recovery cycles. Allow two synchronizer samples plus
# one cycle for request phase / boundary observation before considering
# the longest instruction already in flight at that point.
LONGEST_INSTRUCTION_AND_RECOVERY = 49 + 2 + 41 + 2
HALT_BOUND = 2 + 1 + LONGEST_INSTRUCTION_AND_RECOVERY


@cocotb.test(timeout_time=12, timeout_unit='ms')
@cocotb.parametrize(continued=[False, True])
async def halt_request_phase_sweep(dut, continued):
    # ADDI seeds a fresh ST; LDI seeds a continued ST. A missed boundary
    # must still drain the following full 94-clock fresh load in both cases.
    store_clocks = 62 if continued else LONGEST_INSTRUCTION_AND_RECOVERY
    bench = StopBench(dut, (0x1096 if continued else 0x2096, 0x50E1, 0x41E1, 0x6310, 0x6400))
    await bench.start()
    phases = 0
    worst_ps = 0
    outcomes = Counter()

    async def check_ram(index, write):
        frame = await bench.frame(index)
        assert frame.device == 'ram' and not frame.aborted
        if write:
            assert frame.mosi_bytes == bytes.fromhex('02 00 00 E1 96')
        else:
            assert frame.header == bytes.fromhex('03 00 00 E1')
            assert frame.miso_bits[32:] == wire_bits(b'\x96')
        return frame

    async def check_access(start, pc):
        await bench.fetch(start, pc)
        frame = await check_ram(start + 1, write=pc == 1)
        flash = bench.monitor.frames[start]
        assert (flash.continuation_address is not None) == (pc == 1 and continued)
        assert clocks(flash.start_ps, frame.end_ps) + 2 == (
            store_clocks if pc == 1 else LONGEST_INSTRUCTION_AND_RECOVERY)
        return frame

    async def tick_at_store_start(base):
        if continued:
            for _ in range(60):
                await bench.tick()
                frame = bench.monitor.active
                if frame and frame.device == 'flash' and len(frame.falls_ps) == 48:
                    return  # fall 48, not a CS transition
        else:
            await bench.fetch(base, 0)
            for _ in range(10):
                await bench.tick()
                frame = bench.monitor.active
                if frame and frame.device == 'flash':
                    return
        raise AssertionError('ST fetch did not start')

    for cycle in range(store_clocks):
        for phase_ns in (10, 90):  # both sides of the CPU rising-edge aperture
            context = f'request at ST fetch + {cycle} clocks, {phase_ns} ns'
            base = len(bench.monitor.frames)
            bench.ram.data[0xE1] = 0x5A  # ensure the store must commit each time
            dut.ui_in.value = 0x80  # leave debug on to identify the retired PC
            await tick_at_store_start(base)

            delay_ns = cycle * 100 + phase_ns - 10  # tick() is already 10 ns past clk rise
            if delay_ns:
                await Timer(delay_ns, unit='ns')
            dut.ui_in.value = 0xC0
            request_ps = int(get_sim_time(unit='ps'))

            await Timer(HALT_BOUND * CLOCK_PS, unit='ps')
            # Asserted after edge `cycle`: first synchronizer sample on
            # cycle+1, second on cycle+2, usable by the boundary on cycle+3.
            # Independently predict whether the next (fresh LD) select is blocked.
            pc = 2 if cycle + 3 <= store_clocks else 3
            count = base + (3 if pc == 2 else 5)
            assert len(bench.monitor.frames) == count, f'{context}: expected stop at PC {pc}'
            bench.idle(pc)  # correct next PC, deselected and no active transaction
            store = await check_access(base + 1, 1)
            last = store
            if pc == 3:
                last = await check_access(base + 3, 2)
                assert clocks(bench.monitor.frames[base + 1].start_ps,
                              bench.monitor.frames[base + 3].start_ps) == store_clocks
            assert bench.ram.data[0xE1] == 0x96, context
            latency_ps = last.end_ps + 2 * CLOCK_PS - request_ps  # include full deselected recovery
            assert 0 <= latency_ps <= HALT_BOUND * CLOCK_PS, context
            worst_ps = max(worst_ps, latency_ps)
            outcomes[pc] += 1
            phases += 1
            await bench.stay_idle(count, pc)  # one idle sample is insufficient

            dut.ui_in.value = 0
            if pc == 2:
                await check_access(base + 3, 2)
            await bench.fetch(base + 5, 3)  # OUT
            await bench.fetch(base + 6, 4)  # HLT
            await bench.stay_idle(base + 7, 0x96, cycles=4)
            await bench.reset()

    assert outcomes.keys() == {2, 3}, 'sweep did not hit both sides of the halt boundary'
    dut._log.info('Boundary halt (%d-clock ST): %d phases, stopped at PCs %s; worst to recovered idle '
                  '%g clocks (%g us), bound %d clocks', store_clocks, phases, dict(outcomes),
                  worst_ps / CLOCK_PS, worst_ps / 1_000_000, HALT_BOUND)
    await bench.close()
