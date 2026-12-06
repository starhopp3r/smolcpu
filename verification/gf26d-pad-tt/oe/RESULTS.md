# OE handoff results — draft `bi_24t`, TT, IE=1

Four diagnostic measurements, 2026-12-06. A stayed at one rail for each entire run; only OE toggled. The [measurement contract and rerun command](README.md) were written before simulation. Conditions: draft packaged **schematic**, ngspice 42, typical device sections, 25 °C, ideal 3.30 V core and I/O supplies, OE slew 500 ps (10–90%), fast CMOS mode, internal pulls off, 10 pF external PAD, 0.1 pF Y. A 1 kΩ external resistor pulls **opposite** the driven level. These are not measured board loads.

| A / external bias | Max step | OE↑ → PAD 50% toward A (ns) | OE↓ → sustained \|Icell\| < 0.33 mA (ns) | PAD at current endpoint (V) | OE↓ → PAD 50% back toward bias (ns) |
|---|---:|---:|---:|---:|---:|
| Low / pull-up | 5 ps | **1.925537** | **12.605117** | 1.893687 | 10.519431 |
| High / pull-down | 5 ps | **2.477284** | **12.928975** | 1.421627 | 10.987951 |
| Low / pull-up | 10 ps | 1.925674 | 12.603589 | 1.893516 | 10.519485 |
| High / pull-down | 10 ps | 2.477438 | 12.928909 | 1.421644 | 10.988045 |

Times are relative to the matching **OE 1.65 V** crossing, not the start of its ramp. At 5 ps, settled low drive sank **3.2604 mA** (PAD 0.03960 V); high drive sourced **3.2399 mA** (PAD 3.23986 V), sampled at 55 ns. After OE fell, PAD crossed 1.65 V on its way back while terminal current was still **−0.3845 mA** (low case) or **+0.3845 mA** (high case). The final crossings into the current band occurred **2.086 ns** and **1.941 ns** later, respectively, with no exit to 180 ns. The 1.65 V return is not release. The probe includes the cell's displacement current; even the current criterion is **not** a measurement of individual output-transistor conduction or a safe time to enable a second driver.

**Checks.** Linear interpolation of the saved signed-current and voltage samples agrees with all ngspice `meas` endpoints within 0.1 ps. The integrated probe current minus resistor current accounts for the charge change on the external capacitor in both transitions. All four traces reach 180 ns. Halving the maximum step shifted enable by at most **0.154 ps** and current-defined release by at most **1.528 ps**; digits above support reproduction, not physical precision. The measured JSON in each case includes settled PAD/current and charge residuals as well as the delays.

**Warnings.** All four raw logs, lines 10–11, contain `Warning: IKK too small - model effect disabled!` twice per invocation (eight total). ngspice does not identify the instance in those lines. The model effect was disabled by the simulator; its effect on these values is unknown. No model edits or warning suppression; no other warning or transient error reported.

**Evidence.** Each capture contains its expanded deck, full waveform with signed PAD terminal current, simulator log and `measured.json`: [low/5 ps](recorded/a0-5p/), [high/5 ps](recorded/a1-5p/), [low/10 ps](recorded/a0-10p/), [high/10 ps](recorded/a1-10p/). See [image and verified archive/member hashes](recorded/provenance.txt), [capture checksums](recorded/SHA256SUMS) and [method hashes taken before the transients](recorded/METHOD.sha256). The [data pilot](../README.md) has the Ciel archive source and exact-image transfer instructions.

[Independent reviews and follow-up](REVIEW.md): after correcting missing-result handling, capture selection and signed-crossing validation, all four cases were simulated again. The archived waveforms were byte-identical to the originally reviewed captures, all four final measurement JSONs reproduce from them, and six checker tests passed. The review-baseline copy documents the first method; `recorded/` is the current evidence.

This adds one receiver-enabled OE experiment to #13. It is **not** a min/max timing arc, a final-shuttle characterization, a host/memory contention test, or an end-to-end SPI allowance. Other PVT, control slew, loading and bias, extracted mux/pad interconnect, package, actual board and bus owners remain outside this test. No production delay or handoff budget is derived from it.
