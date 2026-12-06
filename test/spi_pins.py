# SPDX-License-Identifier: Apache-2.0
"""Cocotb bridge for either the RTL or the functional gate-level wrapper."""

from cocotb.triggers import First, ReadWrite, Timer, ValueChange
from cocotb.utils import get_sim_time

from spi_bus import MISO, SpiViolation


class SpiPins:
    def __init__(self, dut, flash, ram, monitor):
        self.dut = dut
        self.memories = (flash, ram)
        self.monitor = monitor

    async def run(self, stop):
        """Start after reset has settled, with idle SPI pins and uio_in=0.

        The service owns uio_in (unused paths low) until the stop event is set.
        Observe settled pin values each changed time slot, not just CPU edges.
        """
        dut = self.dut
        clk = int(dut.clk.value)
        reset = not int(dut.rst_n.value)
        reset_check_ps = None
        driven = 0
        while not stop.is_set():
            await ReadWrite()
            now = round(get_sim_time(unit='ps'))
            try:
                new_clk = int(dut.clk.value)
                if new_clk and not clk:
                    reset = not int(dut.rst_n.value)
                    if reset:
                        # Allow functional-netlist settling, but require idle by
                        # the earliest next half-cycle. This is not an STA limit.
                        reset_check_ps = now + 45_000
                out, oe = int(dut.uio_out.value), int(dut.uio_oe.value)
                miso = int(bool(int(dut.uio_in.value) & MISO))
            except ValueError as exc:
                raise SpiViolation(f'unknown SPI/clock/reset pin at {now} ps') from exc
            clk = new_clk
            if reset_check_ps is not None and now >= reset_check_ps:
                if out != 0xF1:
                    raise SpiViolation('SPI bus not idle after sampled reset')
                reset_check_ps = None
            self.monitor.observe(now, out, oe, reset_sampled=reset, miso=miso)
            for device in self.memories:
                device.observe(now, out, reset_sampled=reset)
            bits = [bit for device in self.memories if (bit := device.miso(now)) is not None]
            if len(bits) > 1:
                raise SpiViolation('both memories drive MISO')
            value = MISO if bits and bits[0] else 0  # split TT input path has no pad resolver
            if value != driven:
                driven = value
                dut.uio_in.value = driven

            events = [stop.wait(), *(ValueChange(p) for p in (dut.uio_out, dut.uio_oe, dut.clk))]
            deadlines = [reset_check_ps, self.monitor.watchdog_due_ps,
                         *(d.launch_due_ps for d in self.memories)]
            deadlines = [t for t in deadlines if t is not None]
            if deadlines:
                events.append(Timer(min(deadlines) - now, unit='ps'))
            await First(*events)
