# Local `ttgf26d` trial: LDI starts a bounded pair

Base: `d45704f77a1dec6391de9a89e7cb6d46e3417f43` ([MOV-only measurements](paired-fetch.md)). Trial only, not approval to promote. No experiment after Dec 7 16:00 UTC. Same 1×1 GF180 tile, 10 MHz run clock, 100 ns hardening target, repair configuration, pins and ISA. Fall 48 can retire a fresh `LDI` (immediate low byte, destination from high-byte bits 1:0, Z/C unchanged) under the same synchronized HALT and no-wrap guards as `MOV`. It keeps CS low for precisely 16 additional pulses; the second word cannot extend the frame. RAM, reset recovery and the ordinary retire path are unchanged.

## Workloads and tests

Before RTL changes, the baseline RTL/GL logs `115203Z-test` and `115237Z-gl-test` reproduced the [frozen workloads](performance-baseline.md) as reported in `paired-fetch.md`. The first Fibonacci LDI can pair with OUT without displacing any MOV pair. The first RAM-round-trip LDI can pair with the second LDI; ST and LD remain fresh. Each new pair replaces 52 + 52 clocks with 48 + 20, predicting −36 clocks in each workload. The images, input values, reset/measurement pin events and finish predicates are unchanged.

| Metric | MOV-only | LDI trial (both RTL and GL) |
|---|---:|---:|
| First flash select → stable Fibonacci `OUT=0D` | 1,783 | 1,747 clocks |
| Same → checked successor fetch | 1,784 | 1,748 clocks |
| First flash select → sustained RAM `HLT` idle | 393 | 357 clocks |
| Full board counter image, first complete inner loop → checked PC 002, timed from first select | 26,780 | 26,744 clocks |
| Existing shortened counter fixture → checked successor PC 001, timed from first select | 8,060 | 7,556 clocks |
| Startup after last sampled reset | 2 | 2 clocks |

The counter source and delay operands (40 × 255) did not change. **Derived**, not timed end-to-end: steady count-to-count period is 1,067,248 → 1,065,808 clocks at 10 MHz (106.7248 → 106.5808 ms). Of the 20,524 instructions per increment, 40 become pair starters: PC 1 on entry, then PC 2 on the remaining 39 outer iterations.

`120353Z-test` failed on the missing continuation on baseline RTL; `120446Z-test` passed after the RTL and wire monitor updates. `ldi_continues_once_and_preserves_flags` checks four fresh destinations, asymmetric wire bytes and OUT values, Z/C, and fresh headers after continued LDIs. `paired_fetch_halt_resume_and_reset` checks MOV and LDI on both sides of the two-flop HALT decision (including requests just after rises 46 and 47), samples debug PC across fall 48, verifies suppressed/drained stores, and checks exact edge-two flash restart after aborting a continuation. The parameterized upper-address walk tests both MOV and LDI at `FFF`, including writeback and a new header at `000`. The fresh/continued halt sweeps check exact 94/62-clock stores with a following 94-clock fresh load on a missed boundary, across 188/124 phases. Both measured 95.9 clocks worst to recovered idle; the limit is still 97. Pin tests include unconditional reset recovery and the 27 ISA/outcome bins.

Six assembler and four SPI parser tests passed (`python3 -m unittest discover -s tools -p 'test_*.py' -v`). Full `121848Z-test` and `121934Z-gl-test`: 35/35 each after strengthening the pin assertions; the prior full runs were `120552Z-test` and `121244Z-gl-test`. `120635Z-lint`: zero Verilator warnings/errors. Run IDs here are under `.tapeloop/runs/20261206T…`.

## Trial route

`121112Z-harden`: 55.433% placement utilisation, 1,271 cells (including 78 endcaps), 2,876 total instances; +24.553 ns worst setup, +0.327 ns worst hold as summarized. Baseline: 55.083%, 1,279 cells, +18.741/+0.344 ns. Placement numerator rises from 27,783.289 to 27,959.733 µm² at the same 51,966.970 − 1,527.859 µm² denominator (global placement log lines 31–36). Yosys mapped area falls from 24,377.6960 to 24,338.1824 µm²; 150 flops on both (`06-yosys-synthesis/yosys-synthesis.log:2941–2967`). These are different area measures. Worst setup gains 5.8127 ns; worst hold loses 0.0176 ns. No Fmax inferred.

| Final view | Setup ns | Hold ns | Reset flash→flash ns | Reset RAM→flash ns |
|---|---:|---:|---:|---:|
| nom_tt_025C_3v30 | 27.5093 | 0.7813 | 199.26114 | 199.33163 |
| nom_ss_125C_3v00 | 24.8805 | 1.8550 | 198.48820 | 198.59534 |
| nom_ff_n40C_3v60 | 28.4159 | 0.3278 | 199.58526 | 199.63462 |
| min_tt_025C_3v30 | 27.5240 | 0.7795 | 199.26897 | 199.33875 |
| min_ss_125C_3v00 | 25.1472 | 1.8518 | 198.50418 | 198.60975 |
| min_ff_n40C_3v60 | 28.4249 | 0.3268 | 199.58975 | 199.63875 |
| max_tt_025C_3v30 | 27.4899 | 0.7837 | 199.25166 | 199.32296 |
| max_ss_125C_3v00 | 24.5535 | 1.8593 | 198.47073 | 198.57778 |
| max_ff_n40C_3v60 | 28.4040 | 0.3291 | 199.57984 | 199.62960 |

All nine views: zero setup/hold TNS and violations, zero cap/slew violations (`57-openroad-stapostpnr/summary.rpt:6–15`). Zero router/Magic DRC, LVS and antenna violations. KLayout DRC/XOR disabled locally, not a pass. Reset gaps use `200 + d(flash,min_fall) − d(old select,max_rise)` and exclude board delays. Tightest is 198.47073 ns vs 198.12323 ns on the baseline, before external skew and additional uncertainty.

## Isolated SPI analysis (worst across all nine views, ns)

| Metric | MOV-only | LDI trial |
|---|---:|---:|
| Gate enable setup / hold | 41.15354 / 51.57397 | 41.21386 / 51.55132 |
| SCK high | 49.24520–50.06173 | 49.24472–50.05346 |
| SCK low | 49.93827–50.75480 | 49.94654–50.75528 |
| Allowed MOSI external skew | −49.18150…31.89276 | −49.12347…30.21430 |
| Allowed flash MISO round trip | −50.87410…41.57206 | −50.61523…41.91802 |
| Allowed RAM MISO round trip | −50.54562…42.21822 | −50.44111…42.28928 |
| Select → first rise, flash / RAM min | 44.95941 / 44.55176 | 44.69648 / 44.67803 |
| RAM last rise / fall → release min | 151.34753 / 101.43159 | 151.28694 / 101.37365 |
| Flash last fall → release min | 101.34431 | 101.41799 |
| RAM CS-low max | 4101.50795 | 4101.40553 |
| Normal flash→RAM / RAM→flash minima | 198.84313 / 198.12323 | 198.48742 / 198.57778 |
| Normal flash→flash min | 298.47431 | 298.47073 |
| Flash CS-low max, single / pair | 4901.52569 / 6501.52569 | 4901.52927 / 6501.52927 |

Separate OpenSTA run using `tools/spi_timing.py --final <trial-final> --lib-dir <pinned-lib-dir> --ram-recovery-cycles 2 --output <new-directory>`. Same LibreLane 3.0.14 image and GF180 Liberty files from the `open_pdks` build at revision `54435919abffb937387ec956209f9cf5fd2dfbee`; the installed node metadata lists the `gf180mcu_fd_sc_mcu7t5v0` source revision as `5641d172662a7d9086e5b99c5d54506c05e65cee`. Trial netlist SHA256 `1d241cd18e8bcda14ec45e305e813283bde4b7d1c0935224307ac286dc1e4e6a`; min/nom/max SPEF prefixes `bf3d2cfd0bd4`, `4eafae3d00ca`, `7858d976e2ce`. The audit used the trial's final netlist/SDC/SPEFs, not the baseline's. Manifest, raw nine-view budgets/reports and final route archived in `~/smolcpu-ldi-trial.P8fi8nLW/trial-{final,spi}`. SCK is propagated; the probe removes its 20 ns algebraic offset. Positive skew/round-trip budgets are **not** board sign-off. In particular the tighter MOSI window loses 1.67846 ns at its max end, and first-valid, last-bit hold, tri-state overlap, physical part identity/loading and the actual pad/board paths remain unqualified. Keep #16 open.

## Warning audit and scope

- `120635Z-lint/02-lint.log:4–27`: LibreLane reports legacy template keys for PDN multilayer/pitch and IO pin lengths; the PDK contributes obsolete Liberty selector keys and a removed voltage key (voltage now comes from Liberty). These are configuration notices, separate from the zero RTL lint warnings. The configuration was not altered for the trial.
- `121112Z-harden/run.json`: Yosys maps the GPR array to registers; generic PNR/signoff SDC remains (not external SPI sign-off); repeated Liberty names come from loading the same PVT libraries across RC views; DEF template skips supply bterms and the two floating resizer nets are VGND and VPWR. CTS skips `sck_n` and `net105` (one sink) and forwarded `uio_out[3]` (no internal sinks).
- New `[EST-0026]` was reported by global-route estimation during `RepairDesignPostGRT` and `ResizerTimingPostGRT` (`reports/flow.log:123–2152`, `reports/warning.log`). The 2,002 lines include two message-limit notices, not 2,002 unique unrouted connections. Cross-checked all 112 **printed** pin/net pairs on 52 nets against the final DEF: all same endpoints, all 52 have `+ ROUTED`, all 52 have `*D_NET` parasitics in each of min/nom/max SPEF. The limit hides unprinted estimator messages, so this endpoint check is for printed pairs only. Final detailed-route, extracted STA, LVS and functional GL independently ran after the estimate; no unresolved missing route was observed in their final results.
- Router skipped LEF58 enclosure rules lacking CUTCLASS on Via1–4; local KLayout DRC/XOR did not run. No threshold to check long wires; no voltage-source file for full-chip IR analysis. Eight input pins lack antenna gate data, matching `ena` and the seven unused `uio_in` bits. The Icarus FST warning at `test/tb.v:11` is a dump naming/order artifact from two `$dumpvars` calls; the tests used pin observers, not the dump, for their assertions.
- Baseline working outputs and state were copied to the trial archive before running tools; prior timestamped evidence, `main`, the baseline branch and stash were not changed. CI precheck/viewer remain stale and board qualification is open. Nothing pushed, merged, submitted or changed in the tracker.
