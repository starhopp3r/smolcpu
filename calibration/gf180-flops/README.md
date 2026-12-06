# GF180 retained-flop calibration (issue #2)

This is not the CPU or a submission design. On each `clk` rising edge, four independent `ui_in` bits reach the matching `uo_out` pins directly through DFFs. The other four use synchronous active-low clear. There is no clock enable or `ena` gating. All `uio` pins remain inputs. The experiment samples clean simulator stimulus; it does not qualify asynchronous board inputs.

## Measured result

| Cell variant (`gf180mcu_fd_sc_mcu7t5v0__` prefix) | Yosys mapped | Final routed | Installed LEF size (µm) | Area per cell (µm²) |
|---|---:|---:|---:|---:|
| `dffq_1` | 8 | 0 | 16.24 × 3.92 | 63.6608 |
| `dffq_2` | 0 | 8 | 17.36 × 3.92 | 68.0512 |
| `and2_1` | 4 | 4 | 4.48 × 3.92 | 17.5616 |
| `tiel` | 16 | 16 | 2.24 × 3.92 | 8.7808 |
| `dlyb_1` | 0 | 9 | 8.96 × 3.92 | 35.1232 |
| `clkbuf_16` | 0 | 3 | 28.00 × 3.92 | 109.7600 |

Sources: mapped `06-yosys-synthesis/reports/stat.rpt` and `.nl.v`; routed `53-odb-cellfrequencytables/cell.rpt` and final `.pnl.v`; actual `CELL_LEFS` from `resolved.json`. The mapped netlist connects each of the eight Q paths to a different output and has one AND with `rst_n` on each upper-bank D path. Post-placement repair reported eight slew violations and eight resizes (`32-openroad-repairdesignpostgpl`); the final netlist still has all eight flops, now `dffq_2`. The same pin test also passed on that netlist.

- **Mapped area:** 720.0256 µm² including tie cells, of which 509.2864 µm² is the eight flops. Synthesis adds exactly one `and2_1` (17.5616 µm²) per synchronously cleared bit: 81.2224 µm² per cleared bit versus 63.6608 µm² bare. On the routed cell variants those figures are 85.6128 vs 68.0512 µm², before shared flow overhead. No per-bit enable or CPU datapath overhead was measured.
- **Routed logic and control:** 40 cells, 1,400.5376 µm² by LEF sum, counting ties, clock buffers and timing repair but excluding all fill, decap, tap and endcap cells. Core bbox `(3.36, 3.92)` to `(343.28, 156.80)` µm = 51,966.9696 µm². Routed logic area/core = 2.69505%. The final histogram's other 1,235 instances are 78 `endcap`, 348 `filltie`, 67 `fill_1`, 30 `fill_2`, and 302/7/60/287/56 `fillcap_4/16/32/64/8`; no physical-only class is in that ratio.
- **TapeLoop harden summary:** 1.39% is the earlier global-placement result (`GPL-0019`: 701.279 µm² movable / (51,966.970 − 1,527.859) µm² free core). The summary's 118 cells include 78 endcaps; 1,275 instances includes all physical cells. Neither this utilisation nor the final area/core figure is the 60% placement-density setting.
- **Checks:** At the 20 ns hardening constraint, worst setup/hold slack was +10.616/+3.991 ns with zero violations in the summary. Magic and router DRC, LVS and antenna counts were each zero. KLayout DRC did not run. No CPU fit, CPI, board timing, sign-off or submission readiness follows from this result.

## Evidence and warnings

| Check | TapeLoop run under `.tapeloop/runs/` | Result |
|---|---|---|
| Red RTL | `20261206T023018Z-test` | `test_independent_rising_edge_capture` failed on the original combinational example: output changed before a rising edge. |
| Green RTL | `20261206T023031Z-test` | Full suite: `test_independent_rising_edge_capture` passed (1/1). |
| Lint | `20261206T023035Z-lint` | Passed; no warnings or errors. |
| Harden | `20261206T023118Z-harden` | Passed on the green RTL; `run.json`, `reports/` contain the summary and cited evidence. |
| Functional gate level | `20261206T023204Z-gl-test` | Same test passed (1/1). |

The lint wrapper (`02-lint.log:5–28`) also reported legacy GF configuration keys, not Verilator diagnostics: deprecated `FP_PDN_MULTILAYER`, `FP_PDN_VPITCH`, `FP_IO_VLENGTH` and `FP_IO_HLENGTH`; unknown `LIB_FASTEST`, `LIB_SLOWEST` and `LIB_SYNTH`; and removed `VDD_PIN_VOLTAGE` (the warning points to Liberty instead). No template or PDK settings were changed.

Harden warnings (`reports/warning.log` and cited step logs):

- No project PnR/signoff SDC; the generic SDC used 20% of the period, or 4 ns, for I/O delay. This is not a board constraint.
- The DEF pin-template step ignored the `VPWR`/`VGND` Bterms declared as power/ground when applying the template. The resizer's two reported floating nets were exactly `VGND`/`VPWR`; the later LVS summary was clean.
- `STA-1140` (18): matching min/nom/max RC corners reread the same SS, TT or FF Liberty, as the corner/file log shows. This is a duplicate library warning, not a missing library.
- `DRT-0349` (8): the router explicitly skipped `LEF58_ENCLOSURE` entries without `CUTCLASS` on Via1–Via4. The router's zero count does not certify support for the skipped entries; local Magic DRC separately reported zero.
- Long-wire checker skipped because `WIRE_LENGTH_THRESHOLD` is unset. No `VSRC_LOC_FILES` for top-level integration, so no IR-drop conclusion is drawn. KLayout DRC was disabled by the template (`RUN_KLAYOUT_DRC: 0`).
- Nine inputs did not have antenna gate data: the eight `uio_in` bits and `ena` are intentionally unused. No antenna violations were reported.

## Reproduce in a disposable checkout

Use the GF template at `4178203d1823306958c277f8ac18edd3df71c9b6`. For exact inputs on the measurement machine, overlay the files under `local-artifacts/inputs/` at that checkout's root. Its `info.yaml` retains the historical CPU pin labels for provenance; those labels do not describe this calibration's wiring. Otherwise copy `project.v` and `test.py` here over the disposable checkout's `src/project.v` and `test/test.py`, keep its template harness and `src/config.json`, and use the same top module and 1×1 metadata (`clock_hz: 10000000` on the measured project). `CLOCK_PORT` was `clk`, `CLOCK_PERIOD` 20 ns, and `PL_TARGET_DENSITY_PCT` 60; `src/config.json` SHA-256 starts `8dfa9d29537da2a16`. For the red run, install only the test over the original template RTL first. Open TapeLoop in the disposable checkout and run full `tt_test`, `tt_lint`, then `tt_harden` and `tt_gl_test`. Do not stage these calibration sources for submission.

Recorded versions: LibreLane 3.0.14 image `ghcr.io/librelane/librelane@sha256:f91b21d75f79871f9ccf37451020b5d2f7b3236881a997ff709c561e8280a30f`; Yosys 0.62 (`7326bb7d6641500ecb285c291a54a662cb1e76cf`); support tools `53ac72e47ea11d042505263ca35e0a7683d12a86`; `gf180mcuD` open_pdks `54435919abffb937387ec956209f9cf5fd2dfbee`. The measured resolved config, histogram, GDS and both netlists are in ignored `local-artifacts/physical/`; full working output is in `local-artifacts/work-runs/`. The archived RTL and test are the only design inputs in this directory intended for version control. The CPU's RTL and test were restored, so its stage table shows the calibration checks as stale, not CPU passes.
