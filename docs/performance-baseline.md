# ttgf26d performance work item: frozen baseline (2026-12-06)

Release reference: `aa4155ee279b575218d712563245dcea6cb9c592`. Historical review base: `4178203d1823306958c277f8ac18edd3df71c9b6`. Clean performance branch created from the former, which is also `main`/`origin/main` at review time. Do not change the submission reference on the strength of this report. [Spec and Hardware reviews](performance-review.md); [flash evidence](research/performance-flash.md).

Time box: checked Dec 6 11:00 UTC; **no experiments after Dec 7 16:00 UTC**. Shuttle deadline Dec 7 20:00 UTC (Dec 8 04:00 Singapore). Baseline local harden 07:56:40–07:57:59 UTC (~79 s), full CI GDS workflow 7m12s including queue/dependent jobs, not an SLA. Reserve four hours for full final checks, review, approval, a fresh CI run/retry and manual submission. If checks or approvals do not fit, keep the baseline.

## Fixed useful work, not simulator wall time

Use 100 ns CPU periods, `ena=1`, two-edge sampled reset, `ui=0` during the workloads. Start at the first **flash select for PC 0**, excluding reset/startup. Source and assembler fixed; use `test/test_programs.py:44–116,118–133,166–182` (top-level pins, independent expected PCs/frames, OUT including repeated values, complete final RAM). Finish definitions below are part of the benchmark. Do not silently change them. A different protocol with no successor-select event would need a common retirement/output observer on **both** revisions before measuring a speedup.

| Workload | Assembled bytes (hex) | Finish | RTL clocks | Functional GL clocks | At 10 MHz |
|---|---|---|---:|---:|---:|
| Fibonacci | `1101630005200021050105128001` | Start of the successor fetch at PC 2 after exactly `00 01 01 02 03 05 08 0D`; RAM unchanged | 2288 | 2288 | 228.8 µs |
| RAM round-trip | `119612e151e1603263306400` | Flash CS release at HLT PC 5 with no next select, retained OUT `96`; E0:E2 initially `5A 0F A5`, finally `5A 96 A5`; all other bytes zero | 393 | 393 | 39.3 µs |

These are sums of **measured contiguous pin intervals**, not guessed instruction costs. The Fibonacci trace retires 44 instructions; 44×52=2288. RAM: 3×52 + 2×94 + 49 = 393, with write `02 00 00 E1 96`, read `03 00 00 E1` returning `96`. Checking the tail, HLT debug view and idle window is mandatory but not timed. The startup check is separately one cycle. No counter delay shortened for either measurement.

Reproduce: `python3 -m unittest discover -s tools -p 'test_*.py' -v` (6 assembler and 4 timing-tool tests); run full `tt_test` and, after the approved harden, full `tt_gl_test`. Use only passing runs. With paths to their make logs, extract the two measurements:

```sh
python3 - .tapeloop/runs/20261206T075607Z-test/01-make.log .tapeloop/runs/20261206T075854Z-gl-test/03-make-gl.log <<'PY'
import ast, pathlib, re, sys
for path in sys.argv[1:]:
    log = pathlib.Path(path).read_text()
    for case in ('assembled_fibonacci', 'assembled_ram_round_trip'):
        run = log.split(f'running test_programs.{case} (', 1)[1]
        assert f'test_programs.{case} passed' in run.split('running test_', 1)[0]
        counts, durations = map(ast.literal_eval, re.search(
            r'checked bins: (.*?); clocks per bin: (.*)', run).groups())
        assert counts.keys() == durations.keys() and all(len(v) == 1 for v in durations.values())
        print(path, case, sum(n * durations[op][0] for op, n in counts.items()))
PY
```

## Secondary axes (not interchangeable with speed)

- `075640Z-harden`: 1×1 GF180, 53.599% placement utilisation, 1206 cells; synthesized logic 23534.7392 µm², 150 mapped flops. At 100 ns, worst setup +21.9518 ns (`max_ss_125C_3v00`), hold +0.3299 ns (`min_ff_n40C_3v60`). [All nine named views, budget values, denominators, warnings and skipped checks](spi-timing/results.md#final-generic-and-spi-comparison). No Fmax inferred.
- Normal flash→RAM / RAM→flash conditional minimum gaps 198.13909 / 198.24313 ns; gate-enable setup/hold +41.17494 / +51.55837 ns; MOSI skew −49.12433…+31.80664 ns; successive-bit MISO min/max allowances flash −50.78645…+41.76876 ns, RAM −50.58421…+42.20724 ns. These are macro budgets, not measurements at the devices. Keep first/last-bit and external terms unresolved. Do not reuse this layout for a replacement. Re-run `tools/spi_timing.py --final <candidate-final> --lib-dir <pinned-lib-dir> --output <new-directory> --ram-recovery-cycles 2`; compare the input hashes and all nine reports, not only green stage labels.
- `075607Z-test`, `075854Z-gl-test`: 26/26 each, 27 checked ISA/outcome bins, 188 request phases, worst observed 95.9 clocks (97 limit). `075634Z-lint`: 0 warnings/errors. Local router/Magic DRC, LVS, antenna: zero; local KLayout off. CI [RTL](https://github.com/starhopp3r/smolcpu/actions/runs/47638698428), [docs](https://github.com/starhopp3r/smolcpu/actions/runs/47638698260), [GDS, GL, precheck, viewer](https://github.com/starhopp3r/smolcpu/actions/runs/47638698318) passed on the exact release SHA. CI's `ttgf26c` workflow label is not the target shuttle choice. Board identity, host handoff, pad skew, memory first-valid/last-hold, actual loads remain [#16](https://github.com/starhopp3r/smolcpu/issues/16).

## Candidate ranking and decision gates

1. **Program throughput:** 48 of every ordinary 52 clocks clock a fresh word. Same 44 retired Fibonacci instructions with the agreed per-class schedule have the same elapsed clocks. Sequential reads could remove 32 header clocks on each eligible continuation: of these 44 words, 8 need a fresh header (entry and 7 taken JMPs), 36 are adjacent continuations → **1152 header clocks** theoretically avoidable before control overhead. Not a measured speedup. Changes CS/frame contract, requires explicit approval, new streaming observer, restart/abort/wrap tests, nine-view audit. ALU area/slack alone cannot produce this benefit.
2. **Reset qualification:** a one-edge RAM abort is an uncovered schedule. See Hardware review. The normal 198.24 ns macro bound does not apply; one cycle gives only 98.24 ns conditional lower bound. Extending the abort-only gap would not speed programs or prove board timing. It changes the exceptional restart schedule; resolve explicitly before changing RTL. The same check is worth doing for a one-edge flash abort, not just RAM. Cold host first-write wait is a separate datasheet/documentation issue.
3. **In-contract area experiment:** share receive storage for the 8 RAM data bits with the instruction low byte *only after the address/header*, keeping decoded operation, destination and write data valid. At most eight storage bits removed before mux/repair cost; unknown net area, hold, slew and MISO budgets until routed. Medium risk; screen synthesis, reject timing/coverage regressions. No faster instruction is predicted. A smaller tile is not available.
4. **Coverage only:** independent high-PC walks could distinguish transposed upper address bits. No demonstrated CPU defect or program throughput gain. Do not substitute coverage for a throughput result.
