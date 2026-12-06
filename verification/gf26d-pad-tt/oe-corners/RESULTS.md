# #13 — draft `bi_24t` OE, SS and FF, IE=1

Both corners verified before simulation; all eight captures measured. See the [preflight record](recorded/preflight.json) for exact draft STA library reads, packaged Liberty values, model sections and their nested dependencies, hashes and simulator identity. The split-rail settings were SS 125 °C, VDD/DVDD 3.00/2.97 V, and FF −40 °C, 3.60/3.63 V. The shipped corner selections share typical 6 V transistor sections; these are not all-device worst or best cases. See the [predeclared method and rerun command](README.md).

| Corner | A | Max step (ps) | Enable (ns) | Δ vs TT (ns) | Current release (ns) | Δ vs TT (ns) | PAD at release (V) | PAD return (ns) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| SS | Low | 10 | 3.487841 | +1.562167 | 14.375065 | +1.771476 | 1.758744 | 11.679518 |
| SS | Low | 5 | 3.487765 | +1.562228 | 14.375085 | +1.769969 | 1.758756 | 11.679408 |
| SS | High | 10 | 4.530766 | +2.053328 | 14.935880 | +2.006971 | 1.227856 | 12.426493 |
| SS | High | 5 | 4.530672 | +2.053387 | 14.935766 | +2.006791 | 1.227855 | 12.426374 |
| FF | Low | 10 | 1.220031 | −0.705644 | 11.432631 | −1.170958 | 2.014338 | 9.933371 |
| FF | Low | 5 | 1.219856 | −0.705681 | 11.426444 | −1.178673 | 2.013565 | 9.933354 |
| FF | High | 10 | 1.548606 | −0.928832 | 11.618817 | −1.310092 | 1.629654 | 10.232371 |
| FF | High | 5 | 1.548392 | −0.928893 | 11.618506 | −1.310469 | 1.629686 | 10.232310 |

Deltas compare with the [unchanged archived TT result](../oe/RESULTS.md) for the same A and maximum step. Delays are relative to the corresponding 50% OE edge. On every trace, PAD returned through half DVDD **1.386–2.696 ns before** the terminal current made its final entry into the band. Terminal current stayed inside for at least **104.12 ns** through the end of each capture. The charge and steady-state checks passed, and all interpolated delays agree with the ngspice measures within 0.1 ps. Halving the maximum step shifted enable by at most 0.215 ps, current release by 6.188 ps (FF, A low), and the PAD return by 0.120 ps. These differences describe numerical sensitivity, not physical precision.

**Warnings.** Each SS log (lines 10–11) and FF log (lines 14–15) contains `IKK too small - model effect disabled!` twice, as at TT. Ngspice disabled the model effect; those lines identify neither a specific instance nor the timing impact. Each FF log also shows dynamic gmin stepping failed (line 3), but true gmin stepping completed (lines 4–5), and the subsequent transient passed the complete-waveform checks. No model or solver changes were made to suppress either warning. No transient error appears in the eight accepted logs.

**Evidence.** [SS captures](recorded/ss/), [FF captures](recorded/ff/), [output checksums](recorded/SHA256SUMS). Each capture includes its deck, signed current and voltage samples, raw log and measurement JSON. Both the TT and corner capture manifests verified. Seven synthetic measurement tests passed, covering sign reversal, rebounds, a changed band, short observation, and unresolved endpoints.

These are **sampled pad delays for this fixture**. The current criterion measures net terminal current including displacement current, not an intrinsic output-transistor turn-off. No second driver, real board, extracted mux/package/board interconnect, or flash/RAM is in the simulation. The values are not a safe bus-handoff time, a flash/RAM MISO timing bound, or final-shuttle sign-off.
