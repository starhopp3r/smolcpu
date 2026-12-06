# Local `ttgf26d` trial: fresh OUT starts a bounded pair

Base `a8226257e67b8200d984e8ba88910074dc380292` ([LDI trial](ldi-pair-trial.md)). Only a fresh OUT joins MOV/LDI. On flash fall 48, with synchronized HALT low and PC not `FFF`, copy the old selected GPR to OUT, preserve Z/C and the GPRs, advance PC, and continue for 16 more pulses. Continued or suppressed OUT follows ordinary retirement. No RX sharing, ADDI pairing, decode refactor, or constraint change. The 1×1 tile, 10 MHz / 100 ns, ISA, pins, RAM timing and unconditional reset recovery are unchanged. This experiment stops before Dec 7 16:00 UTC and does not authorize promotion.

## Workloads and tests

Measured in CPU clocks from first flash select, using the unchanged frozen images, input values and finish events. RTL and functional GL matched:

| Endpoint | LDI base | OUT trial RTL | OUT trial GL |
|---|---:|---:|---:|
| RAM round-trip visible `96` | 307 (derived) | 304 | 304 |
| RAM round-trip sustained HLT idle | 357 | 321 | 321 |
| Fibonacci visible `0D` | 1747 | 1744 | 1744 |
| Fibonacci checked successor PC `002` | 1748 | 1744 | 1744 |
| Full board counter first inner loop, checked PC `002` | 26744 | 26708 | 26708 |
| Short counter fixture, checked PC `001` | 7556 | 7300 | 7300 |

RAM still checks the same store and load MOSI/MISO and compares all 256 final RAM bytes. Fibonacci checks the full `00 01 01 02 03 05 08 0D` sequence and measures visible `0D` separately from the protocol-checked successor. HLT time is measured at the final CS release, validated by a quiet window and debug PC. The board counter retains the 40×255 delay operands. **Derived, not timed end to end:** 20,524 instructions at 52 clocks less 41 pairs saving 36 clocks each = 1,065,772 clocks per steady increment (106.5772 ms at 10 MHz), 36 clocks fewer than the LDI base.

- `124321Z-test`: both new OUT/PC edge tests failed at fall 48 on the LDI base. `124350Z-test`: both passed with the minimal RTL and monitor changes. The final tests also reveal the value written during debug before the continuation can retire, exercise all four source registers with distinct data, check flag branches, and prove a continued OUT cannot extend the 64-pulse frame. The wrap test checks a fresh header at `000`; halt cases on both sides of the two-flop decision check ordinary retirement, suppression/resume versus store drain, and restart after a continuation abort. An additional reset-at-fall-48 test checks that reset wins and restart occurs on edge two. The existing MOV and four-destination LDI checks and all 27 ISA/outcome bins remain.
- The independent review prompted two test-only changes: observe suppressed and continued OUT through the decode edge, and retain the explicit MOV→HLT case as well as the frozen RAM OUT→HLT case. Full `125852Z-test` and `125927Z-gl-test`: 41/41 each on the same single route. Endpoint logs: `01-make.log` and `03-make-gl.log`, lines 83–112. The same 188/124 request phases for 94/62-clock stores still check a fresh 94-clock following load and both stop PCs; worst to recovered idle in both suites was 95.9 clocks, under the unchanged 97-clock bound.
- Six assembler and four SPI parser tests passed (`python3 -m unittest discover -s tools -p 'test_*.py' -v`). `124745Z-lint`: zero RTL warnings/errors. Run IDs throughout are relative to `.tapeloop/runs/20261206T…`.

## One trial route

`124849Z-harden`: 54.994% utilisation (55.433% base), 1,249 cells (1,271 base), 2,974 total instances (2,876 base); tool summary +17.358 ns worst setup and +0.32 ns worst hold. Placement numerator 27,738.571 vs 27,959.733 µm²; same free area 51,966.970 − 1,527.859 µm² (`28-openroad-globalplacement/openroad-globalplacement.log:31–36`). Yosys mapped area 24,344.7680 vs 24,338.1824 µm²; 150 flops in both (`06-yosys-synthesis/yosys-synthesis.log:2978–3007`). These are different area measures. Worst setup/hold decreased by 7.1953/0.0067 ns in the unrounded routed reports; no Fmax inferred.

| View | Setup ns | Hold ns | Reset flash→flash ns | Reset RAM→flash ns |
|---|---:|---:|---:|---:|
| nom_tt_025C_3v30 | 27.5065 | 0.7784 | 199.19708 | 199.09003 |
| nom_ss_125C_3v00 | 17.8989 | 1.8575 | 198.35588 | 198.14651 |
| nom_ff_n40C_3v60 | 28.4149 | 0.3224 | 199.54744 | 199.48596 |
| min_tt_025C_3v30 | 27.5206 | 0.7744 | 199.20572 | 199.10821 |
| min_ss_125C_3v00 | 18.3467 | 1.8514 | 198.37348 | 198.18210 |
| min_ff_n40C_3v60 | 28.4236 | 0.3201 | 199.55240 | 199.49678 |
| max_tt_025C_3v30 | 27.4895 | 0.7815 | 199.18636 | 199.06903 |
| max_ss_125C_3v00 | 17.3582 | 1.8634 | 198.33399 | 198.10523 |
| max_ff_n40C_3v60 | 28.4045 | 0.3241 | 199.54130 | 199.47349 |

All nine views: zero setup/hold TNS and violations, zero slew/cap violations (`57-openroad-stapostpnr/summary.rpt:6–15`). Router and Magic DRC, LVS, and antenna counts zero. Local KLayout DRC/XOR disabled, not a pass. The modeled reset CS gap is `200 + d(flash,min_fall) − d(old select,max_rise)`; the worst goes from 198.47073 to 198.10523 ns, excluding the board.

## Isolated SPI budgets

Worst bounds across all nine views (ns). Ranges are the intersection of the allowed skew/round-trip windows, or the outer envelope for SCK phase widths.

| Metric | LDI base | OUT trial |
|---|---:|---:|
| Gate enable setup / hold | 41.21386 / 51.55132 | 40.85725 / 51.65215 |
| SCK high | 49.24472–50.05346 | 49.25524–50.06583 |
| SCK low | 49.94654–50.75528 | 49.93417–50.74476 |
| Allowed MOSI external skew | −49.12347…30.21430 | −49.18793…32.42021 |
| Allowed flash MISO round trip | −50.61523…41.91802 | −50.78567…41.75164 |
| Allowed RAM MISO round trip | −50.44111…42.28928 | −50.53722…42.23136 |
| Select → first rise, flash / RAM min | 44.69648 / 44.67803 | 44.65592 / 44.41915 |
| RAM last rise / fall → release min | 151.28694 / 101.37365 | 151.43545 / 101.51827 |
| Flash last fall → release min | 101.41799 | 101.46795 |
| RAM CS-low max | 4101.40553 | 4101.68054 |
| Normal flash→RAM / RAM→flash minima | 198.48742 / 198.57778 | 198.54822 / 198.10523 |
| Normal flash→flash min | 298.47073 | 298.33399 |
| Flash CS-low max, single / pair | 4901.52927 / 6501.52927 | 4901.66601 / 6501.66601 |

Upper MOSI allowance improves by **2.20591 ns**, above the `30.21430 ns` floor. Upper flash and RAM MISO allowances decrease by 0.16638 and 0.05792 ns. SPI analysis used the static, read-only `tools/spi_timing.py` run with `--ram-recovery-cycles 2`, the trial's own final netlist/SDC/SPEFs, LibreLane 3.0.14, and Liberty files from the `open_pdks` build `54435919abffb937387ec956209f9cf5fd2dfbee` (SCL source `5641d172662a7d9086e5b99c5d54506c05e65cee` per installed node metadata). No existing manifest changed. Isolated netlist SHA256 `da3a115adbecabdb2c649c997461fbb0f3fa11e811ac4bb3104bc7eca4eb5897`; min/nom/max SPEF prefixes `918bff1a1200`, `c0ddacc9a16d`, `f0deb25636d9`. Functional GL used the powered netlist, SHA256 `540bcc74f37df77f8f69e0f16994a7fffd0148dde4d27fda13855f2da8cd2eb7` (matched the archived route). Layouts, per-view reports, and the trial analysis manifest are in `~/smolcpu-out-trial.c0iopMJx/trial-{final,spi}`. These are conditional core budgets, not fitted-device/pad/board timing qualification. Part identity, loading, bus turnaround and first/last-bit timing remain open under #16.

## Warning audit and repository boundary

- `124745Z-lint/02-lint.log:4–27`: LibreLane deprecations for template PDN multilayer/pitch and pin-length keys; obsolete Liberty selector keys and voltage key from the PDK (voltage now comes from Liberty). These are configuration notices, not RTL warnings; no settings changed.
- `124849Z-harden/run.json` and its cited logs: Yosys replaces the GPR array with registers. The implementation uses the generic PNR/sign-off SDC; the isolated analysis is separate. Repeated library names are the same PVT Liberty files loaded across RC views. DEF template skips the supply bterms; the resizer's two floating nets are VGND and VPWR. CTS skips `sck_n` and `net113` (one sink each) and the forwarded `uio_out[3]` (no internal sink).
- `[EST-0026]`: global-route estimates during post-GRT repair/resize, not errors in final detailed route (`reports/flow.log:131–2149`). The 2,002 lines include two message-limit notices. All 112 distinct **printed** pin/net pairs on 52 nets were cross-checked against `trial-final`: correct DEF endpoints, `+ ROUTED`, and all 52 present as `*D_NET` in each min/nom/max SPEF. The message cap precludes auditing unprinted pairs one by one. Detailed route/DRC, extracted STA, LVS and functional GL independently checked the final result.
- Router skipped LEF58 enclosure entries without CUTCLASS on Via1–4. The optional long-wire threshold and full-chip IR voltage-source file are unset; neither is a sign-off result. Eight antenna gate-data omissions are the unused `ena` and seven unused `uio_in` bits. Icarus's FST warning at `test/tb.v:11` is the ordering of the two `$dumpvars` calls, not a pin-check failure.
- All nine isolated SPI reports (`*.rpt:962–965`) intentionally warn about missing `set_input_delay` for `uio_in[2]` in the final unresolved-path check. `tools/spi_timing.tcl:49–53` removes the temporary MISO delay after the device-specific probes so the report exposes the unqualified external path. That warning is not a missing path in the probes and is not a sign-off waiver.
- The LDI working route, state and test artifacts were copied to the archive before running tools; timestamped evidence remains in place. `main`, both prior candidate refs and the stash were preserved. CI precheck/viewer are stale. Nothing pushed, merged, submitted, or changed in the issue tracker.
