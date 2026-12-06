# Program workloads and pin-level verification

Assemble from the repository root (example):

```sh
python3 tools/assemble.py test/programs/counter.asm -o counter.bin
```

## Measured workloads on `main` at `e343844`

The RTL and functional gate-level suites each passed 41/41. Both counted CPU clocks from the first flash select (not from reset) to the following pin events. Source: [final run IDs and log lines](out-pair-trial.md#workloads-and-tests).

| Program | Checked endpoint | Clocks, RTL and GL |
|---|---|---:|
| [Counter](../test/programs/counter.asm), original 40 × 255 | First full inner loop finished; next outer iteration at word PC `002`, OUT still `00` | 26,708 |
| Same program, only delay counts shortened to 2 × 3 | Eight outputs `00` through `07`, then checked successor PC `001` | 7,300 |
| [Fibonacci](../test/programs/fibonacci.asm) | Sequence `00 01 01 02 03 05 08 0D`; visible `0D` and checked successor PC `002` | 1,744 for each endpoint |
| [RAM round-trip](../test/programs/ram_round_trip.asm) | Store `96` at `E1`, read it back indirectly; visible `96`, then sustained HLT idle; all 256 final RAM bytes checked | 304 to OUT; 321 to idle |

**Calculated cadence, not an end-to-end test:** between steady increments the board image executes 20,524 instructions. One `OUT` and 40 inner-loop `LDI` instructions start pairs. Each saves 36 clocks compared with two ordinary fresh words: `20,524 × 52 − 41 × 36 = 1,065,772` clocks, or **106.5772 ms at 10 MHz**. Neither a full interval in that image nor output on a physical board was timed.

[`test_programs.py`](../test/test_programs.py) uses hand-derived expected fetch PCs, OUT values and RAM transactions, not an oracle decoded from the assembler output. The directed test checks all **27 bins** (each instruction/address mode, split into taken and fallthrough for JZ/JNZ/JC/JNC). It uses distinct successor PCs for both branch outcomes, shows all four registers, and checks flag preservation, including both LD/ST modes with C and Z set and cleared. Bins are counted after the successor and held OUT are checked; HLT instead requires a quiet bus and held PC.

## Instruction timing on `e343844`

With no user pause, a fresh unpaired ordinary word (including either branch outcome) took 52 CPU clocks to the next word start, LD/ST took 94, and HLT took 49 to the start of sustained bus idle. A pairing MOV, LDI or OUT took 48 clocks to the continuation start; the continuation took 20 if ordinary, 62 if LD/ST, or 17 to HLT idle. Startup took two rising edges after the last sampled reset. These are pin events, not internal HLT-state timestamps.

The boundary-halt sweep covered 188 request phases for a fresh store and 124 for a continued store. In both RTL and GL the worst request to recovered idle took **95.9 clocks**, within the **97-clock functional bound** (9.70 µs at 10 MHz). This is a digital drain bound, not a measured board handoff. [#16](https://github.com/starhopp3r/smolcpu/issues/16) tracks the fitted board.

## Historical single-word pin-trace clock counts

Both RTL and functional gate-level tests use a 100 ns CPU clock. For the #13 recovery change, RTL run `20261206T075607Z-test` and gate-level run `20261206T075854Z-gl-test` each passed 26/26, with harden `20261206T075640Z-harden`. Those baseline runs measured a one-clock startup; the unconditional reset-recovery trial (`112030Z-test`, `112253Z-gl-test`, 27/27 each) changes only the startup row below. Count from the falling edge of flash CS to the falling edge of the next flash CS in uninterrupted runs, except where noted:

| Class | CPU clocks |
|---|---:|
| Register, immediate, IN, OUT | 52 |
| JMP and each conditional taken or fallthrough | 52 |
| LD, ST (absolute and indirect) | 94 |
| HLT fetch start to bus idle (CS release, then no more traffic) | 49 |
| Startup: last sampled reset edge to first flash select | 2 |

`reset_has_unconditional_deselected_cycle` checks cold, idle, repeated, and one-edge resets during a flash fetch, LD and ST. From the last sampled low edge the first released edge is idle and the second selects flash at word zero. Interrupted stores have no rollback guarantee. See the [reset route and budgets](reset-trial.md).

The internal HLT state transition is not a pin event. The pin result checks the start of sustained bus idle and separately checks that debug shows the HLT's PC.

## Historical single-word boundary-halt sweep

The longest instruction with full deselected recovery is 94 clocks: 49 for fetch and CS tail, 2 for decode/execute, 41 for the RAM burst and CS tail, 2 for recovery. Add two synchronizer samples and one clock for asynchronous phase/boundary observation: **97 clocks (9.70 µs)** in the digital schedule. The extra cycle is entirely after RAM CS release; the 40-pulse active RAM frame remains 4.10 µs nominal.

The sweep applies halt at +10 and +90 ns in every CPU cycle of the store instruction (188 requests). It requires the correct next PC and idle bus by the deadline, verifies no extra frames while halt is held, then releases halt and checks resumption. In both updated RTL and functional gate-level simulations, 184 cases stopped after the store and four drained the following load as well. The worst observed request-to-recovered-idle time was **95.9 clocks (9.59 µs)**, including two recovery clocks after the final CS release. The gate-level sweep produced the same counts and worst observed latency.

Test-first evidence: `20261206T074531Z-test` failed `assembled_ram_round_trip`, `isa_reached_and_checked_bins` and `halt_request_phase_sweep` on the old RTL. The new recovery state made all 26 tests pass. The first two tests explicitly require two recovery clocks and retain the 40-pulse/41-cycle RAM-frame checks.

This is functional simulation evidence, not a physical board delay guarantee or a check of synchronizer metastability. Board bring-up and SPI electrical timing remain separate.
