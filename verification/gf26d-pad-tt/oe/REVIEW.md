# Independent review — OE measurement fixture for #13

Base `42d69c9bcd327a16b1e3734e601971fd36940c9b`, reviewer run `20261206-092219-057`. Reports below are verbatim, **before** the fixes. For the line citations in the reports, the original method and captures are preserved in [`review-baseline/`](review-baseline/). Use [`README.md`](README.md) and [`recorded/`](recorded/) for the current method and captures.

## Spec

**All four captures support the OE measurements in `oe/RESULTS.md`.** One reporting defect affects reruns with a missing crossing, not the recorded values. Base: `42d69c9`; `oe/` refers to `verification/gf26d-pad-tt/oe/`.

- **OK — contract.** All four expanded decks match the template: TT, 25 °C, 3.30 V, IE=1, separate A-low/pull-up and A-high/pull-down runs, 1 kΩ bias, 10 pF PAD, 0.1 pF Y, and both OE edges. `oe/run.sh:44–51` hashes the contract before starting the transients; the retained hash matches.
- **OK — measurements.** Independent interpolation of all 108,080 samples reproduced every results-table entry. At 5 ps, low/high enable took **1.925537/2.477284 ns**. Sustained entry into ±0.33 mA took **12.605117/12.928975 ns** after OE↓, with PAD at **1.893687/1.421627 V**. PAD crossed 1.65 V **2.086/1.941 ns earlier**, while terminal-current magnitude was still 0.3845 mA. Neither current left the band through 180 ns.
- **OK — verification and retention.** Both charge-balance windows passed in every capture; the largest delay discrepancy against ngspice was under 0.005 ps. Both checksum manifests passed, all four JSON results reproduced byte-for-byte, and 3/3 checker tests passed. Each log retains both IKK warnings.
- **Violation — missing-result reporting.** `oe/README.md:10,17` says “if the crossing is not resolved, report it as missing” and promises JSON per invocation. `oe/measure.py:33–41,115` raises before emitting JSON; `oe/run.sh:3,53` consequently leaves an empty `measured.json` and stops the remaining cases. A complete trace without a resolved release needs a retained `missing` status and reason, not a numeric delay.
- **OK — production scope.** Pin labels and directions (`uio_oe=0xFB`, MISO bit 2), 10 MHz run clock, 100 ns target and 1×1 tile are unchanged. No production timing allowance or safe second-driver time is claimed; #13 remains open.
- **Flow evidence.** `tt_status`: info, spec, RTL, RTL-test, harden, GL-test and docs passed; RTL and GL each passed 26/26. Precheck and viewer have not started; submit is not ready. `20261206T075634Z-lint` reported zero Verilator errors/warnings. These are CPU results, not pad timing evidence.
- **Not repeated — archive extraction or fresh simulation.** The read-only guard blocked archive inspection. Model identity was checked against retained provenance; `oe/README.md:20` gives the pinned rerun command.

**Spec: 1 finding — unresolved release is not retained as a result. No numerical findings in the four captures.**

## Hardware

**All four saved captures reproduce the reported enable and release measurements.** Two checker issues do not affect those captures. Base: `42d69c9`; `oe/` below is `verification/gf26d-pad-tt/oe/`.

- **Fixture and runner — OK.** Both cached archives and all four member hashes match the parent fixture. `oe/handoff.cir.in:2–23` matches the packaged `bi_24t` pin order and four supply rails. `oe/run.sh:35–53` runs A=0 and A=1 separately at each timestep, with IE high, CS/SL/PU/PD low, and the pinned ngspice image.
- **Probe and capacitance — OK.** `Vsense cellpad pad 0` measures positive current **out of the cell**. The opposing 1 kΩ pull and 10 pF capacitor are on its external side; the 0.1 pF load is at Y. Receiver plateaus are correct. All eight transition charge balances satisfy the 0.33 pC tolerance.
- **Endpoints — OK.** Independent interpolation from the 5 ps samples gives:

| A | Settled current | OE↑ → PAD 1.65 V | OE↓ → PAD 1.65 V return | OE↓ → sustained \|I\| < 0.33 mA |
|---|---:|---:|---:|---:|
| Low | −3.2604 mA | 1.925537 ns | 10.519431 ns | 12.605117 ns |
| High | +3.2399 mA | 2.477284 ns | 10.987951 ns | 12.928975 ns |

At voltage return, current magnitude was still 0.3845 mA in both cases. No capture exited the band after final entry through 180 ns. Halving the timestep shifted release by at most 1.528 ps. Both checksum manifests, all four measured JSONs and all three unit tests checked out.

- **Warnings and limits — OK.** Each `oe/recorded/*/ngspice.log:10–11` reports two IKK model-effect warnings, with no instance or quantified impact. The report correctly treats release as a **load-specific terminal-current measurement**, not proof of high impedance or a safe second-driver delay.
- **Judgement call — capture selection:** `oe/measure.py:47–48` prefers `wave.txt` even when the manifest-verified `wave.txt.gz` exists. An in-memory plain-file copy shifted reported settled current by 5 µA and passed. Reject ambiguous inputs or select the hashed capture explicitly.
- **Judgement call — reversal cross-check:** `oe/handoff.cir.in:30–32` interpolates sampled current *magnitude*; `oe/measure.py:35–38,103–105` interpolates signed current. For a 5 ps interval from +0.660 to −0.165 mA, these give 3.33 versus 2.00 ps, falsely failing the 0.1 ps comparison. Compare the same signed threshold. None of the four recorded final brackets straddles zero.
- **Production checks — not re-reviewed:** no RTL, pin, clock, constraint or layout change; synthesis, reset, latches, CDC, widths and digital drivers are outside this fixture. Verilator `075634Z`: zero lint warnings/errors. `tt_status`: RTL/GL 26 tests each passed; generic harden `075640Z` passed at 53.599% utilisation, 1,206 cells, +21.952/+0.330 ns setup/hold. Existing warning dispositions: `docs/spi-timing/results.md:116–130`. Precheck/viewer not started.

**Hardware: 0 violations, 2 judgement calls. Worst: an unhashed waveform can silently shadow the verified capture.**

Reviewer token use (Spec / Hardware): 74k / 53k input, 192k / 261k cached, 18k / 20k output.

## Implementer follow-up (not part of the reviewers' reports)

Accepted all three findings. A complete but unresolved endpoint now gets a JSON `missing` reason and `null` value. The runner continues the other cases and exits nonzero for incomplete results. The checker opens only the archived gzip. The deck now measures the positive and/or negative **signed-current** crossings as applicable; Python compares the final entry with the matching signed crossing. No changes to stimulus, bias, threshold, PDK, or device circuit.

All six synthetic tests passed, including a complete, charge-consistent trace that enables but does not release (valid enable retained, release and return missing, nonzero exit despite a plain-file decoy), a too-short observation, and a signed reversal of each polarity. Substituting resistor current for cell current in memory also failed the charge-balance check for both reviewed 5 ps traces. The four final ngspice simulations were run afresh; `cmp` found every compressed waveform **byte-identical** to its reviewed counterpart. Both final manifests verified, the new JSONs reproduced byte-for-byte, all prior reported numbers were unchanged, and the same two IKK warnings appeared in every final log. Neither review nor rerun establishes a board timing bound.
