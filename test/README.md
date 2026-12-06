# Sample testbench for a Tiny Tapeout project

This is a sample testbench for a Tiny Tapeout project. It uses [cocotb](https://docs.cocotb.org/en/stable/) to drive the DUT and check the outputs.
See below to get started or for more information, check the [website](https://tinytapeout.com/hdl/testing/).

## Setting up

1. Edit [Makefile](Makefile) and modify `PROJECT_SOURCES` to point to your Verilog files.
2. Edit [tb.v](tb.v) and replace `tt_um_example` with your module name.

## How to run

To run the RTL simulation:

```sh
make -B
```

To run gatelevel simulation, first harden your project and copy `../runs/wokwi/results/final/verilog/gl/{your_module_name}.v` to `gate_level_netlist.v`.

Then run:

```sh
make -B GATES=yes
```

If you wish to save the waveform in VCD format instead of FST format, edit tb.v to use `$dumpfile("tb.vcd");` and then run:

```sh
make -B FST=
```

This will generate `tb.vcd` instead of `tb.fst`.

## Shared SPI bench (#6)

- [`spi_bus.py`](spi_bus.py): `Flash(image)` and `RamA(initial)` decode the select, SCK and MOSI pins; neither knows the expected word PC or uses the monitor's decoded frames. `SpiMonitor.frames` records the observed MOSI/MISO bits, edge times, CS timing and reset-abort status. Compare these with the expected instruction or RAM access in the CPU test.
- [`spi_pins.py`](spi_pins.py): initialize `uio_in` to zero, hold the CPU in reset until its idle outputs settle, then start `SpiPins(dut, flash, ram, monitor).run(stop)` as a cocotb task with a `cocotb.triggers.Event`. Set `stop` and await the task after the final idle check. Use the same wrapper handles for RTL and functional gate level. During the run, only the service drives `uio_in`.
- [`test_spi_bus.py`](test_spi_bus.py): self-tests use scripted frames and a separate simulated pin fixture, so passing does **not** verify the CPU. The responder defaults to late MISO data (flash 6 ns, RAM 5.5 ns); tests also use an early 1.5 ns transition. The split TT input path reads zero when neither memory drives. The model releases MISO at deselect and discards aborted stores deterministically; it does not predict physical output disable timing or interrupted-store behavior. The 8 µs watchdog applies only to standard-grade RAM A, and the model starts with the memories already initialized.

## How to view the waveform file

Using GTKWave

```sh
gtkwave tb.fst tb.gtkw
```

Using Surfer

```sh
surfer tb.fst
```
