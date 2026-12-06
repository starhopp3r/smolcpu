# Use external serial memories and generate SPI headers a bit at a time

The baseline uses the PMOD flash for instructions and RAM for data rather than spending the single tile's storage budget on either memory. A bit counter selects command and address bits instead of storing a wide transmit header; the cost is a multi-cycle fetch for each word and another serial transaction for a load or store. This trade is conditional on demonstrating that a complete RAM transaction fits the fitted part's chip-select time limit.
