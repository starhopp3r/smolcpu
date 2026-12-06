# #13 — output enable and release with the receiver enabled

## Measurement contract (set before simulation)

Use the [data pilot's pinned schematic, primitive models and ngspice image](../README.md). TT, 25 °C, ideal VDD=DVDD=3.30 V, IE=1, CMOS/fast, internal pulls off. This is a **diagnostic load and current criterion**, not a proposed board pull resistor or a device specification.

- Run A=0 and A=3.30 V in **separate** processes. Each has 10 pF external PAD load and 0.1 pF at Y. Add a **1 kΩ resistor to the rail opposite A**: pull up for a low drive, down for a high drive. It sets the off-state voltage and provides a measurable settled on-state current. Start in DC equilibrium with OE low; raise OE at 20 ns, keep it high for 40 ns after the ramp, then lower it. Both full ramps are 625 ps (500 ps, 10–90%). Stop at 180 ns.
- Sense current with a **0 V source in series between the cell PAD and the external network**. `i(vsense)` is positive out of the cell (sourcing), negative into it (sinking). It is the net cell terminal current, not total supply current, resistor current, or just the current of an individual output transistor. It includes displacement current in the cell; external capacitor discharge through the resistor does not itself pass through this probe.
- **Enable:** OE rising through 1.65 V → PAD crossing 1.65 V toward A. Check that the pad actually sources/sinks steady current of the correct sign against the bias.
- **Release:** OE falling through 1.65 V → final entry of `i(vsense)` into the ±0.33 mA band (10% of 3.30 V / 1 kΩ), with no subsequent exit through the end of the capture. Interpolate the signed crossing; count neither a brief dip nor a zero crossing during a current reversal as sustained release. Require at least 5 ns of observation after entry; if the crossing is not resolved, report it as missing. This marks low **terminal** current for this load, not the intrinsic instant a transistor turns off or proof of infinite impedance.
- Independently report PAD voltage at that current crossing and OE↓ → PAD returning through 1.65 V under the pull. The latter includes RC decay and **is not the release endpoint**. Sanity checks: A/bias constant, one pulse, correct OE slew, off/loaded-on/off PAD and receiver plateaus, signed current consistent with the resistor at the settled on-state. Do not accept a partial transient.
- Cross-check the sense branch during **both transitions**, not just on the plateaus: the time integral of `i(vsense) − (Vpad − Vbias)/1kΩ` must equal the change in charge on the external 10 pF capacitor (10→55 ns and 55→178 ns, to within 1% of a full-swing 33 pC). This is a fixture consistency check, not a high-impedance specification.
- Repeat at maximum timesteps of 10 ps and 5 ps and compare, without treating the difference as physical accuracy. Save all samples, logs (including warnings) and measurement results. No timing pass/fail budget is assigned to these numbers.

## Reproduce

From the project root, with the [original archive and image prerequisites](../README.md#model-identity-and-rerun). The output path must be new and shared with Docker. The runner uses no network, installs nothing, checks the same archive, member and simulator pins as the data pilot, and does not write to the PDK. It saves the expanded input deck, raw simulator log, compressed waveform (if produced) and result JSON for each case. The checker opens the `.gz` capture only. ngspice interpolates signed current at each applicable band edge; the checker compares the edge at the final entry. An unresolved endpoint on a valid complete trace is `null` with a `missing` reason, not zero. An invalid capture is not a measurement. The other cases still run; any missing/invalid case makes the overall exit nonzero after the manifest is saved.

```sh
bash verification/gf26d-pad-tt/oe/run.sh /tmp/gf26d-model-audit.T2BZ49 "$HOME/gf26d-oe-tt-rerun"
```

To check the [recorded results](RESULTS.md) without Docker:

```sh
cd verification/gf26d-pad-tt/oe
(cd recorded && shasum -a 256 -c SHA256SUMS)
shasum -a 256 -c recorded/METHOD.sha256
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_measure
for a in 0 1; do for ps in 10 5; do
    python3 measure.py "recorded/a$a-${ps}p" "$a" "$ps"
done; done
```

Wave columns: seconds; OE, A, bias and PAD in volts; signed `i(vsense)` in amperes; receiver Y in volts (names in the header). Each sample is saved, not decimated. No CPU, mux, second bus owner, package or board is in this circuit.
