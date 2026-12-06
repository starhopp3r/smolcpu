# Unconditional reset recovery: local checkpoint

Change: clear architectural state on the same sampled edge as before. Reset directly enters the existing deselected recovery state, unconditionally. From the last sampled low edge to the first PC-zero flash select is **2 clocks**, not 1. No interrupted-frame detector, no change to 52/94-clock execution, CS-low width, or 97-clock functional halt limit.

`reset_has_unconditional_deselected_cycle`: red `111946Z-test` (selected on edge one); green in full RTL `112030Z-test` and GL `112253Z-gl-test`, 27/27 each, same images and pin assertions. Checks flash, LD and ST aborts, cold, idle and repeated reset; no assertion about an interrupted store result. Lint `112100Z` clean; assembler + SPI parser 10/10. Pin traces: 188 halt phases, worst 95.9 clocks. Fibonacci, first flash select to successor after eight OUTs: **2288**. For comparison even if a later protocol has no successor CS edge, also time first flash select to the first stable `0D` at clk↑+10 ns, contingent on the full prefix including repeated `01`: **2287** (unchanged baseline RTL `111802Z-test` and GL `111831Z-gl-test`; reset trial same). RAM round-trip, first select to HLT sustained idle, **393** in all four runs. VCD requests `111721Z`/`111730Z` returned non-VCD `tb.fst` copies: not timing evidence. The direct pin timer is in `test/test_programs.py`.

`20261206T112126Z-harden`, 100 ns, GF180 1×1: 54.049% utilisation, 1247 cells, 2907 total instances, mapped 126+24 flops; synthesis area 23554.496 µm². Worst setup/hold +22.440/+0.331 ns (rounded). Magic/router DRC, LVS and antenna zero. Versus baseline: +0.450 utilisation points, +41 cells; no faster program. The improvement is reset recovery margin, not area. Full nine-view generic STA and derived conditional reset gaps (ns):

| Corner | Setup | Hold | Flash abort→flash | RAM abort→flash |
|---|---:|---:|---:|---:|
| nom_tt_025C_3v30 |27.5335|0.7897|199.07085|199.21090|
| nom_ss_125C_3v00 |22.8810|1.8726|198.10559|198.36175|
| nom_ff_n40C_3v60 |28.4303|0.3323|199.47486|199.56457|
| min_tt_025C_3v30 |27.5456|0.7869|199.08434|199.21202|
| min_ss_125C_3v00 |23.2531|1.8673|198.13360|198.36619|
| min_ff_n40C_3v60 |28.4377|0.3307|199.48251|199.56472|
| max_tt_025C_3v30 |27.5190|0.7929|199.05453|199.21018|
| max_ss_125C_3v00 |22.4396|1.8784|198.07175|198.35759|
| max_ff_n40C_3v60 |28.4213|0.3340|199.46564|199.56482|

All nine show zero setup, hold, max-cap and max-slew violations. Source: harden `reports/57-openroad-stapostpnr/summary.rpt:6–15`. On the run machine, `~/smolcpu-routes.iESPsE95/{reset-final,reset-spi,baseline-final}` preserves the final route inputs and this isolated run's raw reports/manifest outside git. `tools/spi_timing.py` with `--ram-recovery-cycles 2`; netlist hash starts `6686f21e67ed`, min/nom/max SPEFs `e9e205074e9f`/`a57e05db88b8`/`b1692157cc0f`. For each report take `200 + d(flash,min_fall) − d(old_CS,max_rise)` (d = data arrival minus launch edge). No assertion-to-release interval exists when no CS was active. The tighter lower bound improves **98.13854→198.07175 ns** (flash) and **98.24313→198.35759 ns** (RAM). Remaining nominal allowance over 100 ns is at least **98.07175 ns** for adverse external terms; not fitted-device slack. Sampled reset does not qualify a normal read tail on abort.

| Normal SPI budget, across nine views (ns) | `aa4155e` | Reset trial |
|---|---:|---:|
| Gate setup / hold |41.17494 / 51.55837|41.37175 / 51.51197|
| SCK high; low |49.23814–50.04837; 49.95163–50.76186|49.24942–50.04904; 49.95096–50.75058|
| MOSI min / max external skew |−49.12433 / 31.80664|−49.13373 / 30.84446|
| MISO min / max round trip, flash |−50.78645 / 41.76876|−50.80317 / 41.77787|
| MISO min / max round trip, RAM |−50.58421 / 42.20724|−50.76299 / 42.27426|
| Select setup flash / RAM |44.60743 / 44.60681|44.34077 / 44.47230|
| RAM last rise / fall to release |151.42323 / 101.51075|151.45484 / 101.54157|
| Flash last fall to release |101.53753|101.61594|
| RAM maximum active CS-low |4101.75632|4101.76141|
| Normal recovery flash→RAM / RAM→flash |198.13909 / 198.24313|197.95275 / 198.35759|

Warning disposition (`112126Z-harden/run.json`, cited step logs and `reports/warning.log`): GPR lowered to intended registers; generic PNR and signoff SDC (not the board SPI constraints); repeated PVT libraries across RC loads; DEF ignores supply bterms, resizer floating nets named VGND/VPWR; CTS skips one-sink sck_n/net108 and zero-internal-sink SCK. Via1–4 enclosure without CUTCLASS skipped by router. Optional wire-length threshold unset, voltage-source locations unspecified (no full-chip IR-drop claim). Eight unused input paths have no antenna gate info (ena and seven unused uio inputs); final antenna count zero. Local KLayout DRC/XOR disabled. Isolated probe deliberately removes the MISO delay after measuring; never a passing external constraint. CI precheck/viewer need the actual promoted SHA. Board identity, ramp, pad/board skew, MISO first/last-bit and host ownership stay open under #16.
