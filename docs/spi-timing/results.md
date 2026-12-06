# #13: isolated SPI timing and recovery margin

## Scope and reproduction

Not board sign-off, and not a replacement for the generic harden. The user approved a separate read-only analysis and then one additional deselected CPU cycle after RAM completion. Do not close #13 or #3 from these results. CPU/SCK remain 10 MHz; 1x1 and the pinout are unchanged.

`tools/spi_timing.py` runs OpenSTA 2.7.0 from LibreLane 3.0.14 against a routed `final/` directory. It mounts the layout and Liberty directory read-only, hashes inputs before/after, rediscovers receive-flop D pins by their Q nets, and runs all three RC × three PVT views. It never writes the implementation SDC or records a TapeLoop stage. Run from the project root:

```sh
python3 tools/spi_timing.py \
  --final runs/wokwi/final \
  --lib-dir "$HOME/.tapeloop/toolchain/pdk/librelane-3.0.14/ciel/gf180mcu/versions/54435919abffb937387ec956209f9cf5fd2dfbee/gf180mcuD/libs.ref/gf180mcu_fd_sc_mcu7t5v0/lib" \
  --ram-recovery-cycles 2 --output /tmp/spi-new-analysis
```

The output directory must not exist. Use `--ram-recovery-cycles 1` only with the old layout/schedule. This argument is an independently verified functional schedule, not something STA infers. Input manifest paths describe the machine used, and hashes identify exact files. The pinned image ID is recorded in each manifest. Libraries: GF180 `gf180mcu_fd_sc_mcu7t5v0`, PDK revision `54435919abffb937387ec956209f9cf5fd2dfbee`.

## Baseline preserved: e22bc76

Harden `20261206T072821Z-harden`, preceded by 26/26 RTL and followed by 26/26 functional GL. Generic 100 ns timing uses 20 ns input/output delays, 0.25 ns uncertainty and the generic load/driver model. These are not board constraints. Archived generic reports remain in `.tapeloop/runs/20261206T072821Z-harden/`; the working `runs/wokwi` directory is overwritten by a new harden. The user confirmed saving the full baseline layout before the new harden (the guard blocked an agent copy into `runs/`); the saved location was not supplied or independently verified.

| Corner | Generic setup ns | Generic hold ns | Slew violations | Isolated RAM→flash lower bound ns |
|---|---:|---:|---:|---:|
| nom_tt_025C_3v30 | 27.5365 | 0.8038 | 0 | 99.09862 |
| nom_ss_125C_3v00 | 22.7010 | 1.9001 | 0 | 98.15555 |
| nom_ff_n40C_3v60 | 28.4326 | 0.3415 | 0 | 99.49219 |
| min_tt_025C_3v30 | 27.5478 | 0.8024 | 0 | 99.10335 |
| min_ss_125C_3v00 | 23.0719 | 1.8974 | 0 | 98.16734 |
| min_ff_n40C_3v60 | 28.4396 | 0.3408 | 0 | 99.49437 |
| max_tt_025C_3v30 | 27.5229 | 0.8056 | 0 | 99.09340 |
| max_ss_125C_3v00 | 22.2531 | 1.9031 | 0 | 98.14217 |
| max_ff_n40C_3v60 | 28.4242 | 0.3424 | 0 | 99.48986 |

All baseline generic setup/hold and max-capacitance violation counts are zero. Summary reports 54.191% utilisation, 1247 cells, 2974 instances, zero Magic/router DRC, LVS errors and antenna violations. KLayout DRC was disabled, not passed. Source: archived run.json and `reports/57-openroad-stapostpnr/summary.rpt`.

The repository script reproduced the earlier scratch result exactly: **98.14217 ns** at max_ss. Full isolated reports, input/tool hashes and numeric results are in [e22bc76/](e22bc76/). This conservative lower bound below 100 ns does not prove a physical violation. It means the chosen bound cannot establish the project target. All nine baseline estimates have the same deficiency.

Baseline generic SDC SHA256: `f2f0e6c734b72da6273b52fa4dabd36c53b0c6562701fa6b72beda9515771d65`.
Archived generic summary SHA256: `4e2480e92d2f5c188fa037f18b34d87d94609feb101168c339f20d8e18bcabd4`.

The separate [GF26d draft pad pilot](../../verification/gf26d-pad-tt/README.md) measures A→PAD for IE=1 and IE=0 in the same TT transistor-level fixture. It is one diagnostic operating point, not an external min/max delay; none of the routed budgets here use it.

## Method and limits

- SCK is related to clk, generated at `uio_out[3]` with edges `{2 3 4}`. Full MOSI clock paths verify propagation through `sck_gate/Q`, inversion and routed output; MISO paths show propagated SCK falling launch versus CPU falling capture. Gate-enable checks use the library arcs at `sck_gate/E`.
- Generic I/O delays are removed on SPI pins only. A **20 ns algebraic offset** is temporarily used to expose full related-clock paths, then removed. It is neither an external bound nor a pass criterion. Subtract that offset to obtain budgets; never interpret the printed probe slack as board slack. Non-SPI constraints remain independently intact.
- MISO max external round-trip budget = probe setup slack + 20 − device clock-to-valid max (6 ns flash, 5.5 ns RAM). Min budget = 20 − probe hold slack − 1.5 ns successive-bit hold. Round trip here means outbound external SCK plus returning external MISO; routed SCK propagation is already included once. These bounds still depend on the generic input driver/slew model.
- MOSI permissible max external skew = probe setup slack + 20 − 2 ns setup. Minimum skew = 20 + 2 ns hold − probe hold slack. Skew is MOSI external delay minus external SCK delay with opposite min/max endpoints, as derived in the [timing plan](../spi-board-timing.md).
- CS recovery bound = N × 100 ns + earliest next-select fall delay − latest previous-select rise delay. N=1 baseline, N=2 after the approved change. Independent bounds do not claim simultaneous occurrence and take no correlation credit. Pulse and CS arithmetic does **not** incorporate additional clock duty/jitter/recovery uncertainty: subtract a qualified bound before sign-off.
- First SCK rise/select setup, last rise/read tail, last fall/CS hold, and maximum CS-low bounds use the functional schedule plus routed earliest/latest edges. Periodic STA alone does not prove correct first/last edge count, no glitches, abort behavior or protocol state. RTL/functional GL cover logic, not routed transient behavior.
- Internal minimum-pulse-width checks are not the 45–55 ns memory-pin requirement. Report both the modeled SCK-port duty estimates and the remaining external rise/fall skew and slew requirements separately.

## Unresolved paths and qualifications

| Item | Required qualification |
|---|---|
| SCK | External rise/fall delays, duty distortion, actual load/slew; 45–55 ns pin phases and valid first/last pulses |
| MOSI | Min/max external skew; actual memory setup/hold at each capture edge including first and last bits |
| MISO successive bits | Outbound/return min/max bounds and input slew; 1.5 ns hold and 6/5.5 ns valid assumptions apply only to qualified parts/conditions |
| First/last MISO bit | First-valid after address boundary; hold through final capture versus deselect-induced output release |
| CS setup/tail | External CS/SCK skew; flash setup ≥3 ns, RAM ≥2.5 ns; RAM read-tail recommendation >105.5 ns at nominal 100 ns period |
| Recovery/contention | ≥100 ns at devices, qualified clock uncertainty; old device release before new output enable (7 ns flash / 5.5 ns RAM disable maxima are not hold minima) |
| RAM CS-low | Standard-grade ≤8 µs; extended grade unsupported; no paused active burst |
| Reset abort | Separate contract, not normal completion; no normal read-tail or interrupted-store guarantee |

Manufacturer bounds are source claims from `docs/research.md` F2.2/F8.2/F9.1/F12.1 and the final min-delay clarification, not fitted-board measurements. Mux, pad, package and board delays/load remain **unbounded under #3**, not zero. Therefore every board-level SPI path above remains **UNRESOLVED**.

Expected probe warning: after temporary delays are removed, OpenSTA reports MISO missing `set_input_delay`. This is intentional and must not be suppressed or presented as passing. Unconstrained output paths are explicitly listed even if OpenSTA's endpoint diagnostic is silent.

## Recovery change status

Test-first red: `20261206T074531Z-test`, three expected failures. Green: `20261206T074603Z-test`, all 26 tests; lint `20261206T074631Z-lint`, zero errors/warnings. Updated LD/ST schedule 94 clocks and halt sweep bound 97 clocks; see [program verification](../program-verification.md).

Final evidence: RTL `20261206T075607Z-test` 26/26; lint `20261206T075634Z-lint` zero errors/warnings; harden `20261206T075640Z-harden` passed; GL `20261206T075854Z-gl-test` 26/26. Both simulation sweeps give 188 requests, stop PCs {2: 184, 3: 4}, worst 95.9 clocks against the 97-clock bound. No timing target, pin or tile change.

With user approval the old instance-number placements were removed. The first new run (`20261206T075245Z-harden`) met setup/hold but had six max_ss slew violations on `gpr[2][3]`, worst 3.047428 ns versus 3 ns. Its isolated results are in [recovery-075245/](recovery-075245/); they are historical, not final. The user approved increasing `GRT_DESIGN_REPAIR_MAX_SLEW_PCT` from 35 to 40, without relaxing the limit. The final run has zero setup, hold, max-capacitance and max-slew violations in every view.

### Final generic and SPI comparison

All periods remain 100 ns. SPI figures below use the generic port-load/input-driver model and exclude external delays and additional recovery uncertainty.

| Corner | Generic setup ns | Generic hold ns | RAM→flash lower bound ns |
|---|---:|---:|---:|
| nom_tt_025C_3v30 | 27.5008 | 0.7865 | 199.14962 |
| nom_ss_125C_3v00 | 22.4572 | 1.8648 | 198.25331 |
| nom_ff_n40C_3v60 | 28.4110 | 0.3309 | 199.52473 |
| min_tt_025C_3v30 | 27.5158 | 0.7848 | 199.15329 |
| min_ss_125C_3v00 | 22.8754 | 1.8619 | 198.26212 |
| min_ff_n40C_3v60 | 28.4203 | 0.3299 | 199.52648 |
| max_tt_025C_3v30 | 27.4827 | 0.7885 | 199.14547 |
| max_ss_125C_3v00 | 21.9518 | 1.8684 | 198.24313 |
| max_ff_n40C_3v60 | 28.3999 | 0.3321 | 199.52285 |

Sources: final harden archived `reports/57-openroad-stapostpnr/summary.rpt`, and repository [recovery-075640/](recovery-075640/) full isolated reports/manifest/budgets. Recovery lower bound improves **98.14217 → 198.24313 ns**; its conditional allowance above the 100 ns target is **98.24313 ns for adverse external CS skew plus additional uncertainty**, not measured board slack.

Final harden summary: **53.599% utilisation, 1206 cells, 2921 total instances, worst setup 21.952 ns, worst hold 0.330 ns**, zero Magic/router DRC, LVS errors and antenna violations. KLayout DRC did not run. Synthesis mapped **126 dffq_1 + 24 dffnq_1** (150 flops), logic area 23534.7392 µm², sequential area 9601.8048 µm² (`06-yosys-synthesis/yosys-synthesis.log:2903–2932`). Global-placement movable standard-cell area 27034.739 µm² / (core 51966.970 − fixed 1527.859 µm²) gives the reported 53.599%; it is before CTS/fill, not synthesis area divided by die area (`28-openroad-globalplacement/openroad-globalplacement.log:30–37`).

### Final conditional SPI budgets

| Check | Most restrictive value across nine views |
|---|---:|
| Gate-enable setup / hold slack | +41.17494 / +51.55837 ns |
| SCK macro-port high interval | 49.23814–50.04837 ns |
| SCK macro-port low interval | 49.95163–50.76186 ns |
| MOSI permitted external skew (min/max) | −49.12433 / +31.80664 ns |
| Flash MISO permitted external round trip (min/max) | −50.78645 / +41.76876 ns |
| RAM MISO permitted external round trip (min/max) | −50.58421 / +42.20724 ns |
| Flash / RAM select-to-first-rise lower bound | 44.60743 / 44.60681 ns |
| RAM last rise / fall to release lower bound | 151.42323 / 101.51075 ns |
| Flash last fall to release lower bound | 101.53753 ns |
| RAM CS-low upper bound | 4101.75632 ns |
| Flash→RAM recovery lower bound | 198.13909 ns |

Negative MISO minimum budgets do not specify negative physical delay; nonnegative round-trip delays leave modeled successive-bit hold headroom. First/last-bit disable timing remains separately unresolved. Pulse/CS estimates require qualified duty/jitter and transition-dependent external delay bounds; none of these rows is board sign-off.

### Warning disposition

All references below are within `.tapeloop/runs/20261206T075640Z-harden/reports/` unless stated otherwise.

- **Explained:** Yosys lowers `gpr` to registers (`06-yosys-synthesis/yosys-synthesis.log:22`); the register file is intended, not inferred SRAM.
- **Explained:** PNR/SIGNOFF fallback SDC (`warning.log:1–2`) is the deliberately retained generic baseline. SPI constraints exist only in the separate read-only probe.
- **Explained:** DEF-template application ignores POWER/GROUND bterms (`27-odb-applydeftemplate/odb-applydeftemplate.log:2–3`); resizer floating nets are explicitly VGND/VPWR (`32-openroad-repairdesignpostgpl/openroad-repairdesignpostgpl.log:144–146`). Final LVS reports zero errors.
- **Explained:** repeated library names occur while loading PVT models for multiple RC views (`32-openroad-repairdesignpostgpl/openroad-repairdesignpostgpl.log:7–10`). All nine final timing views are present.
- **Explained:** CTS skips sck_n and net103 with one sink and uio_out[3] with zero internal sinks (`35-openroad-cts/openroad-cts.log:50–52`). The separate full-path reports verify SCK propagation, not a missing CPU clock tree.
- **Explained, final checks used instead:** EST-0026 reports missing route-to-pin estimates during intermediate global-route overflow iterations (`41-openroad-repairdesignpostgrt/openroad-repairdesignpostgrt.log:244–248` and subsequent repeats, with message-limit truncation). Those intermediate estimates are not final timing evidence. Final extracted max SPEF includes the cited `_0000_` connection `_0969_/ZN`→`_1689_/D` (29.44 Ω, 0.00618281 pF total); final annotation reports have zero partially unannotated drivers. The 22 unannotated drivers are eight unused top inputs and 14 unconnected CTS load-buffer outputs, not used signal paths (`57-openroad-stapostpnr/*/checks.rpt`, annotation section). Detailed route/LVS passed. This explains why the intermediate warnings do not establish missing final routing; it does not claim to diagnose the estimator's internal cause.
- **Explained limitation:** router skips unsupported LEF58_ENCLOSURE without CUTCLASS on Via1–4 (`46-openroad-detailedrouting/openroad-detailedrouting.log:15–22`). Magic/router checks completed clean; local KLayout was disabled, and CI precheck is still required.
- **Fixed:** the first trial's 3.047428 ns slew regression is absent in every final view after stronger repair. No limit was relaxed.
- **Intentional unresolved warning:** isolated SPI reports end with MISO missing input delay after removal of temporary probes. Do not suppress it or mark unbounded SPI paths passed.

Earlier baseline/trial summaries additionally reported an unset long-wire threshold: that optional checker was skipped, not passed. CI precheck/viewer are not run for these changes; nothing was pushed.
