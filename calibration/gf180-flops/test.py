# SPDX-License-Identifier: Apache-2.0
import cocotb
from cocotb.triggers import Timer


@cocotb.test()
async def test_independent_rising_edge_capture(dut):
    """Four bare bits and four synchronously cleared bits, checked at the pins."""
    async def check_pins(expected, phase):
        await Timer(25, unit="ns")
        assert int(dut.uo_out.value) == expected, f"{phase}: expected 0x{expected:02x}"
        assert int(dut.uio_oe.value) == 0, "Calibration must not drive uio pads"
        assert int(dut.uio_out.value) == 0, "Unused uio output path must be tied low"

    dut.clk.value = 0
    dut.ena.value = 1
    dut.rst_n.value = 0
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    await Timer(25, unit="ns")
    dut.clk.value = 1
    await check_pins(0, "initial reset edge")
    dut.clk.value = 0
    await check_pins(0, "initial falling edge")
    dut.rst_n.value = 1

    previous = 0
    for sample in [1 << bit for bit in range(8)] + [0xFF ^ (1 << bit) for bit in range(8)] + [0xA5]:
        dut.ui_in.value = sample
        await check_pins(previous, "input changes before rising edge")
        dut.clk.value = 1
        await check_pins(sample, "independent capture on rising edge")
        dut.ui_in.value = sample ^ 0xFF
        await check_pins(sample, "input changes while clock is high")
        dut.clk.value = 0
        await check_pins(sample, "falling edge must not capture")
        previous = sample

    dut.rst_n.value = 0
    dut.ui_in.value = 0xFB
    await check_pins(0xA5, "asserting synchronous reset must not change outputs")
    dut.clk.value = 1
    await check_pins(0x0B, "reset clears only the upper bank; lower bank captures")
