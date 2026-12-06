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
