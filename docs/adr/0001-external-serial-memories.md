# Use external serial memories and generate SPI headers a bit at a time

**As implemented on `main` (`e343844`):** A fresh `MOV`, `LDI` or `OUT` may retire at falling SCK edge 48 and receive one adjacent word without a second header, provided synchronized HALT is low and PC is not `FFF`. The continuation never starts another pair. See the [final workload and timing evidence](../out-pair-trial.md). Earlier decisions follow for context.

**Candidate amendment (2026-12-06):** The approved sequential-read trial bounds a physical flash frame to one or two words. Only a non-wrapping first-word MOV with no synchronized halt initiates the second word. It commits before the continuation, so no speculative word or bus handoff is needed. [Winbond read protocol](../research/performance-flash.md); [measured trade-offs](../paired-fetch.md). The paragraph below describes the original release baseline.

The baseline uses the PMOD flash for instructions and RAM for data rather than spending the single tile's storage budget on either memory. A bit counter selects command and address bits instead of storing a wide transmit header; the cost is a multi-cycle fetch for each word and another serial transaction for a load or store. This trade is conditional on demonstrating that a complete RAM transaction fits the fitted part's chip-select time limit.
