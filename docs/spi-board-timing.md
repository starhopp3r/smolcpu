# SPI board-mode timing plan (100 ns)

This is a constraint derivation, not the implementation SDC or a board timing pass. For `main` at `e343844`, check both single-word (48-pulse) and paired (64-pulse) reads. A fresh MOV, LDI or OUT can start the pair; check the uninterrupted word boundary with no extra header and the flash→flash and RAM→flash recovery gaps after reset abort. Use the [isolated SPI budgets for this route](out-pair-trial.md#isolated-spi-budgets); [the #13 analysis](spi-timing/results.md) describes an earlier route. The 100 ns #7 harden used generic 20 ns input and output delays against `clk`. The fixed board rate is 10 MHz. Device bounds below are from [research F9.1 and F12.1](research.md#f9-1) and its final min-delay clarification. The fitted hardware and interconnect bounds remain open in [#16](https://github.com/starhopp3r/smolcpu/issues/16).

## Related clocks and I/O delays

Create CPU `clk` at 100 ns with a 50 ns falling edge. Define the forwarded SCK on `uio_out[3]` as a related generated clock with source `clk` and edges `{2 3 4}` (CPU falling → SCK rising, CPU rising → SCK falling). Verify OpenSTA propagates both edges through `icgtn_1`, the inverter and the route. The generated clock describes the phase *during* a burst; it does not prove burst entry/exit or pulse widths. Include the clock gate enable setup/hold checks.

Let `D_sck`, `D_mosi`, `D_cs` and `D_miso` be delay intervals outside the routed macro, from its ports to the fitted memory (MISO in the reverse direction). Include mux/pad/package/board as applicable. Take min/max separately for each qualified device, direction and relevant transition. Do not add routed SCK insertion time again if it is already propagated to the generated-clock port.

| Constraint | Reference edge | Min | Max |
|---|---|---|---|
| `set_input_delay` on `uio_in[2]` | SCK fall (`-clock_fall`) | `D_sck,min + t_data_hold,min + D_miso,min` | `D_sck,max + t_valid,max + D_miso,max` |
| `set_output_delay` on `uio_out[1]` | SCK rise | `D_mosi,min − D_sck,max − t_hold` | `D_mosi,max − D_sck,min + t_setup` |

For successive in-frame MISO data bits, use 1.5 ns minimum hold for the researched flash and candidate standard-grade RAM; maximum data-valid time is 6.0 ns (flash) or 5.5 ns (RAM). With all external delay terms temporarily set to **zero for illustration only**, the min/max input pairs are `+1.5/+6.0 ns` and `+1.5/+5.5 ns`. With the shared 2 ns setup/2 ns hold target, the illustrative MOSI pair is `−2/+2 ns`. These values are not safe board constraints without the outside delays. Check first-valid and deselect/high-Z separately; output-disable time is not a MISO hold parameter. #7 exercises flash only.

For CS, check at each device that earliest first SCK rise minus latest CS assertion meets select setup; earliest CS deassertion minus latest relevant SCK edge meets the select/read-tail minimum; earliest next assertion minus latest deassertion meets recovery. Apply `D_cs` and `D_sck` in those checks. Also enforce the project recovery and RAM's maximum CS-low interval. The approved #13 schedule adds an idle CPU cycle after RAM release, making RAM→flash nominal deselection 200 ns rather than 100 ns; the device-level minimum remains 100 ns. The active RAM frame and SCK rate do not change. Reset abort is not normal completion. Keep non-SPI paths independently constrained and inspect missing paths, both half-cycle paths, clock routing/load, first/last and minimum high/low pulses, and board/pad slew at the verified load. Do not mark an unconstrained path as passing.
