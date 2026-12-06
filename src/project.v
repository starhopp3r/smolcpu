/*
 * Copyright (c) 2024 Your Name
 * SPDX-License-Identifier: Apache-2.0
 */

`default_nettype none

module tt_um_starhopp3r_smolcpu (
    input  wire [7:0] ui_in,    // Dedicated inputs
    output wire [7:0] uo_out,   // Dedicated outputs
    input  wire [7:0] uio_in,   // IOs: Input path
    output wire [7:0] uio_out,  // IOs: Output path
    output wire [7:0] uio_oe,   // IOs: Enable path (active high: 0=input, 1=output)
    input  wire       ena,      // always 1 when the design is powered, so you can ignore it
    input  wire       clk,      // clock
    input  wire       rst_n     // reset_n - low to reset
);

  localparam [2:0] BOUNDARY = 3'd0, FETCH = 3'd1, RELEASE = 3'd2,
                   DECODE = 3'd3, EXECUTE = 3'd4, HALTED = 3'd5;
  localparam [1:0] OP_STOP = 2'd0, OP_LDI = 2'd1, OP_OUT = 2'd2;

  reg [2:0] state;
  reg [1:0] operation;
  reg [11:0] word_pc;
  reg [7:0] gpr [0:3];
  reg [7:0] out_port;
  reg [1:0] ui_meta, ui_sync;  // Only the two control bits are used by this slice.

  reg flash_cs_n;
  reg spi_burst;
  reg [5:0] bit_count;
  reg [15:0] instruction;

  // The GF180 gate holds E while clk is low and Q idles high.
  // Invert Q for mode 0: SCK rises on falling clk, and idles low.
  wire sck_n;
  // VDD/VSS/VNW/VPW use the physical flow's standard-cell power hookup.
  /* verilator lint_off PINMISSING */
  gf180mcu_fd_sc_mcu7t5v0__icgtn_1 sck_gate (
      .TE(1'b0), .E(spi_burst), .CLKN(clk), .Q(sck_n)
  );
  /* verilator lint_on PINMISSING */
  wire sck = ~sck_n;
  wire [12:0] flash_byte_address = {word_pc, 1'b0};
  wire [3:0] address_bit = ~bit_count[3:0];
  // MSB first: 03, eleven zero address bits, then the 13-bit byte address.
  wire mosi = spi_burst && ((bit_count == 6'd6) || (bit_count == 6'd7) ||
      ((bit_count >= 6'd19) && (bit_count < 6'd32) && flash_byte_address[address_bit]));

  assign uio_oe  = 8'hFB;
  assign uio_out = {4'hF, sck, 1'b0, mosi, flash_cs_n};
  assign uo_out  = ui_sync[1] ? word_pc[7:0] : out_port;

  // Sample at the nominal SCK rising edge (falling clk). No reset is
  // needed for this buffer: all 16 bits arrive before any decode.
  always @(negedge clk) begin
    if (spi_burst && bit_count[5])
      instruction <= {instruction[14:0], uio_in[2]};
  end

  integer r;
  always @(posedge clk) begin
    if (!rst_n) begin
      state      <= BOUNDARY;
      operation  <= OP_STOP;
      word_pc    <= 12'd0;
      out_port   <= 8'd0;
      for (r = 0; r < 4; r = r + 1)
        gpr[r] <= 8'd0;
      ui_meta    <= 2'b00;
      ui_sync    <= 2'b00;
      flash_cs_n <= 1'b1;
      spi_burst  <= 1'b0;
      bit_count  <= 6'd0;
    end else begin
      ui_meta <= ui_in[7:6];
      ui_sync <= ui_meta;
      case (state)
        BOUNDARY: if (!ui_sync[0]) begin
          flash_cs_n <= 1'b0;
          spi_burst  <= 1'b1;
          bit_count  <= 6'd0;
          state      <= FETCH;
        end
        FETCH: if (bit_count == 6'd47) begin
          spi_burst <= 1'b0;  // Last SCK fall; keep CS low another cycle.
          state <= RELEASE;
        end else begin
          bit_count <= bit_count + 6'd1;
        end
        RELEASE: begin
          flash_cs_n <= 1'b1;
          state <= DECODE;
        end
        DECODE: begin
          if (instruction[15:12] == 4'h1)
            operation <= OP_LDI;
          else if (instruction[15:8] == 8'h63)
            operation <= OP_OUT;
          else  // HLT and operations not yet implemented by this slice.
            operation <= OP_STOP;
          state <= EXECUTE;
        end
        EXECUTE: begin
          case (operation)
            OP_LDI: gpr[instruction[9:8]] <= instruction[7:0];
            OP_OUT: out_port <= gpr[instruction[5:4]];
            default: ;
          endcase
          if (operation == OP_STOP) begin
            state <= HALTED;
          end else begin
            word_pc <= word_pc + 12'd1;
            state <= BOUNDARY;
          end
        end
        HALTED: ;
        default: state <= HALTED;
      endcase
    end
  end

  wire _unused = &{ena, ui_in[5:0], uio_in[7:3], uio_in[1:0], 1'b0};

endmodule
