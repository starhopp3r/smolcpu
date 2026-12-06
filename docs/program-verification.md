# Teaching programs and pin-level verification (#12)

Assemble from the repository root (example):

```sh
python3 tools/assemble.py test/programs/counter.asm -o counter.bin
```

- [Counter](../test/programs/counter.asm): checks `00 01 02 03 04 05 06 07`. The board image delays by about 106 ms per value at 10 MHz (40 × 255 loop iterations). One pin test runs the unmodified board image through all 255 counts of the first inner delay loop and into the second outer iteration. The eight-output test shortens just the two loop counts to 2 × 3, so it still checks both branch outcomes. The full 106 ms between OUT changes has not been run on the pins.
- [Fibonacci](../test/programs/fibonacci.asm): checks `00 01 01 02 03 05 08 0D`, including both consecutive outputs of `01`.
- [RAM round-trip](../test/programs/ram_round_trip.asm): writes `96` to `E1`, reads it back in indirect mode, shows `96` and halts. Checks the exact SPI bytes and the complete final RAM image, including unchanged neighbors.

[`test_programs.py`](../test/test_programs.py) uses hand-derived expected fetch PCs, OUT values and RAM transactions, not an oracle decoded from the assembler output. The directed test checks all **27 bins** (each instruction/address mode, split into taken and fallthrough for JZ/JNZ/JC/JNC). It uses distinct successor PCs for both branch outcomes, shows all four registers, and checks flag preservation, including both LD/ST modes with C and Z set and cleared. Bins are counted after the successor and held OUT are checked; HLT instead requires a quiet bus and held PC.

## Paired-fetch candidate

The current trial's full-suite evidence, fixed-work clocks, and distinction between fresh, pairing and continued instructions are in [paired fetch](paired-fetch.md). The following table describes the **pre-pair** schedules; the 94-clock worst case and 97-clock functional halt bound still apply.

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

## Boundary halt

The longest instruction with full deselected recovery is 94 clocks: 49 for fetch and CS tail, 2 for decode/execute, 41 for the RAM burst and CS tail, 2 for recovery. Add two synchronizer samples and one clock for asynchronous phase/boundary observation: **97 clocks (9.70 µs)** in the digital schedule. The extra cycle is entirely after RAM CS release; the 40-pulse active RAM frame remains 4.10 µs nominal.

The sweep applies halt at +10 and +90 ns in every CPU cycle of the store instruction (188 requests). It requires the correct next PC and idle bus by the deadline, verifies no extra frames while halt is held, then releases halt and checks resumption. In both updated RTL and functional gate-level simulations, 184 cases stopped after the store and four drained the following load as well. The worst observed request-to-recovered-idle time was **95.9 clocks (9.59 µs)**, including two recovery clocks after the final CS release. The gate-level sweep produced the same counts and worst observed latency.

Test-first evidence: `20261206T074531Z-test` failed `assembled_ram_round_trip`, `isa_reached_and_checked_bins` and `halt_request_phase_sweep` on the old RTL. The new recovery state made all 26 tests pass. The first two tests explicitly require two recovery clocks and retain the 40-pulse/41-cycle RAM-frame checks.

This is functional simulation evidence, not a physical board delay guarantee or a check of synchronizer metastability. Board bring-up and SPI electrical timing remain separate.
