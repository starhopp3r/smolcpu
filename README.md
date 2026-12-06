# smolcpu

[![GDS build status](https://github.com/starhopp3r/smolcpu/actions/workflows/gds.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/gds.yaml)
[![Documentation build status](https://github.com/starhopp3r/smolcpu/actions/workflows/docs.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/docs.yaml)
[![Test status](https://github.com/starhopp3r/smolcpu/actions/workflows/test.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/test.yaml)
[![FPGA build status](https://github.com/starhopp3r/smolcpu/actions/workflows/fpga.yaml/badge.svg?branch=main)](https://github.com/starhopp3r/smolcpu/actions/workflows/fpga.yaml)

smolcpu is an 8-bit teaching processor written in Verilog for [Tiny Tapeout](https://tinytapeout.com/). A program can read the demo board’s switches, do arithmetic, and put a byte on the output pins. The processor fits in one GF180 tile and is designed for a 10 MHz board clock.

## A three-instruction program

```asm
LDI R1, 0x2A   ; Put 42 into register R1
OUT R1         ; Copy R1 to the eight output pins
HLT            ; Stop fetching instructions until reset
```

A register is a small storage location inside the CPU. This program uses one of the four byte registers, `R0`–`R3`. With the debug switch off, the output stays at `0x2A` (42 in decimal) after the CPU halts. With debug on, the pins show `0x02` instead: the word address of `HLT`.

**Try the assembler without a board.** Save the example as `example.asm`. From the repository root, run this with Python 3.9 or newer; no extra packages are required:

```sh
python3 tools/assemble.py example.asm -o example.bin
```

The six bytes in `example.bin` are `11 2A 63 10 64 00`. The assembler creates a flash image; it does not run the program or write it to a chip. For longer examples, see the [counter](test/programs/counter.asm), [Fibonacci sequence](test/programs/fibonacci.asm), and [RAM round-trip](test/programs/ram_round_trip.asm).

## How the CPU works

- **Fetch:** The program counter selects one of 4,096 instruction words in external flash. The CPU reads two bytes over SPI, a serial connection that transfers one bit at a time.
- **Execute:** Instructions can operate on registers, compare values, jump to another instruction, or read and write a byte in the 256-byte data address space in external RAM A. Programs that do not use `LD` or `ST` need only flash.
- **Observe:** `IN` reads the switch byte; `OUT` updates the displayed byte. Switch 6 requests a pause between instructions and resumes execution when released. Unlike that pause, `HLT` requires a reset to resume. Switch 7 selects the low byte of the program counter for debugging without changing the stored output.

## Verification and hardware

Release baseline `aa4155e` passed 26 RTL and gate-level tests; see its [program verification](docs/program-verification.md) and [routed timing](docs/spi-timing/results.md). The [unconditional reset-recovery trial](docs/reset-trial.md) has separate 27-test evidence. The [bounded MOV-pair candidate](docs/paired-fetch.md) saves one SPI header on eligible register moves; its own program measurements and nine-view route are separate from both earlier routes. Those checks are not measurements on the workshop board: fitted memory parts, power-up behavior, and external SPI timing still need [physical qualification (#16)](https://github.com/starhopp3r/smolcpu/issues/16). Before connecting or driving hardware, read the [datasheet and board procedure](docs/info.md).

## Explore the project

| If you want to… | Start here |
|---|---|
| Read the processor design | [Verilog source](src/project.v) |
| Write a program | [Assembler guide](tools/README.md) and [instruction set](docs/spec.md#instruction-encoding) |
| Understand the pins, memory map, and reset | [Project specification](docs/spec.md) |
| See how programs are tested | [Pin-level program tests](test/test_programs.py) |
