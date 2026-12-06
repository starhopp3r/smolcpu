## How it works

smolcpu is an 8-bit teaching CPU with four writable registers. It fetches instructions from SPI flash, accesses data in SPI RAM, and uses the dedicated input and output pins for switch input and display.

```text
Word PC --> SPI controller <--> flash (instructions) or RAM A (data)
                | instruction
                v
Switches --> synchronizers --> decoder and execution unit (R0-R3, Z, C)
                                              | OUT instruction
                                              v
                                   OUT latch or PC[7:0] --> display
```

The controller normally waits at an instruction boundary, fetches from flash, releases flash, decodes, then executes. In this local trial, a pair starter retires on flash fall 48: `MOV` copies the old source register, `LDI` writes the immediate byte, and `OUT` copies the old selected register to the OUT latch. Each preserves Z and C, advances the PC, and starts the adjacent word without releasing flash. Most instructions return directly to the boundary. LD/ST instead transfer a byte, release RAM A and wait for recovery. `HLT` and undefined opcodes stop with the bus idle and hold their own word address until reset.

The 12-bit word program counter (PC) is doubled to form a flash byte address: words `000`–`FFF` occupy flash bytes `000000`–`001FFF` hex. The 256 data bytes occupy RAM A addresses `000000`–`0000FF`. A fresh mode-0 SPI read sends `03` and three address bytes, then receives the 16-bit instruction high byte first: 48 pulses, MSB first, no dummy clocks. If this first word is a `MOV`, `LDI`, or `OUT`, is not at `FFF`, and synchronized HALT is low at its last falling SCK edge, the **same** flash select stays low for 16 more pulses. The adjacent word has no header; the frame ends after exactly 64 uninterrupted pulses. A second word never extends the frame. Other instructions, including branches and LD/ST, do not start a pair. Loads and stores select RAM A separately and transfer one byte before the PC advances. The RAM command is `03` for a load or `02` for a store, followed by `00 00 aa` and one data byte. `aa` is the absolute address or the old value of the address register, even when the load writes that same register.

| Word | Instruction | Effect |
|---|---|---|
| `00ds`, `01ds` | `ADD Rd, Rs`, `SUB Rd, Rs` | Add or subtract two register bytes, writing the low eight bits to Rd. |
| `02ds`, `03ds`, `04ds` | `AND Rd, Rs`, `OR Rd, Rs`, `XOR Rd, Rs` | Write the bitwise result to Rd. |
| `05ds` | `MOV Rd, Rs` | Copy Rs to Rd. |
| `06ds` | `CMP Rd, Rs` | Set the flags as for subtraction without writing Rd. |
| `07d0` | `SHR Rd` | Shift Rd right one bit, filling with zero. |
| `1dkk` | `LDI Rd, kk` | Load an 8-bit constant into one of four byte registers, R0–R3. |
| `2dkk`, `3dkk` | `ADDI Rd, kk`, `CMPI Rd, kk` | Add or compare with an 8-bit constant. Compare leaves Rd unchanged. |
| `4dkk`, `5dkk` | `LD Rd, [kk]`, `ST Rd, [kk]` | Load or store a byte at absolute RAM address `kk`. |
| `60ds`, `61ds` | `LD Rd, [Rs]`, `ST Rd, [Rs]` | Load or store a byte at the RAM address in Rs. |
| `62d0` | `IN Rd` | Copy the synchronized switch byte, including `IN6_HALT` and `IN7_DEBUG`, to Rd. |
| `63d0` | `OUT Rd` | Copy a register to the display latch; the byte stays there until the next OUT or reset. |
| `6400` | `HLT` | Stop fetching and hold the address of this instruction until reset. |
| `8ttt` | `JMP ttt` | Jump to an absolute word address. |
| `9ttt`, `Attt`, `Bttt`, `Cttt` | `JZ`, `JNZ`, `JC`, `JNC` | Jump to absolute word address `ttt` if Z is set, Z is clear, C is set, or C is clear, respectively. |

Arithmetic, compare, bitwise logic and `SHR` set Z when the eight-bit result is zero. C is carry-out for add, means no borrow for subtract or compare (unsigned left ≥ right), and holds the old bit 0 for `SHR`. Bitwise logic preserves C; all other instructions preserve both flags. Sequential execution, including a branch not taken, advances the word PC from `FFF` to `000` on wrap.

A rising clock edge with reset low clears the PC, registers, flags and OUT, and returns SPI to idle. All selects remain inactive for the first rising edge after reset release; the first fetch starts on the second, whether or not reset aborted a frame. `IN7_DEBUG` selects the low byte of the word PC instead of OUT after synchronization; it does not change OUT. `IN6_HALT` pauses at the next instruction boundary and resumes when released. Each switch bit passes through two sampling flops; changing several switches at once does not guarantee a coherent byte. The dedicated phase-sweep test checks a 97-clock (9.70 µs at 10 MHz) functional boundary-halt bound; see the [local OUT extension trial](out-pair-trial.md#workloads-and-tests) for current RTL/gate-level evidence and limitations. Fresh unpaired ordinary instructions took 52 clocks, LD/ST 94 (including two deselected recovery clocks), and `HLT` 49 to sustained idle. A pairing `MOV`, `LDI`, or `OUT` takes 48 to the start of the next word; that headerless word took 20 clocks if ordinary, 62 if LD/ST, or 17 to sustained idle if `HLT`. No RAM frame is shortened. See the [MOV-pair baseline](paired-fetch.md) for comparison. These counts are not guarantees of pad or board timing.

## How to test

**Verified in simulation.** The RTL and functional gate-level tests run the same six-byte flash image, **`11 2A 63 10 64 00`** (`LDI R1,0x2A; OUT R1; HLT`). They check a 64-pulse read from byte 0 (with the continuation at byte 2) and a 48-pulse read from byte 4; the edge count and byte order; OUT=`2A`; debug PC=`02`; no further fetch after `HLT`; and reset to idle followed by restart at address zero. Pin-level arithmetic and branch tests also check results through OUT and fetch addresses on the flash bus, including both paths of each conditional branch and sequential PC wrap. The RAM tests also check the wire bytes for a store and read of `96` hex at address `E1`, both addressing modes, and 40-clock RAM frames. Register and input-port tests check output values and flags through OUT and conditional branches, including a halt request during the fetch of `IN` to exercise bit 6. These tests do not verify board timing, physical PMOD behavior or metastability.

**Board procedure, pending qualification.** Verify the fitted PMOD, power ramp, shared-bus handoff and SPI timing before using the procedure below. Do not use reset alone to transfer ownership of the bus.

1. Leave smolcpu deselected. For the supported shared-bus RAM, keep selects high and SCK/data low as required during the cold ramp. Wait at least 150 µs after the RAM supply stabilizes **before any shared-bus activity**, including flash programming. Send RAM A `66` then `99` in separate single-SPI frames with no intervening command; allow at least 100 ns deselected between and after them. See the [host cold-start procedure](adr/0002-memory-startup-and-reset.md).
2. Check the fitted flash's cold first-write wait separately from RAM initialization. For the reference W25Q128JV, allow **at least 5 ms from valid flash VCC before the first Write Enable** for erase or program (characterized only; [Winbond Rev F §§6.5.1, 9.3](research/performance-flash.md)). Finishing the RAM reset does not establish that interval. With both RAM selects inactive, program the six bytes at flash byte offset zero and read them back ([Tiny Tapeout flash guide](https://tinytapeout.com/guides/configure-flash-qspi-pmod/)). For the software-paced counter demo instead, assemble from the repository root with `python3 tools/assemble.py test/programs/counter.asm -o counter.bin` and program the resulting binary at offset zero. Deselect all memories, stop host SPI/PIO, and release all eight host drivers to inputs before selecting smolcpu.
3. Set `IN6_HALT` and `IN7_DEBUG` low. Select smolcpu, hold active-low reset across two complete cycles of a **continuous 10 MHz** board clock, then release reset away from the rising edge.
4. For the six-byte image, keep the clock running with `IN7_DEBUG` low and wait for the output byte (`OUT7_PC7` down to `OUT0_PC0`) to reach `2A` hex. After the program has halted, set `IN7_DEBUG` high and allow at least two rising edges for the selector to settle: expect `02`, the word address of `HLT`. Switch it low, allow two rising edges, and expect `2A` again. For the counter image, leave debug low to watch the incrementing OUT byte.
5. For an orderly warm reset or return of the bus to the host, assert `IN6_HALT`, hold it high, and keep the clock running for at least the 97-clock functional bound before reset or deselection. A single idle select sample is not sufficient. Deselect the CPU before enabling host drivers; CPU reset neither releases CPU ownership of the bus nor initializes external RAM. An unexpected mid-frame reset aborts the access and does not guarantee an interrupted store's result.

## External hardware

Tiny Tapeout demo board with a compatible 3.3 V QSPI PMOD on BIDIR, operated in **single-lane SPI**. Flash is required, and programs using `LD` or `ST` also require RAM A. The reference v2.2 PMOD uses W25Q128JV flash and standard-grade APS6404L-3SQR-SN RAM; the extended-grade RAM's shorter chip-select limit is not supported. The documented single-SPI pinout is the fabrication assumption, not a measurement of the workshop board. Before driving the bus, check the fitted part markings, orientation, supply, chip-select routing and pull-ups, clock-capacitor link, ramp bias and loading. Stop on a mismatch. [Issue #16](https://github.com/starhopp3r/smolcpu/issues/16) tracks physical qualification, including the checks in the [board timing plan](spi-board-timing.md).

In bidirectional pin order 0–7 the connector is `FLASH_CS_N`, `MOSI`, `MISO`, `SCK`, `SD2_HIGH`, `SD3_HIGH`, `RAM_A_CS_N`, and `RAM_B_CS_N`. Only `MISO` is a CPU input. SD2/SD3 and `RAM_B_CS_N` stay high; SPI idle has `RAM_A_CS_N` and `FLASH_CS_N` high and `SCK` and `MOSI` low. Observe the output byte using the board's output readback or an appropriate LED display.
