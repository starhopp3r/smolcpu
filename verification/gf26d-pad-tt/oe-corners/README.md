# #13 — sampled SS and FF output enable and release

The unchanged reference is [`oe/` at `3af9c47`](https://github.com/starhopp3r/smolcpu/tree/3af9c47f17ec5c1f75c0a40e7ca4f14f72d20664/verification/gf26d-pad-tt/oe). This repeats that schematic fixture at the **documented GF26d draft STA pairings**, not the final assembly or a Liberty characterization. The runner verifies the original Ciel archives and model members, reads the draft run's matched core/pad library names, checks the packaged pad Liberty temperature and supply entries, and resolves the selected SPICE sections recursively before starting any transient. A failed input check blocks that corner; there is no fallback.

## Predeclared conditions and endpoints

| Sample | Temperature | Core / I/O (V) | OE 50% (V) | PAD 50% (V) | Release band (mA) | SPICE sections |
|---|---:|---:|---:|---:|---:|---|
| SS | 125 °C | 3.00 / 2.97 | 1.500 | 1.485 | ±0.297 | `ss res_ss diode_ss moscap_ss` |
| FF | −40 °C | 3.60 / 3.63 | 1.800 | 1.815 | ±0.363 | `ff res_ff diode_ff moscap_ff` |

The two rails in each row come from separate draft views: the standard-cell library supplies the core point and the OCD pad library supplies the I/O point. The pad Liberty **itself** lists both `VDD` and `DVDD` at its I/O voltage; it does not characterize the split-rail fixture used here. The schematic uses `VDD` for the core-side controls/receiver output and `DVDD` for the pad side. The stock `ss` and `ff` SPICE sections change the 3.3 V FETs but both load the same typical 6 V FET sections (including devices in the pad signal path); no independent slow/fast 6 V model is substituted. These are samples of the shipped model selections, not extremes of every device.

- Separate constant A=0 and A=VDD runs, with IE=VDD throughout, fast CMOS mode and internal pulls off. OE swings to VDD (625 ps full ramp, 500 ps 10–90%). The opposing 1 kΩ pull uses DVDD for pull-up and ground for pull-down. External loads remain 10 pF at PAD and 0.1 pF at Y. Capture to 180 ns at maximum steps of 10 ps and 5 ps.
- Enable is OE↑ at half VDD to PAD crossing half DVDD toward A. Release is OE↓ at half VDD to the final signed entry into ±10% of DVDD / 1 kΩ. Require every subsequent sample strictly inside the band through 180 ns and at least 5 ns after entry. The zero-volt probe measures net pad terminal current, positive when sourcing, including the cell's displacement current. Interpolate the signed boundary and report PAD voltage there. Measure PAD's return through half DVDD separately; it includes the external RC response.
- Use the TT sanity checks, scaled by the applicable rail: one valid OE pulse, constant A and bias, off/on/off pad and receiver plateaus, current sign and settled resistor current, capacitor charge balance for both transitions. Compare the waveform endpoints with ngspice measures. An unresolved endpoint is missing, not zero. Compare each sample with the same A and max step in the archived TT run; no timing limit is assigned.

## Reproduce

From the project root, use the two [pinned Ciel archives and local ngspice 42 image](../README.md#model-identity-and-rerun) plus [`GDS.zip` from the GF26d draft](https://github.com/TinyTapeout/tinytapeout-gf-26d/releases/download/draft-20261204/GDS.zip), all three archives in one directory. Use a **new** Docker-shared output path. No download, install or installed PDK access takes place during the run.

```sh
python3 -B verification/gf26d-pad-tt/oe-corners/run.py /tmp/gf26d-model-audit.T2BZ49 "$HOME/gf26d-oe-corners-rerun"
```

The output saves the preflight record before simulation, original simulator logs, expanded decks, measurement JSON and full gzip waveforms (time in seconds, OE/A/bias/PAD in volts, signed terminal current in amperes, Y in volts), plus hashes. For measurement-only replay with no Docker, run `python3 -B verification/gf26d-pad-tt/oe-corners/measure.py <capture-dir> <A:0|1> <step-ps:10|5> <core-V> <io-V>`. Check hashes from inside `recorded/` with `shasum -a 256 -c SHA256SUMS`.
