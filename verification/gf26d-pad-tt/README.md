# #13 — TT pad pilot with input enable high

**At this single simulated operating point,** enabling the receiver increased the modeled A→PAD delay by about **0.19 ps rising** and **0.66 ps falling**. The measured effect is small; it is not a bound on IE sensitivity or permission to use the IE=0 Liberty tables for IE=1. This standalone ngspice experiment does not run or modify the CPU, its SDC, the installed PDK, or any TapeLoop stage.

For OE transitions with A held low or high and IE=1, see the separate [current-probed enable/release experiment](oe/RESULTS.md). The A→PAD measurements below keep OE high.

## Fixture

- DUT: two copies of the **packaged schematic** `gf180mcu_ocd_io__bi_24t`, not a behavioral Liberty model or a post-layout RC extraction. TT: both ideal supply domains 3.30 V, both grounds 0 V, `.temp 25` °C. `design.ngspice` sets global/mismatch statistics off. The transistor, resistor, diode and MOS capacitor sections are `typical`, `res_typical`, `diode_typical` and `moscap_typical`.
- OE=1 continuously; CS (receiver mode), SL, PU and PD all 0. IE=0 for the control and IE=1 for the draft wrapper mode. Both A pins share the **same ideal voltage source**. Each output drives a separate **10 pF external** PAD load and its receiver drives **0.1 pF** at Y. These are diagnostic loads, not measured board/net loads. No extra intrinsic pad capacitance is added.
- One 0→3.30→0 V pulse: both A ramps 625 ps end-to-end (**500 ps 10–90%**). Delay = matching PAD crossing time minus A crossing time at **1.65 V**. The checker verifies one crossing of each polarity, both A slews, settled low/high/low PAD and enabled Y, disabled Y low at the same plateaus, a completed transient, and agreement with the four ngspice `meas` values within 0.1 ps. This tolerance checks parsing/interpolation, not physical accuracy.

## Results (2026-12-06)

Delays from linear interpolation of saved voltages, in ns except the signed differences. Digits retained to make the timestep comparison reproducible, not as a statement of silicon precision.

| Max step | A→PAD rise IE=0 | Rise IE=1 | IE=1 − IE=0 (ps) | A→PAD fall IE=0 | Fall IE=1 | IE=1 − IE=0 (ps) |
|---|---:|---:|---:|---:|---:|---:|
| 10 ps | 2.821619 | 2.821812 | +0.193 | 2.985470 | 2.986133 | +0.663 |
| 5 ps | 2.821463 | 2.821656 | +0.193 | 2.985368 | 2.986031 | +0.663 |

Halving the step shifted each absolute delay by at most 0.156 ps. The paired differences retained their sign. At the high plateau the enabled Y follows the driven PAD, while the disabled Y remains low (both loads are present). This is a timestep sensitivity check, not a model-error estimate. Both runs warn twice: `IKK too small - model effect disabled!`; ngspice does not name the instance there. The effect was disabled by the simulator, not suppressed in the deck; its quantitative impact is unknown. There is no pass/fail delay limit for this pilot.

Full sample tables and original ngspice logs are in [`recorded/5p/`](recorded/5p/) and [`recorded/10p/`](recorded/10p/). The gzip files contain whitespace-separated `time` (s), `v(a)`, `v(pad0)`, `v(pad1)`, `v(y0)`, `v(y1)` (V); suffix is IE. To remeasure without Docker, run `python3 verification/gf26d-pad-tt/check.py verification/gf26d-pad-tt/recorded/5p` from the project root.

| Step | Rows | SHA-256 of **uncompressed** `wave.txt` |
|---|---:|---|
| 10 ps | 8020 | `36499361f2ed5c6a6d35b4b9844d7d7ce3281eb4a3fff6521317bd5f3c342cf5` |
| 5 ps | 16020 | `b37b94e6a19dd742b8e5cd3f75b9664bbe3e392969e9b423a72397e3c0fdcf33` |

## Model identity and rerun

Source: [GF26d draft integration `4693cb8`](https://github.com/TinyTapeout/tinytapeout-gf-26d/releases/tag/draft-20261204), **not a final assembly**. The [Ciel release](https://github.com/fossi-foundation/ciel-releases/releases/tag/gf180mcu-1689ac3f2dc763876eaf967227c7dfe831b031ae) supplies both archives. `gf180mcuD/.config/nodeinfo.json` pins OCD IO `6e0e354a78793339a4a004a6d9c08990d0eee3e4` and primitives `4d0b4cef59c7686fac5fd3f4c6fb41d251d1f90c`. See `docs/research/gf26d-draft-pad-arc-audit.md` for the earlier Liberty audit. No model text, dimensions or bin limits were edited. `run.sh` verifies both archive hashes and every selected member before starting ngspice.

| Loaded file (relative to `gf180mcuD/` in the archives) | SHA-256 |
|---|---|
| `libs.tech/ngspice/design.ngspice` | `7e222f050318388f37543a64fbd0be55cc15e4b93f57501a09f7c159c4c9e561` |
| `libs.tech/ngspice/sm141064.spice` (including its nested `.lib` selections) | `69a7ab877344a6d477fdd11440457f64e7ad88a624504a737a161da463de8bc8` |
| `libs.ref/gf180mcu_ocd_io/spice/gf180mcu_ocd_io.spice` (mounted as `pad.spice`) | `b2f09400e286a12bd8741a441320add35636ca78a1c3ac2cb46ece3942894667` |

Simulator: ngspice **42** (`42+ds-3build1`), linux/arm64, existing local `tapeloop-analog:1f3c3f4a2a6e` image ID `sha256:dfda59afc251e67062b87cb62fcdad7f6c312e0d68154ec68af56e204e198e30`. Use Docker, bash, Python 3, `shasum` and a zstd-capable `tar`. Supply `common.tar.zst` and `gf180mcu_ocd_io.tar.zst` from the linked release in one directory. The script does not install anything, pull an image or fall back to a different model or simulator.

```sh
# From the repository root. The audit's cached archives on the original machine:
ARCHIVES=/tmp/gf26d-model-audit.T2BZ49
# Use a NEW directory under a Docker-shared path (e.g. $HOME with Colima).
bash verification/gf26d-pad-tt/run.sh "$ARCHIVES" "$HOME/gf26d-pad-tt-rerun"
```

On a fresh Docker host, the exact local image is a prerequisite, not a public registry tag. To transfer it between compatible hosts, use `docker image save -o tapeloop-analog.tar tapeloop-analog:1f3c3f4a2a6e` on the original host, then `docker image load -i tapeloop-analog.tar` on the other. Compare `docker image inspect --format '{{.Id}} {{.Os}}/{{.Architecture}}' tapeloop-analog:1f3c3f4a2a6e` with the ID and platform above. Without that image the pinned rerun is blocked; the saved-waveform check still works.

The deck uses `wnflag=1` to select device bins by finger width: the 120 µm, two-finger output PMOS is 60 µm/finger (bin maximum 100.01 µm). Without this the simulator reported `could not find a valid modelname`. The compiled pad file declares `.GLOBAL VDD`, `VSS`, `DVDD` and `DVSS`; the fixture drives those exact nets as well as wiring the subcircuit ports. A trial with floating global rails failed to find an operating point and produced zero rows; its printed zero `meas` values are **not** delays. Only the runs with validated waveforms are reported above.

**Limits:** one schematic, one TT point, ideal sources and lumped external capacitors. No OE edge, extracted pad/mux/package/board interconnect, memory input threshold check or end-to-end SPI transfer was simulated. Do not add these delays to production constraints or use them to close #13.
