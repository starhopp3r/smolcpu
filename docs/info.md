## How it works

smolcpu is an 8-bit teaching CPU. This version fetches from SPI flash and supports addition, subtraction, comparison, jumps and branches, `LDI`, `OUT`, and `HLT`. The other operations in [the specification](spec.md), including `IN` and RAM loads and stores, are not implemented in this version.

The 12-bit word program counter (PC) is doubled to form a flash byte address. Each instruction takes a fresh mode-0 SPI read: command `03`, three address bytes, then a 16-bit instruction returned high byte first. The bus sends bits most significant first, with 48 clock pulses per fetch and no dummy clocks. Only flash is selected in this version.

| Word | Instruction | Effect |
|---|---|---|
| `00ds`, `01ds` | `ADD Rd, Rs`, `SUB Rd, Rs` | Add or subtract two register bytes, writing the low eight bits to Rd. |
| `06ds` | `CMP Rd, Rs` | Set the flags as for subtraction without writing Rd. |
| `1dkk` | `LDI Rd, kk` | Load an 8-bit constant into one of four byte registers, R0–R3. |
| `2dkk`, `3dkk` | `ADDI Rd, kk`, `CMPI Rd, kk` | Add or compare with an 8-bit constant. Compare leaves Rd unchanged. |
| `63d0` | `OUT Rd` | Copy a register to the display latch; the byte stays there until the next OUT or reset. |
| `6400` | `HLT` | Stop fetching and hold the address of this instruction until reset. |
| `8ttt` | `JMP ttt` | Jump to an absolute word address. |
| `9ttt`, `Attt`, `Bttt`, `Cttt` | `JZ`, `JNZ`, `JC`, `JNC` | Jump to absolute word address `ttt` if Z is set, Z is clear, C is set, or C is clear, respectively. |

Arithmetic and compare set Z when the low eight result bits are zero. C is carry-out for add and means no borrow for subtract or compare (unsigned left ≥ right). Other implemented instructions preserve the flags. Sequential execution, including a branch not taken, advances the word PC from `FFF` to `000` on wrap.

A rising clock edge with reset low clears the PC, registers, flags and OUT, and returns SPI to idle. `IN7_DEBUG` selects the low byte of the word PC instead of OUT after synchronization; it does not change OUT. `IN6_HALT` is a separate synchronized boundary pause in the RTL. The first-program test uses `HLT`, not that pause input, and does not establish a worst-case pause latency.

## How to test

**Verified in simulation.** The RTL and functional gate-level tests run the same six-byte flash image, **`11 2A 63 10 64 00`** (`LDI R1,0x2A; OUT R1; HLT`). They check reads at flash byte offsets 0, 2, and 4; the edge count and byte order; OUT=`2A`; debug PC=`02`; no further fetch after `HLT`; and reset to idle followed by restart at address zero. Pin-level arithmetic and branch tests also check results through OUT and fetch addresses on the flash bus, including both paths of each conditional branch and sequential PC wrap. These tests do not verify board timing or the physical PMOD.

**Board procedure, pending qualification.** Verify the fitted PMOD, power ramp, shared-bus handoff and SPI timing before using the procedure below. Do not use reset alone to transfer ownership of the bus.

1. With smolcpu deselected and the RAM selects inactive, program the six bytes at flash byte offset zero and read them back. The [Tiny Tapeout flash guide](https://tinytapeout.com/guides/configure-flash-qspi-pmod/) describes host programming. Before CPU selection, follow the [host cold-start procedure](adr/0002-memory-startup-and-reset.md) for a fitted shared-bus RAM, deselect all memories, stop host SPI/PIO and release all eight host drivers to inputs.
2. Set `IN6_HALT` and `IN7_DEBUG` low. Select smolcpu, hold active-low reset across two complete cycles of a **continuous 10 MHz** board clock, then release reset away from the rising edge.
3. Keep the clock running with `IN7_DEBUG` low and wait for the output byte (`OUT7_PC7` down to `OUT0_PC0`) to reach `2A` hex. After the program has halted, set `IN7_DEBUG` high and allow at least two rising edges for the selector to settle: expect `02`, the word address of `HLT`. Switch it low, allow two rising edges, and expect `2A` again. A sampled reset restarts the program from word zero.

## External hardware

Tiny Tapeout demo board with a compatible 3.3 V QSPI PMOD on BIDIR, operated in **single-lane SPI**. Flash is required; this version does not access RAM. The reference v2.2 PMOD uses W25Q128JV flash. Verify the fitted part markings, orientation, supply, chip-select routing, clock-capacitor link, ramp bias and loading before using the provisional pinout. See [the board timing plan](spi-board-timing.md) for the checks still needed.

In bidirectional pin order 0–7 the connector is `FLASH_CS_N`, `MOSI`, `MISO`, `SCK`, `SD2_HIGH`, `SD3_HIGH`, `RAM_A_CS_N`, and `RAM_B_CS_N`. Only `MISO` is a CPU input. SD2/SD3 and both RAM selects stay high in this version; SPI idle also has `FLASH_CS_N` high and `SCK` and `MOSI` low. Observe the output byte using the board's output readback or an appropriate LED display.
