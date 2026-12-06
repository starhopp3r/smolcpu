# Use a 100 ns implementation target for the fixed 10 MHz board clock

The original 20 ns target characterized the #7 first-program slice. The routed run `20261206T031613Z-harden` completed, but missed setup at the slow corners (worst −1.3804 ns). For its reported worst half-cycle path, a fixed-layout extrapolation is 20 ns + 2 × 1.3804 ns ≈ 22.76 ns (about 44 MHz). This is not a measured maximum clock or permission to run the memories at that rate.

Set `CLOCK_PERIOD` to 100 ns. Keep `clock_hz: 10000000`, the pinout and the wire protocol unchanged. Check setup and hold across all required corners. The flow's generic I/O delays are only a baseline: board sign-off still needs related SPI clocks, device-specific min/max delays, a verified pad/board timing and load budget, and checks for gated SCK pulse width, slew and capacitance.
