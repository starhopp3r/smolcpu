# Bounded sequential fetch — local release comparison (2026-12-06)

**User-visible benefit:** The unmodified assembled Fibonacci program reached its eighth output `0D` **504 CPU clocks earlier** (178.3 vs 228.7 µs) at 10 MHz. The RAM round-trip and the software-paced counter are not faster. This candidate combines the [unconditional reset fix](reset-trial.md) with a two-word serial read after eligible register moves. No new pin, assembler encoding, RAM command, clock or tile. This is simulation and macro-route evidence, not board qualification or CI approval.

## What changed on the wire

A **fresh word** transmits `03` and a 24-bit byte address then receives two bytes (48 rising and 48 falling SCK edges). Only a first-word MOV away from `FFF` with synchronized HALT low on its final trailing edge can initiate a **pair**: write old Rs into Rd, preserve Z/C, advance PC, continue with exactly 16 uninterrupted SCK pulses from the same flash select. No second header, third word, paused SCK or speculative fetch. The second word returns to normal decode/execute with a normal CS tail. A branch cannot initiate a continuation, regardless of outcome. Reset aborts, and the CPU idles exactly as in the reset trial; normal post-RAM recovery is unchanged. Manufacturer basis: [Winbond W25Q128JV Rev F §8.2.6 Fig 14](research/performance-flash.md); the fitted part remains unknown.

| Measured work / resource | Release `aa4155e` | MOV pair, 45% repair margin |
|---|---:|---:|
| First flash select → checked successor after `00 01 01 02 03 05 08 0D` | 2288 clocks | 1784 clocks |
| First flash select → stable eighth output `0D` | 2287 clocks | 1783 clocks |
| Completed RAM round-trip: first select → HLT sustained idle | 393 clocks | 393 clocks |
| Startup (last sampled reset → first select) | 1 clock | 2 clocks |
| Longest instruction incl. recovery; observed halt worst / limit | 94; 95.9 / 97 clocks | 94; 95.9 / 97 clocks |
| Worst routed setup / hold at 100 ns | +21.9518 / +0.3299 ns | +18.7408 / +0.3444 ns |
| Utilisation; cells reported by harden (includes endcaps) | 53.599%; 1206 | 55.083%; 1279 |
| Synthesis logic area; mapped flops | 23534.7392 µm²; 150 | 24377.6960 µm²; 150 |
| Full RTL / functional GL | 26/26 each | 31/31 each |

Start/finish, image hex, initial data, acceptance and baseline extraction: [frozen scorecard](performance-baseline.md). Direct output timer on unchanged baseline: `111802Z-test`, `111831Z-gl-test`. Both use `clk↑+10 ns` for the two pin samples (no simulator wall time). Candidate: `113924Z-lint` (clean), `113932Z-harden`, full `114835Z-test` and `114904Z-gl-test`. Earlier 30-test runs `113855Z-test` and `114059Z-gl-test` preceded the final review's test-only additions. Read `First flash select`, `Boundary halt`, `checked bins` and the per-test PASS rows in each make log; do **not** multiply a bin count by an arbitrary duration when a bin has multiple durations. The 14 continuations each save 32 header clocks and four sequencing clocks. The reported placement utilisation is 27783.289 / (51966.970 − 1527.859) µm² = 55.083% (`28-openroad-globalplacement` lines 30–37). The cell counts include 78 endcaps on each route; excluding endcaps, fill and taps gives 1128 vs 1201 routed logic/support cells. Synthesis mapped 982 cells in the candidate, not 1279. Same 44 Fibonacci instructions, including seven taken JMPs. The 393-clock trace still checks six word addresses, `02 00 00 E1 96`, `03 00 00 E1` returning `96`, all 256 final RAM bytes, OUT `96`, HLT PC 5 and quiet bus. No shortened counter loop contributes to the comparison.

Pin-level costs in uninterrupted execution: unpaired fresh ordinary/branch 52, fresh LD/ST 94, fresh HLT to sustained idle 49, pairing MOV 48 to start of second word. Continued ordinary/branch/LD-ST/HLT: 20/20/62/17; a continued MOV is ordinary. Count a continuation from the trailing fall of bit 48, **not** a fictional CS edge. `test/spi_bus.py` keeps actual transactions, separately slices logical word events and derives the adjacent byte address from the observed header. The 27 ISA/outcome bins and 188-phase halt sweep remain. A separate test requests HALT on either side of the paired boundary, checks a drained vs suppressed store, then resets during a continuation. An additional request just after rise 47 distinguishes the two-flop HALT decision from raw or first-stage HALT. `paired_ram_and_halt_cycle_counts` measures headerless ST=62, LD=62, HLT=17 from fall 48 in both full runs, comparing read/write bytes, OUT and RAM. The wrap test walks `200`, `400`, `800`, `FFF` and checks restart at zero. Red `113203Z-test`: prior design released flash after MOV; full suites green above. The high-address test would catch swapped upper PC bits or a continuation over `FFF`; test-only additions are not an ISA feature.

## Nine final routed views

Each view is 100 ns, setup and hold TNS zero; zero setup/hold, cap and slew violations (`113932Z-harden/reports/57-openroad-stapostpnr/summary.rpt:6–15`). The first pairing route `113546Z-harden` was **rejected** despite 30/30 GL: three max-SS slew violations on `_1054_/ZN`, `fanout22/I`, `fanout23/I`, worst 3.012083 ns vs 3.000000 ns. The final run increases the resizer's repair margin 40→45, **not** the slew limit. It uses more area and has less worst setup slack than the release; no maximum frequency inferred.

| View | Setup ns | Hold ns | Reset flash→flash ns | Reset RAM→flash ns |
|---|---:|---:|---:|---:|
| nom_tt_025C_3v30 |27.4875|0.8105|199.26308|199.09492|
| nom_ss_125C_3v00 |19.1805|1.9134|198.49612|198.13176|
| nom_ff_n40C_3v60 |28.4033|0.3449|199.58522|199.49310|
| min_tt_025C_3v30 |27.5040|0.8093|199.27431|199.09853|
| min_ss_125C_3v00 |19.5237|1.9113|198.51859|198.13954|
| min_ff_n40C_3v60 |28.4133|0.3444|199.59154|199.49507|
| max_tt_025C_3v30 |27.4679|0.8118|199.25011|199.09102|
| max_ss_125C_3v00 |18.7408|1.9157|198.47431|198.12323|
| max_ff_n40C_3v60 |28.3913|0.3457|199.57752|199.49103|

Reset gaps are `200 + d(flash,min_fall) − d(old select,max_rise)` per corner, where d is arrival less launch time. Previously the nominal term could be 100, yielding 98.13854/98.24313 ns. Now the tighter result **198.12323 ns** leaves **98.12323 ns** above the 100 ns target **before external skew and additional uncertainty**, not a measured device margin. Cold/idle reset with no active select has no preceding CS edge to measure.

## SPI audit (ns; worst across nine views)

| During normal execution | Release | MOV pair |
|---|---:|---:|
| Gate enable setup / hold |41.17494 / 51.55837|41.15354 / 51.57397|
| SCK high interval |49.23814–50.04837|49.24520–50.06173|
| SCK low interval |49.95163–50.76186|49.93827–50.75480|
| MOSI allowed external skew min / max |−49.12433 / 31.80664|−49.18150 / 31.89276|
| Flash MISO allowed round trip min / max |−50.78645 / 41.76876|−50.87410 / 41.57206|
| RAM MISO allowed round trip min / max |−50.58421 / 42.20724|−50.54562 / 42.21822|
| Select→first rise lower bound flash / RAM |44.60743 / 44.60681|44.95941 / 44.55176|
| RAM last rise / fall→release |151.42323 / 101.51075|151.34753 / 101.43159|
| Flash final fall→release |101.53753|101.34431|
| RAM CS-low maximum |4101.75632|4101.50795|
| Normal flash→RAM / RAM→flash minima |198.13909 / 198.24313|198.84313 / 198.12323|

The second word changes **how long flash is selected**, not any active SCK phase. Candidate nominal flash CS-low is 4900 ns (single) or 6500 ns (pair); worst upper bounds 4901.52569 / 6501.52569 ns (`nominal + d(flash,max_rise) − d(flash,min_fall)`). Normal flash→flash has 300 ns nominal between physical frames, hence ≥298.47431 ns across the nine views. There is no deselection/ownership transition between two paired words. RAM limits, first-edge setup and last-edge tails are still qualified separately. The post-route SPI probe propagates SCK `{2 3 4}`; 20 ns is a removed algebraic offset. Its final missing MISO delay is **unbounded**, not passing board timing. Successive-bit allowances do not bound first-valid, last-bit hold, tri-state overlap or the actual pad/board path.

Reproduce with the **candidate's own** routed `final/` and GF180 library revision `54435919abffb937387ec956209f9cf5fd2dfbee`:

```
python3 -m unittest discover -s tools -p 'test_*.py' -v
python3 tools/spi_timing.py --final <final-dir> --lib-dir <7t5v0-lib-dir> --ram-recovery-cycles 2 --output <new-report-directory>
```

Six assembler and four parser tests passed. Pinned LibreLane 3.0.14; full raw nine-view reports, measured budgets, manifest and frozen final inputs retained outside git at `~/smolcpu-routes.iESPsE95/pair45-{spi,final}` on the run machine. Netlist SHA256 `2214f067dc514a34da2dc8d6522a1aedea5815d60e13e4546ff0a0f4ea66b0a6`; min/nom/max SPEF prefixes `6a52c5fa8528`, `1a47f42b664a`, `977acd3bf91d`. These differ from the baseline and the rejected route. Raw archives have not been published. Retain them for any promotion review.

## Warning and release boundary

- `113932Z-harden/run.json` and its cited logs: GPR lowered to intended registers; PNR/signoff SDC are generic; repeated Liberty names reflect separate PVT loads across RC views. DEF ignores supply bterms and the two floating resizer nets are VGND/VPWR. CTS skips `sck_n` and `net102` with one sink and forwarded SCK with no internal sinks. Final annotation has 8 unused input drivers and 13 unused CTS load outputs, zero partially annotated drivers. No positive-slack inference for unconstrained external pins.
- No router/Magic DRC, LVS or antenna violations. Eight unused inputs have no antenna gate information. Via1–4 LEF58 enclosure rules without CUTCLASS skipped by router; local KLayout DRC/XOR disabled. Optional wire-length checker skipped (threshold unset); unspecified voltage-source locations preclude a full-chip IR-drop conclusion. Simulator dump warning: two `$dumpvars` calls can select `dump.fst` before `$dumpfile`; used independent pin observers and passing cocotb assertions, not that dump, as evidence.
- CI-only precheck/viewer and a fresh CI test/docs/GDS/GL on this SHA still required after approved promotion/push. No portal or submission action. On hardware, supplement [#16](https://github.com/starhopp3r/smolcpu/issues/16)'s baseline 48-clock check with the candidate's 64-pulse pair, reset-abort→flash interval, and host release through the first sampled reset. The issue and board qualifications remain open.
