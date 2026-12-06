# smolcpu

[![GDS build status](https://github.com/starhopp3r/smolcpu/actions/workflows/gds.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/gds.yaml)
[![Documentation build status](https://github.com/starhopp3r/smolcpu/actions/workflows/docs.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/docs.yaml)
[![Test status](https://github.com/starhopp3r/smolcpu/actions/workflows/test.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/test.yaml)
[![FPGA build status](https://github.com/starhopp3r/smolcpu/actions/workflows/fpga.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/fpga.yaml)

smolcpu is an 8-bit processor written in Verilog for [Tiny Tapeout](https://tinytapeout.com/). It runs programs from SPI flash, reads the demo board’s switches, and writes an 8-bit output port. The processor fits in one GF180 tile and is designed for a 10 MHz board clock.

## A software-paced 8-bit counter

The [counter program](test/programs/counter.asm) uses `R0` for the displayed byte and two other registers to leave each value visible:

```asm
show:
    OUT R0
    LDI R2, 40
outer:
    LDI R1, 255
inner:
    ADDI R1, 0xFF
    JNZ inner
    ADDI R2, 0xFF
    JNZ outer
    ADDI R0, 1
    JMP show
```

Reset starts `R0` at zero. Adding `0xFF` to a byte subtracts one; `JNZ` jumps back if the result was not zero. The inner loop counts `R1` down from 255, and the outer loop repeats it 40 times. Only then does the program increment `R0` and jump back to `OUT`. The delay is software work: it does not slow the clock or stretch SPI pulses.

From the repository root, assemble the tested source with Python 3.9 or newer:

```sh
python3 tools/assemble.py test/programs/counter.asm -o counter.bin
```

This produces an 18-byte flash image; it does not program a board. Follow the [datasheet’s cold-start and bus handoff procedure](docs/info.md#how-to-test) before loading it at flash byte offset zero. With `IN6_HALT` and `IN7_DEBUG` low, expect the eight output bits to count in binary: `00`, `01`, `02`, …, `FF`, then `00` again (hex). At 10 MHz the **calculated** interval is 106.5772 ms per increment. Pin simulations checked one full 255-count inner loop in the original image and outputs `00`–`07` with shortened delays; neither a full steady increment interval nor the board display was measured.

## How the CPU works

- **Fetch:** The program counter selects one of 4,096 instruction words in external flash. The CPU reads two bytes per word over SPI, a serial connection that transfers one bit at a time. A first-word `MOV`, `LDI` or `OUT` can share its flash command and address with exactly one adjacent word, unless HALT is already synchronized high or the PC would wrap.
- **Execute:** Instructions can operate on registers, compare values, jump to another instruction, or read and write a byte in the 256-byte data address space in external RAM A. Programs that do not use `LD` or `ST` need only flash.
- **Observe:** `IN` reads the switch byte; `OUT` updates the displayed byte. Switch 6 requests a pause between instructions and resumes execution when released. Unlike that pause, `HLT` requires a reset to resume. Switch 7 selects the low byte of the program counter for debugging without changing the stored output.

## Verification and hardware

On `main` at `e343844`, the RTL and functional gate-level simulations each passed 41/41 tests. See the [workload measurements](docs/program-verification.md) and [nine-corner timing table](docs/out-pair-trial.md#one-trial-route). The one-tile harden reported 54.994% utilisation; worst routed setup and hold slack at the 100 ns target were +17.3582 ns and +0.3201 ns. CI passed for that revision: [RTL test](https://github.com/starhopp3r/smolcpu/actions/runs/47655081680), [docs](https://github.com/starhopp3r/smolcpu/actions/runs/47655081817), and [GDS, gate-level test, precheck and viewer](https://github.com/starhopp3r/smolcpu/actions/runs/47655081718). These checks do not qualify the fitted memories, startup or SPI timing on the workshop board; those checks remain open under [#16](https://github.com/starhopp3r/smolcpu/issues/16).

## Explore the project

| If you want to… | Start here |
|---|---|
| Read the processor design | [Verilog source](src/project.v) |
| Write a program | [Assembler guide](tools/README.md) and [instruction set](docs/spec.md#instruction-encoding) |
| Understand the pins, memory map, and reset | [Project specification](docs/spec.md) |
| See how programs are tested | [Pin-level program tests](test/test_programs.py) |
