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

  localparam [2:0] BOUNDARY = 3'd0, TRANSFER = 3'd1, RELEASE = 3'd2,
                   DECODE = 3'd3, EXECUTE = 3'd4, HALTED = 3'd5,
                   BUS_RECOVERY = 3'd6;
  localparam [4:0] OP_STOP = 5'd0, OP_LDI = 5'd1, OP_OUT = 5'd2,
                   OP_ADD = 5'd3, OP_SUB = 5'd4, OP_CMP = 5'd5,
                   OP_ADDI = 5'd6, OP_CMPI = 5'd7, OP_JMP = 5'd8,
                   OP_JZ = 5'd9, OP_JNZ = 5'd10, OP_JC = 5'd11, OP_JNC = 5'd12,
                   OP_LD = 5'd13, OP_ST = 5'd14, OP_AND = 5'd15,
                   OP_OR = 5'd16, OP_XOR = 5'd17, OP_MOV = 5'd18, OP_SHR = 5'd19,
                   OP_IN = 5'd20;

  reg [2:0] state;
  reg [4:0] operation;
  reg [11:0] word_pc;
  reg [7:0] gpr [0:3];
  reg zero_flag, carry_flag;
  reg [7:0] out_port;
  // Each asynchronous UI bit has two stages; this is not atomic bus capture.
  reg [7:0] ui_meta, ui_sync;

  reg flash_cs_n, ram_cs_n;
  reg spi_burst;
  reg [5:0] bit_count;
  reg [15:0] instruction;
  reg [7:0] ram_rx;
  // Latch the one-hot write destination in DECODE, including across a RAM read.
  // Register-register and register-indirect forms use the low-byte Rd field.
  wire low_rd = (instruction[15:12] == 4'h0) || (instruction[15:12] == 4'h6);
  wire [1:0] decode_rd = low_rd ? instruction[5:4] : instruction[9:8];
  wire fresh_mov = (instruction[15:8] == 8'h05);
  wire fresh_ldi = (instruction[15:12] == 4'h1);
  wire fresh_out = (instruction[15:8] == 8'h63);
  reg [3:0] rd_select;
  // Keep instruction and register-select muxes off the MOSI output path.
  reg [7:0] data_address, store_byte;
  wire ram_indirect = (instruction[15:13] == 3'b011);
  wire [1:0] ram_dest = ram_indirect ? instruction[5:4] : instruction[9:8];

  wire immediate = (operation == OP_ADDI) || (operation == OP_CMPI);
  wire subtract = (operation == OP_SUB) || (operation == OP_CMP) || (operation == OP_CMPI);
  wire [1:0] dest = immediate ? instruction[9:8] : instruction[5:4];
  wire [7:0] left = gpr[dest];
  wire [7:0] right = immediate ? instruction[7:0] : gpr[instruction[1:0]];
  // A + ~B + 1 gives C=1 for no borrow, including equality.
  wire [8:0] arithmetic = {1'b0, left} + {1'b0, right ^ {8{subtract}}} + {8'd0, subtract};
  reg [7:0] register_result;
  always @* begin
    case (operation)
      OP_AND: register_result = left & right;
      OP_OR:  register_result = left | right;
      OP_XOR: register_result = left ^ right;
      OP_MOV: register_result = right;
      OP_SHR: register_result = {1'b0, left[7:1]};
      OP_IN:  register_result = ui_sync;
      default: register_result = 8'd0;
    endcase
  end
  wire take_branch = (operation == OP_JMP) ||
                     ((operation == OP_JZ)  &&  zero_flag) ||
                     ((operation == OP_JNZ) && !zero_flag) ||
                     ((operation == OP_JC)  &&  carry_flag) ||
                     ((operation == OP_JNC) && !carry_flag);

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
  wire ram_write = !ram_cs_n && (operation == OP_ST);
  // Index the command and address; serialize the captured store byte MSB first.
  wire mosi = spi_burst && ((bit_count == 6'd6) ||
      ((bit_count == 6'd7) && !ram_write) ||
      (!flash_cs_n && (bit_count >= 6'd19) && (bit_count < 6'd32) &&
       flash_byte_address[address_bit]) ||
      (!ram_cs_n && (bit_count >= 6'd24) && (bit_count < 6'd32) &&
       data_address[address_bit[2:0]]) ||
      (ram_write && bit_count[5] && store_byte[7]));

  assign uio_oe  = 8'hFB;
  assign uio_out = {1'b1, ram_cs_n, 2'b11, sck, 1'b0, mosi, flash_cs_n};
  assign uo_out  = ui_sync[7] ? word_pc[7:0] : out_port;

  // Sample at the nominal SCK rising edge (falling clk). A complete
  // transfer overwrites its receive buffer before decode or writeback.
  always @(negedge clk) begin
    if (spi_burst && bit_count[5]) begin
      if (!flash_cs_n)
        instruction <= {instruction[14:0], uio_in[2]};
      else if (!ram_cs_n && !ram_write)
        ram_rx <= {ram_rx[6:0], uio_in[2]};
    end
  end

  // No hold mux is needed: a RAM frame doesn't shift instruction or write
  // a GPR until RELEASE. At launch and at every address bit this samples
  // the same pre-writeback byte, including for LD Rd,[Rd].
  always @(posedge clk)
    data_address <= ram_indirect ? gpr[instruction[1:0]] : instruction[7:0];

  integer r;
  always @(posedge clk) begin
    if (!rst_n) begin
      state      <= BUS_RECOVERY; // Unconditional, including cold and idle reset.
      operation  <= OP_STOP;
      rd_select  <= 4'b0000;
      word_pc    <= 12'd0;
      zero_flag  <= 1'b0;
      carry_flag <= 1'b0;
      out_port   <= 8'd0;
      for (r = 0; r < 4; r = r + 1)
        gpr[r] <= 8'd0;
      ui_meta    <= 8'd0;
      ui_sync    <= 8'd0;
      flash_cs_n <= 1'b1;
      ram_cs_n   <= 1'b1;
      spi_burst  <= 1'b0;
      bit_count  <= 6'd0;
    end else begin
      ui_meta <= ui_in;
      ui_sync <= ui_meta;
      case (state)
        BOUNDARY: if (!ui_sync[6]) begin
          flash_cs_n <= 1'b0;
          spi_burst  <= 1'b1;
          bit_count  <= 6'd0;
          state      <= TRANSFER;
        end
        // A fresh MOV, LDI or OUT can retire on the trailing fall of bit 48.
        // The next 16 clocks read the adjacent word in this same frame.
        // Never speculate over a control decision or wrap; no third word.
        TRANSFER: if (ram_cs_n && bit_count == 6'd47 &&
                      (fresh_mov || fresh_ldi || fresh_out) && !ui_sync[6] && !(&word_pc)) begin
          if (fresh_out)
            out_port <= gpr[instruction[5:4]];
          else
            for (r = 0; r < 4; r = r + 1)
              if (decode_rd == r[1:0])
                gpr[r] <= fresh_ldi ? instruction[7:0] : gpr[instruction[1:0]];
          word_pc <= word_pc + 12'd1;
          bit_count <= 6'd48;
        end else if (ram_cs_n ? (bit_count == 6'd47 || bit_count == 6'd63) : bit_count == 6'd39) begin
          spi_burst <= 1'b0;  // Last SCK fall; keep CS low another cycle.
          state <= RELEASE;
        end else begin
          // Counts 32..38: advance on SCK's fall, after sampling the MSB.
          // At count 39 the final bit has been sampled; just end the burst.
          if (ram_write && bit_count[5])
            store_byte <= {store_byte[6:0], 1'b0};
          bit_count <= bit_count + 6'd1;
        end
        RELEASE: if (!ram_cs_n) begin
          ram_cs_n <= 1'b1;
          if (operation == OP_LD)
            for (r = 0; r < 4; r = r + 1)
              if (rd_select[r]) gpr[r] <= ram_rx;
          word_pc <= word_pc + 12'd1;
          state <= BUS_RECOVERY;
        end else begin
          flash_cs_n <= 1'b1;
          state <= DECODE;
        end
        DECODE: begin
          rd_select <= 4'b0001 << decode_rd;
          casez (instruction[15:8])
            8'h00: operation <= OP_ADD;
            8'h01: operation <= OP_SUB;
            8'h02: operation <= OP_AND;
            8'h03: operation <= OP_OR;
            8'h04: operation <= OP_XOR;
            8'h05: operation <= OP_MOV;
            8'h06: operation <= OP_CMP;
            8'h07: operation <= OP_SHR;
            8'h1?: operation <= OP_LDI;
            8'h2?: operation <= OP_ADDI;
            8'h3?: operation <= OP_CMPI;
            8'h4?: operation <= OP_LD;
            8'h5?: operation <= OP_ST;
            8'h60: operation <= OP_LD;
            8'h61: operation <= OP_ST;
            8'h62: operation <= OP_IN;
            8'h63: operation <= OP_OUT;
            8'h8?: operation <= OP_JMP;
            8'h9?: operation <= OP_JZ;
            8'hA?: operation <= OP_JNZ;
            8'hB?: operation <= OP_JC;
            8'hC?: operation <= OP_JNC;
            default: operation <= OP_STOP;  // HLT and undefined operations.
          endcase
          state <= EXECUTE;
        end
        EXECUTE: begin
          case (operation)
            OP_LDI:
              for (r = 0; r < 4; r = r + 1)
                if (rd_select[r]) gpr[r] <= instruction[7:0];
            OP_OUT: out_port <= gpr[instruction[5:4]];
            OP_ADD, OP_SUB, OP_ADDI, OP_CMP, OP_CMPI: begin
              zero_flag  <= (arithmetic[7:0] == 8'd0);
              carry_flag <= arithmetic[8];
              if ((operation != OP_CMP) && (operation != OP_CMPI))
                for (r = 0; r < 4; r = r + 1)
                  if (rd_select[r]) gpr[r] <= arithmetic[7:0];
            end
            OP_AND, OP_OR, OP_XOR, OP_MOV, OP_SHR, OP_IN: begin
              for (r = 0; r < 4; r = r + 1)
                if (rd_select[r]) gpr[r] <= register_result;
              if ((operation != OP_MOV) && (operation != OP_IN))
                zero_flag <= (register_result == 8'd0);
              if (operation == OP_SHR)
                carry_flag <= left[0];
            end
            default: ;
          endcase
          if (operation == OP_STOP) begin
            state <= HALTED;
          end else if ((operation == OP_LD) || (operation == OP_ST)) begin
            store_byte <= gpr[ram_dest];
            ram_cs_n   <= 1'b0;
            spi_burst  <= 1'b1;
            bit_count  <= 6'd0;
            state      <= TRANSFER;
          end else begin
            word_pc <= take_branch ? instruction[11:0] : word_pc + 12'd1;
            state <= BOUNDARY;
          end
        end
        // CS is already high: add margin without stretching an active frame.
        BUS_RECOVERY: state <= BOUNDARY;
        HALTED: ;
        default: state <= HALTED;
      endcase
    end
  end

  wire _unused = &{ena, uio_in[7:3], uio_in[1:0], 1'b0};

endmodule
