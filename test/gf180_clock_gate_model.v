// SPDX-License-Identifier: Apache-2.0
// Zero-delay RTL stand-in for the GF180 7-track negative-edge clock gate.
// GATES=yes uses the PDK model instead. This model has no timing checks.
`default_nettype none

module gf180mcu_fd_sc_mcu7t5v0__icgtn_1 (
    input  wire TE,
    input  wire E,
    input  wire CLKN,
    output wire Q
);
  reg enable_latched;
  always @* begin
    if (CLKN)
      enable_latched = E | TE;
  end
  assign Q = CLKN | ~enable_latched;
endmodule

`default_nettype wire
