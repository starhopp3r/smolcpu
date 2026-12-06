# smolcpu pin-level tests

The [testbench](tb.v) instantiates `tt_um_starhopp3r_smolcpu`. The [Makefile](Makefile) runs the same cocotb suite against the RTL or the powered gate-level netlist. Neither run needs a board. See the [workload measurements](../docs/program-verification.md) for what each program checks.

## Run the tests

With TapeLoop, run `tt_test` for RTL and `tt_gl_test` after a passing `tt_harden`. For a manual RTL run, start at the repository root with Icarus Verilog, Make and a Python 3.11 virtual environment (as in the [CI workflow](../.github/workflows/test.yaml)):

```sh
python -m pip install -r test/requirements.txt
cd test
make -B
python -m cocotb_tools.check_results results.xml
```

For a manual functional gate-level run, stay in `test/`. Set `PDK_ROOT` to the directory containing the `gf180mcuD` installation and use the **powered** netlist from the harden you want to test:

```sh
cp ../runs/wokwi/final/pnl/tt_um_starhopp3r_smolcpu.pnl.v gate_level_netlist.v
make -B GATES=yes
python -m cocotb_tools.check_results results.xml
```

Check `results.xml` after each run: a successful Make exit alone does not establish that all assertions passed. The default waveform is `tb.fst`; for VCD with TapeLoop, request `waves: "vcd"` when running the test.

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
