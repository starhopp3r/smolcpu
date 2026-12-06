# Independent review of the verification-only change

Review at base `9601d362b856fe2f06ddc24944e08d595e5084bf`, before the follow-up changes noted below. These are reviews of a pilot, not additional timing measurements.

## Spec
- **OK — paired comparison:** `verification/gf26d-pad-tt/paired.cir:2–34` holds OE=1 at TT, 25 °C, 3.30 V with identical stimulus and loads. Both archived waveforms reproduce **IE=1 minus IE=0: +0.193 ps rising, +0.663 ps falling** at both 5 ps and 10 ps steps; hashes and ngspice measurements agree.
- **Provenance OK; two judgement calls:** Both draft Ciel archives and all four member hashes match. `verification/gf26d-pad-tt/run.sh:7–8` requires a local simulator image without a documented clean-host acquisition recipe; container inspection was guard-blocked. `verification/gf26d-pad-tt/check.py:44` checks enabled Y but not disabled Y: the recorded control stays low, but accidentally enabling both receivers would pass.
- **OK — scope:** `docs/spi-timing/results.md:41` excludes the pilot from routed budgets. RTL, pins, 10 MHz clock, 100 ns target, 1×1 tile, constraints and CPU tests are unchanged from `9601d36`. Pilot uncommitted; #13 open. `tt_status`: RTL/GL 26/26 each, harden passed, precheck/viewer not started; lint `075634Z` recorded zero warnings/errors.
**Spec: 0 violations, 2 judgement calls; worst is fresh-host reproducibility of the pinned simulator.**

## Hardware
- **Fixture OK:** `verification/gf26d-pad-tt/paired.cir:2–25` matches the packaged `bi_24t` pin order and four global rails. OE=1; only IE differs. Both pads use the pinned typical models, 3.30 V, 25 °C, the same A pulse, and separate 10 pF PAD / 0.1 pF Y loads.
- **Captures and limits OK:** Both waveform hashes and row counts match. Independent 1.65 V crossings reproduce IE=1 minus IE=0: **+0.193 ps rise, +0.663 ps fall** at both timesteps. Each log reports two IKK warnings of unknown impact. `docs/spi-timing/results.md:41` correctly excludes the pilot from routed budgets; it establishes no OE, corner or board bound.
- **Judgement call — `verification/gf26d-pad-tt/check.py:44`:** The checker tests enabled Y1 but not disabled Y0. Assert Y0 stays low while PAD0 is high so an accidentally enabled reference cannot pass. Y0 is low in both saved captures.
- **Production not re-reviewed:** No RTL/config change since `9601d362`. Verilator `075634Z` reports zero errors/warnings; `tt_status` shows RTL/GL 26/26 and the generic harden passed. Existing harden warnings are accounted for at `docs/spi-timing/results.md:116–130`.

**Hardware: 0 violations, 1 judgement call — the IE=0 control is not automatically verified.**

Reviewer token use (Spec / Hardware): 74k / 69k input, 266k / 274k cached, 6.8k / 6.9k output.

**Implementer follow-up:** Added an IE=0 low-level check at the low/high/low plateaus. Mirroring Y1 onto Y0 in a throwaway copy was accepted before the fix and rejected afterward. Both original saved captures pass the stronger checker. The README now documents transferring the exact image and checking its ID on a compatible host; without it there is no pinned rerun. Neither change affects the circuit or the measured waveforms.
