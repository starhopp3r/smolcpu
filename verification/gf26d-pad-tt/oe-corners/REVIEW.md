## Spec — #13 measurement contract

Full-process review against `3af9c47`, scoped to `verification/gf26d-pad-tt/oe-corners/`. Paths below are relative to that directory.

- **OK — Preflight and blocking.** Rechecked all three archive hashes and four pinned model/member hashes. Both corner preflights reproduced `recorded/preflight.json`, including the draft STA pairings, pad Liberty conditions and rails, and recursive SPICE sections: SS 125 °C, 3.00/2.97 V; FF −40 °C, 3.60/3.63 V. `run.py:145–185` writes preflight before launching a transient and skips blocked corners without fallback.
- **OK — Unchanged TT fixture.** Re-rendered all eight decks from the base commit’s pinned TT template; each matched its recorded deck byte for byte. The matrix keeps A low and high separate, IE high, the opposite 1 kΩ pull, 10 pF PAD and 0.1 pF Y loads, and 500 ps OE slew at both 10 ps and 5 ps maximum steps. See `README.md:14` and `run.py:112–128,186–190`.
- **OK — Endpoints.** `measure.py:28–62,65–115` uses half VDD for OE, half DVDD for PAD, and the final signed entry into ±10% of DVDD/1 kΩ. It requires at least 5 ns in band through the end of capture. All eight saved waves replayed to the exact recorded JSON; the shortest observation was 104.1266 ns. PAD voltage at current release and PAD half-rail return are separate outputs.
- **OK — TT comparisons.** Both capture manifests verified. Recomputed all enable and release deltas from the archived TT JSON for the same A and maximum step; all match `RESULTS.md:5–16`.
- **OK — Evidence and rerun.** All 33 corner manifest entries and four preflight method hashes verified. The raw logs confirm the IKK warnings and the FF gmin fallback described in `RESULTS.md:18`. `README.md:18–26` documents full rerun and measurement-only replay. I did not rerun ngspice or the synthetic test suite.
- **OK — Claim limits.** `README.md:15–16` and `RESULTS.md:22` distinguish terminal current from transistor turn-off and explicitly rule out bus-handoff, MISO timing, and final-shuttle bounds.
- **Not checked — RTL pinout, clock, and Hardware axis.** Outside this verification-only scope. `tt_status` showed current RTL and gate-level tests passing, 26 each, and precheck/viewer not started. The parent lint summary (`.tapeloop/runs/20261206T075634Z-lint/run.json`) reports zero Verilator errors or warnings; neither it nor the project test stages validate the pad measurements.

**Spec: 0 findings; worst: none. Hardware: not reviewed.**

## Spec
Not checked — #13 requested a hardware-only fixture review against `3af9c47`.

## Hardware
Paths below are relative to `verification/gf26d-pad-tt/oe-corners/`.

- **Fixture and model rails — OK.** The sampled SS and FF decks match preflight: 125 °C at 3.00/2.97 V and −40 °C at 3.60/3.63 V (core/I/O). OE and IE use VDD; the opposing pull-up uses DVDD. Both corner selections retain typical 6 V FET models. The README correctly distinguishes this split-rail fixture from the pad Liberty’s equal-rail conditions. `recorded/ss/a0-10p/handoff.cir:3–25`, `recorded/ff/a1-5p/handoff.cir:3–25`, `recorded/preflight.json:15–130`, `README.md:12`.
- **Signed crossing — OK.** The probe is positive from DUT to load. The checker finds the final sustained band entry, interpolates on the signed boundary, and checks the corresponding ngspice measure. PAD’s half-rail return is measured separately. `measure.py:28–62,96–113`; both sampled decks, lines 19–20 and 37–47.
- **Completeness — OK for the recorded report and acceptance logic.** The runner covers both corners, both A levels and both steps, and marks any non-measured case incomplete. The checker rejects truncated or gapped captures and row-count mismatches. The report lists all eight cases; waveforms and the six other decks were not independently checked. `run.py:181–208`, `measure.py:65–94`, `RESULTS.md:5–16`.
- **Warnings — judgement call.** `IKK too small` disabled a model effect in both corners. The report discloses it, but the affected instance and timing impact remain unknown; agreement between timestep runs does not resolve that uncertainty. The reported FF dynamic-gmin failure recovered via true gmin before the transient. `RESULTS.md:18`. Raw logs were outside scope.
- **Other hardware checks — not checked.** `tt_status` reports RTL test, harden and gate-level test passed, but shows no lint result and does not validate this fixture. No simulations were rerun.

**Findings:** Spec 0 (not reviewed); Hardware 1 judgement call, 0 violations. Worst: unknown timing impact of the disabled `IKK` model effect.

Review token use: Spec 38k input + 81k cached, 2.7k output; Hardware 24k input + 49k cached, 1.3k output. An earlier Hardware attempt was cancelled without a report (57k input + 175k cached, 3.6k output).

**Disposition:** Keep the pinned model and report the `IKK` limitation, rather than modifying the model or inferring its timing effect from timestep agreement.
