# smolcpu

A one-tile, 8-bit teaching CPU that runs assembled programs from SPI flash and shows their output on the Tiny Tapeout demo board.

## Pinout

Fabrication assumption: use the documented QSPI PMOD pinout in **single-lane SPI** mode. Labels describe normal CPU ownership, not the cold power ramp. The reference mapping is documented; the actual carrier and fitted PMOD remain unverified. Physical checks remain open for post-delivery bring-up under [#16](https://github.com/starhopp3r/smolcpu/issues/16); see [ADR 0004](adr/0004-reference-pmod-fabrication-assumption.md).

| Verilog port bit | info.yaml pin | Label | Direction | Meaning |
|---|---|---|---|---|
| `ui_in[0]` | `ui[0]` | IN0 | Input | Input port bit 0 (LSB) |
| `ui_in[1]` | `ui[1]` | IN1 | Input | Input port bit 1 |
| `ui_in[2]` | `ui[2]` | IN2 | Input | Input port bit 2 |
| `ui_in[3]` | `ui[3]` | IN3 | Input | Input port bit 3 |
| `ui_in[4]` | `ui[4]` | IN4 | Input | Input port bit 4 |
| `ui_in[5]` | `ui[5]` | IN5 | Input | Input port bit 5 |
| `ui_in[6]` | `ui[6]` | IN6_HALT | Input | Input bit 6; high requests boundary halt |
| `ui_in[7]` | `ui[7]` | IN7_DEBUG | Input | Input bit 7; high selects debug view |
| `uo_out[0]` | `uo[0]` | OUT0_PC0 | Output | OUT or word PC bit 0 |
| `uo_out[1]` | `uo[1]` | OUT1_PC1 | Output | OUT or word PC bit 1 |
| `uo_out[2]` | `uo[2]` | OUT2_PC2 | Output | OUT or word PC bit 2 |
| `uo_out[3]` | `uo[3]` | OUT3_PC3 | Output | OUT or word PC bit 3 |
| `uo_out[4]` | `uo[4]` | OUT4_PC4 | Output | OUT or word PC bit 4 |
| `uo_out[5]` | `uo[5]` | OUT5_PC5 | Output | OUT or word PC bit 5 |
| `uo_out[6]` | `uo[6]` | OUT6_PC6 | Output | OUT or word PC bit 6 |
| `uo_out[7]` | `uo[7]` | OUT7_PC7 | Output | OUT or word PC bit 7 |
| `uio_out[0]` | `uio[0]` | FLASH_CS_N | Output | Low selects flash |
| `uio_out[1]` | `uio[1]` | MOSI | Output | Data to selected memory; idle low |
| `uio_in[2]` | `uio[2]` | MISO | Input | Data from selected memory; CPU never drives |
| `uio_out[3]` | `uio[3]` | SCK | Output | SPI clock; idle low |
| `uio_out[4]` | `uio[4]` | SD2_HIGH | Output | Hold SD2 high in plain SPI |
| `uio_out[5]` | `uio[5]` | SD3_HIGH | Output | Hold SD3 high in plain SPI |
| `uio_out[6]` | `uio[6]` | RAM_A_CS_N | Output | Low selects data RAM A |
| `uio_out[7]` | `uio[7]` | RAM_B_CS_N | Output | High; RAM B always deselected |
| `clk` | — | — | Input | Continuous CPU run clock |
| `rst_n` | — | — | Input | Synchronous active-low reset |
| `ena` | — | — | Input | Template selection, not a CPU pause |

All 24 user pins have a role. Set `uio_oe=0xFB`, including during sampled reset; drive the disabled output path for bit 2 low and ignore unused input paths. Idle `uio_out=0xF1` (not the value guaranteed on the MISO pad).

## Interface

**State and execution.** Registers R0–R3 are independent unsigned bytes (R0 is writable). Word PC is 12 bits, Z and C one bit each, OUT one byte. The selected CPU samples reset low on a rising edge: clear registers, flags, OUT and word PC, leave selects inactive, restart at word 0 after release. Reset is not an external memory initialization or a means to release pad ownership. `ena` does not gate the CPU clock.

At an instruction boundary, wait if synchronized IN6_HALT is high; otherwise fetch one instruction word, decode it, then execute. LD/ST execute an additional RAM frame and retire only after the transfer. Until retirement, word PC denotes the current word. Normally advance modulo 4096, or load the taken target. HLT or an undefined operation holds its own PC with the bus idle until sampled reset. A boundary halt instead shows the **next** word PC and resumes once the level clears. IN7_DEBUG changes only the output mux, never OUT. IN reads the entire synchronized byte including the two control bits. Each bit has two sampling flops; a changing multi-bit switch setting is not atomic. No debounce or single-step edge detector.

**Memory map.** Program words `000`–`FFF` occupy flash bytes `000000`–`001FFF` hex. A fresh fetch sends `03` + the three address bytes for twice the word PC, followed by two input bytes, high byte first. The paired-fetch candidate can continue for exactly one adjacent word with no second header, as specified under Decisions below. No dummy clocks, no execution out of RAM, no flash writes (research [F1.2](research.md#f1-2), a claim). Data bytes `00`–`FF` occupy RAM A addresses `000000`–`0000FF`. Send `03` (LD) or `02` (ST), then `00 00 aa`, then one byte. Indirect addressing uses the **old** Rs as `aa`, even when d=s. No implicit increment or memory-mapped ports. Send bytes MSB first. Generate transmit headers from a counter and the stable address; see [ADR 0001](adr/0001-external-serial-memories.md).

### Instruction encoding

Each pattern is **four hex digits**, high nibble first. `d` and `s` are register-number digits 0–3 (R0–R3); `kk` is an unsigned byte immediate or absolute data address, `ttt` a 12-bit absolute **word** address. In assembly below `Rd` names the value register, even when read-only for ST, CMP and OUT. For register ops, read both old operands before writeback. `Z` means test whether the 8-bit result is zero. A dash preserves both flags; changing Z alone preserves C.

| Word | Assembly | Effect | Flags written |
|---|---|---|---|
| `00ds` | ADD Rd, Rs | Rd ← Rd + Rs modulo 256 | Z, C=carry-out |
| `01ds` | SUB Rd, Rs | Rd ← Rd − Rs modulo 256 | Z, C=no borrow |
| `02ds` | AND Rd, Rs | Bitwise AND into Rd | Z |
| `03ds` | OR Rd, Rs | Bitwise OR into Rd | Z |
| `04ds` | XOR Rd, Rs | Bitwise XOR into Rd | Z |
| `05ds` | MOV Rd, Rs | Rd ← Rs | — |
| `06ds` | CMP Rd, Rs | Test Rd − Rs, no writeback | Z, C=no borrow |
| `07d0` | SHR Rd | Logical right shift by one into Rd | Z, C=old bit 0 |
| `1dkk` | LDI Rd, kk | Rd ← kk | — |
| `2dkk` | ADDI Rd, kk | Add immediate modulo 256 into Rd | Z, C=carry-out |
| `3dkk` | CMPI Rd, kk | Test Rd − kk, no writeback | Z, C=no borrow |
| `4dkk` | LD Rd, [kk] | Rd ← RAM[kk] | — |
| `5dkk` | ST Rd, [kk] | RAM[kk] ← Rd | — |
| `60ds` | LD Rd, [Rs] | Rd ← RAM[Rs] | — |
| `61ds` | ST Rd, [Rs] | RAM[Rs] ← Rd | — |
| `62d0` | IN Rd | Rd ← input port | — |
| `63d0` | OUT Rd | OUT ← Rd | — |
| `6400` | HLT | Instruction halt, no next fetch | — |
| `8ttt` | JMP ttt | Jump unconditionally | — |
| `9ttt` | JZ ttt | Jump if Z=1 | — |
| `Attt` | JNZ ttt | Jump if Z=0 | — |
| `Bttt` | JC ttt | Jump if C=1 | — |
| `Cttt` | JNC ttt | Jump if C=0 | — |

After subtraction or comparison C=1 iff unsigned left ≥ right (including equality). `ADD Rd,Rd` is a left shift. Primaries 7,D,E,F and undefined group-0/group-6 subopcodes stop like HLT, not NOP. The assembler emits zero in unused operand bits, rejects illegal registers/ranges/unknown labels, and resolves code labels in words. Software must use canonical words: unused operand bits on a legal operation need not trap. Output image is the concatenated high/low byte pairs, no loader header. Example: `LDI R1,0x2A; OUT R1; HLT` at word 0 gives `11 2A 63 10 64 00`; stopped PC=2, OUT=42.

## Timing assumptions

- Board run clock: `clock_hz: 10000000` in `info.yaml` (100 ns period). Hardening target: `CLOCK_PERIOD: 100` ns in the digital flow configuration. The initial 20 ns run is a speed characterization of the #7 slice, not the current sign-off target. Matching periods does not make generic I/O delays valid for SPI. See [ADR 0003](adr/0003-board-clock-implementation-target.md). Assert reset low across at least one rising edge; use two complete cycles in the bench procedure, release away from an active edge.
- Hold switches stable for at least two rising edges before expecting the synchronized view; IN samples at execution and halt is acted on at a boundary, not necessarily on that second edge. Keep clk running until the in-flight instruction and bus recovery finish. For orderly reset/deselection wait the **verified worst-case** boundary-halt latency, including synchronization. A single idle CS sample is insufficient. Unexpected reset can abort a frame; no interrupted-store rollback or normal read-tail guarantee ([ADR 0002](adr/0002-memory-startup-and-reset.md); research [F12.2](research.md#f12-2)).
- Baseline timing target for supported standard-grade RAM: mode 0, 10 MHz SCK bursts; launch MOSI before SCK↑, sample MISO on SCK↑ after device launch on SCK↓. Arm/disarm SCK only in its low phase, no extra first/last edge. Count 48 pulses per single-word flash frame, 64 per paired flash frame, and 40 per RAM byte, not total CPI (research [F6.1](research.md#f6-1), a claim). At nominal clk, CS low at 0, first rise at 50 ns; RAM rise 40 at 3.95 µs, final fall at 4.00 µs, release at 4.10 µs. Allow ≥100 ns deselected at the devices before any next select. The approved #13 schedule adds one idle cycle after RAM release: two CPU cycles (200 ns nominal) before the next flash select, without extending RAM CS-low. Fresh LD/ST fetch-to-next-fetch is 94 cycles (62 if it is the second word in a pair); the conservative functional halt bound is 97 cycles including synchronization and recovery (see [verification](program-verification.md)). Physical recovery remains subject to routed and external delay checks. This includes a 150 ns read tail and leaves 3.90 µs against the **8 µs** standard-grade maximum; unsupported extended grade has a 4 µs maximum. Do not divide SCK to 5 MHz or pause it mid-frame (research [F2.1](research.md#f2-1), a claim; research [F2.2](research.md#f2-2), a claim; research [F8.2](research.md#f8-2), a claim).
- Meet component min/max I/O timing with real board delays included. At 10 MHz, target 45–55 ns high and low phases at the pins; flash/RAM nominal return-time allowances before other delays are 44/44.5 ns, **not slack**. Account separately for earliest data change, output disable, MOSI setup/hold, CS setup/recovery, slew and load (research [F12.1](research.md#f12-1), a claim). Check related SCK↓ launch → capture half-cycle and clk→SCK/MOSI launch paths with min/max delays; no unconstrained path accepted as a pass (research [F9.1](research.md#f9-1)).
- Host cold start is distinct from CPU reset. Qualify board bias during ramp: selects high, SCK and data low as specified by the part. Wait ≥150 µs after stable supply before shared-bus activity. Send RAM A `66` then `99` in separate single-SPI frames with no intervening command; use ≥100 ns deselected between and after, bounding each select pulse. Release **all eight** host drivers before CPU selection. See [ADR 0002](adr/0002-memory-startup-and-reset.md) (research [F8.1](research.md#f8-1), a claim; research [F13.1](research.md#f13-1)).

## Tile budget

One `1x1` GF180 tile, `gf180mcu_fd_sc_mcu7t5v0`. External memories and indexed SPI headers save storage; they do not establish fit. Planning figures only: about 1,000–1,300 gates, 120 flops, 70% utilisation; keep template placement density distinct. First test and harden a trivial design whose independent flop outputs are observable, record actual cell variants/counts, area and core denominator. Published bare DFF footprint is not mapped area per enabled CPU bit (research [F11.1](research.md#f11-1), a claim). Only the CPU harden measures the CPU. Apply the ordered cuts below only if necessary, documenting why and rerunning coverage and hardening after each cut.

## Verification plan

DUT: `tt_um_starhopp3r_smolcpu` through the fixed **top-level pins** in the template cocotb testbench. Run identical images, responder models, stimuli and independent pin/architectural scoreboards against RTL and the final functional gate-level netlist (research [F7.1](research.md#f7-1)). No internal register peeks required.

| Check | Pass condition |
|---|---|
| Calibration first | RTL test passes; retain and count the flops in the trivial harden. Separate its reports from the final CPU build. |
| Python assembler | Compare golden bytes `11 2A 63 10 64 00` and `81 23` for `JMP 0x123`. Reject R4, byte 256, unresolved labels and target 0x1000. |
| Fetch, wrap and pins | At word 0x123 observe `03 00 02 46`, 16 return bits; word FFF→000 starts at bytes 001FFE→000000. Observe OE FB, idle F1, MSB first, no simultaneous selects, no extra clock or dummy bit. |
| Independent memory models | Drive MISO from observed flash/RAM requests, not expected PC. Monitor actual SCK/CS width and edge count; fail while CS is still low if it exceeds the device bound. Check first/last edges, early/late MISO, CS high turnaround, logic X after reset and constant sideband levels. |
| LD/ST | Expect `02 00 00 E1 96` then read header `03 00 00 E1` returning `96`. Cross absolute/indirect modes; preloaded read, Rd=Rs, addresses 00/FF, adjacent sentinels unchanged. |
| ISA scoreboard | Every legal operation, mode and register. FF+01 → 00 (Z,C=1,1); 00−01 → FF (0,0); compare equality → (1,1) without writeback; SHR 01 → 00 (1,1). Verify flag preservation as tabulated. Test all four conditionals taken and not taken via distinct successor fetch and program signatures. |
| Stops and UI | Halt during command/address/data: complete instruction exactly once; no new fetch until release. Debug selects PC low byte without losing OUT. Verify held controls, stable IN byte, HLT, unallocated primary and unallocated subopcodes; release of HALT input never resumes instruction halt. Reset clears all architectural state; distinguish orderly reset from mid-frame abort. |
| Demonstrations | Counter OUT prefix 00,01,02,…; Fibonacci prefix 00,01,01,02,03,05,08,0D; RAM round-trip. Use directed supplements for any uncovered opcode/branch. Assertions plus bounded timeouts, not just traces. |
| Latency and timing | Count CPU rising edges between successive fetch starts by instruction class and branch outcome; for HLT measure start to halt/idle, exclude user pauses. Record startup and worst-case halt-request-to-idle bound separately; verify against pin traces before prescribing a board delay. |
| Physical and repository | Final 1x1 CPU harden, clean required DRC/LVS; report mapped flop/cell counts, logic area/core and utilisation. Report worst setup **and** hold slack at each required routed corner, actual period, constraints and missing paths. Use 100 ns board-mode I/O analysis with SPI-specific constraints; keep the initial 20 ns result as characterization only. Check final RTL/GL tests, docs and template CI (including precheck and viewer) on the final revision. List every deviation and unverified item. |

Functional GL does not model nine-corner routed timing, analog pad slew, metastability or workshop-board loading. Use post-route STA for timing (research [F3.2](research.md#f3-2), a claim; research [F14.1](research.md#f14-1), a claim), structural checks for UI synchronizers, and physical board inspection/measurement for real I/O margins. Silence or missing metrics is not passing evidence.

## Out of scope

No on-chip program/data memory, flash programming by the CPU, interrupts, stack or RAM B access. Unbounded streaming beyond the single approved continuation, link/CALL/RET, ADC/SBC and eight registers are post-fit options, not baseline ISA. No larger tile. No submission by the agent.

## Research

Brief of 2026-12-06 in [docs/research.md](research.md). Open qualifications:

- Identify the fitted workshop PMOD revision and part grades, supply, CS connections, clock-cap jumper and power-ramp bias. Qualify loading/edge/round-trip delay on the actual board. The documented v2.2 pin order is not physical inspection; no generic GF GPIO speed/drive limits are assumed.
- Verify CI and submission acceptance for smolcpu's final `ttgf26d` revision. An exact GF26d Verilog import used `@ttgf26c`, so the label alone is not a blocker; that precedent is not a guarantee for this project (research [F19.2](research.md#f19-2) and [F19.3](research.md#f19-3)).
- The retained-flop calibration is archived separately. The #7 first-program slice has local harden and gate-level results at the 100 ns implementation target with generic constraints. For the reset-recovery trial, see its [new route and SPI budgets](reset-trial.md). For release baseline `aa4155e`, see its [routed fit, generic timing and conditional SPI budgets](spi-timing/results.md) and the [simulated instruction counts and boundary-halt bound](program-verification.md). Fitted-board SPI timing remains unverified.

## Decisions and assumptions

- **Local `ttgf26d` OUT extension trial only (2026-12-06):** Starting at `a822625`, let a fresh OUT start a pair under the existing synchronized-HALT-low and `PC != FFF` guards. At flash fall 48, copy the old GPR selected by bits 5:4 into OUT, preserve Z/C and the GPRs, advance PC, and receive exactly one adjacent word in the same frame. A continued OUT cannot extend the frame; a suppressed OUT retires normally. Reset retains priority and debug still selects only which byte is displayed. No change to ADDI, RAM timing, ISA, pins, clock, tile, 64-pulse ceiling or 97-clock halt bound. This is not a decision to promote the trial.

- **Local `ttgf26d` LDI extension trial only (2026-12-06):** Starting at `d45704f`, extend the MOV rule below to a fresh LDI. At flash fall 48, if synchronized HALT is low and PC is not `FFF`, write the low byte into Rd from high-byte bits 1:0, preserve Z/C, advance PC and read exactly one adjacent word. A continued LDI or MOV cannot start another pair. Otherwise retire on the ordinary path. Keep reset recovery, the 64-pulse ceiling, RAM timing and the 97-clock halt bound. This exception is not a release decision.

- **Approved sequential-fetch trial (2026-12-06):** The bounded implementation extends only a header-bearing MOV, at a non-wrapping PC, with synchronized HALT low at the final falling SCK edge. On that edge copy old Rs to Rd, preserve both flags, increment the PC, and continue directly into the adjacent 16-bit word. There is no speculative transfer, inter-word pause, second header or third word. Normal terminal-word decode/execute, RAM pulse/tail/recovery, halt semantics and the 97-clock functional bound remain. Preserve the historical fresh-fetch decision below as the release baseline, not a description of this exception. See [candidate schedule and evidence](paired-fetch.md).

- **Agreed — unconditional reset recovery (2026-12-06):** Reset still clears architectural state and deselects flash, RAM A and RAM B on the sampled low edge. Keep all three deselected on the first rising edge after release; the earliest PC-zero fetch is on the second rising edge after the last sampled reset. This applies to cold, idle, aborted and repeated reset alike; no abort detector. No other frame, ordinary halt or restart limit changes. Do not infer completed or rolled-back memory operations on abort.

- **Agreed — #13 recovery margin (2026-12-06):** Add one deselected cycle after each completed RAM transfer, then enter the instruction boundary. Preserve 10 MHz SCK, 40 RAM pulses, the active-frame schedule, reset semantics, pins and 1x1 tile. Update LD/ST timing from 93 to 94 cycles and verify the revised 97-cycle functional halt bound. Do not interpret this as board timing sign-off.

The Agreed lines below are the interview record (including the **then-current** template clock value); current targets are in Timing above.

- **Assumed — Encoding details:** use the delegated, canonical hex subcodes and low two register bits per register digit in the table. Nibble-aligned operands keep hand assembly simple; unused operand bits are emitted as zero.
- **Assumed — Bench reset duration:** hold across two complete run-clock cycles to ensure at least one sampled low edge.
- **Assumed — Serial schedule:** use full-rate mode-0 bursts with the normal RAM tail and common 100 ns turnaround specified above rather than rely on a marginal half-rate transfer (research [F2.2](research.md#f2-2), a claim).
- **Agreed — Post-research startup/reset:** host owns cold initialization; use boundary halt for an orderly warm reset. [ADR 0002](adr/0002-memory-startup-and-reset.md) (research [F8.1](research.md#f8-1), a claim; research [F12.2](research.md#f12-2)).

- **Agreed — Teaching goal and target: Who is this for?** A student can read the RTL in an afternoon, assemble a short program and watch it run. Prefer clarity unless it prevents fitting.
- **Agreed — Teaching goal and target: Which target is fixed?** ttgf26d workshop, gf180mcuD 7-track 5 V library, Verilog-2001, tt_um_starhopp3r_smolcpu, template flow.
- **Agreed — Pins and board interface: How do the input pins work?** IN samples ui[7:0], including [7] debug select and [6] halt request at the next instruction boundary.
- **Agreed — Pins and board interface: What do the output pins display?** OUT register, or PC[7:0] when debug is selected; view selection does not write OUT.
- **Agreed — Pins and board interface: What pinout is assumed for fabrication?** `uio[0]` flash CS#, `[1]` MOSI, `[2]` MISO input, `[3]` SCK, `[6]` RAM A CS#; drive `[4]`, `[5]`, and `[7]` high. `uio_oe=0xFB`. The later decision in [ADR 0004](adr/0004-reference-pmod-fabrication-assumption.md) supersedes the earlier requirement to check the fitted PMOD before committing the pinout. No physical qualification is claimed.
- **Agreed — Pins and board interface: How are asynchronous switch levels sampled?** Synchronize each ui bit with two flops; settle the byte before IN (no atomic capture during transitions). No debounce for level controls; sample MISO by SPI timing instead.
- **Agreed — CPU and instruction set: What is the programmer-visible core?** 8-bit datapath; four 8-bit registers, 12-bit word PC, 16-bit instructions, Z and C.
- **Agreed — CPU and instruction set: How is execution sequenced?** Explicit multi-cycle fetch/decode/execute FSM; command/address bits from a bit counter and mux instead of a wide shift register.
- **Agreed — CPU and instruction set: How is program memory addressed?** SPI flash read 0x03 + 24-bit byte address PC×2; fetch 16 bits, high byte first. Baseline fresh fetch per word. [ADR 0001](adr/0001-external-serial-memories.md) (research [F1.2](research.md#f1-2), a claim; research [F6.1](research.md#f6-1), a claim)
- **Agreed — CPU and instruction set: How is data memory addressed?** 256 bytes; read 0x03 and write 0x02, zero-extend the 8-bit absolute or register-indirect address to 24 bits. (research [F2.1](research.md#f2-1), a claim)
- **Agreed — CPU and instruction set: Which operations must the baseline support?** ADD SUB AND OR XOR MOV CMP LDI ADDI CMPI SHR; absolute and indirect LD/ST; IN OUT; JMP, JZ/JNZ/JC/JNC; HLT until reset. ADD r,r serves as shift left.
- **Agreed — CPU and instruction set: What instruction format should the assembler teach?** Grouped nibbles; all jumps absolute
- **Agreed — CPU and instruction set: Which carry convention should students use for unsigned comparison?** C means no borrow
- **Agreed — CPU and instruction set: Which PC should a student see on a halt?** Hold HLT's address
- **Agreed — CPU and instruction set: What if code fetches an undefined opcode?** Stop like HLT
- **Agreed — Clock, reset and selection: What normal run clock will the board drive?** 10 MHz, clock_hz=10000000 (currently template 0).
- **Agreed — Clock, reset and selection: How does reset establish a known CPU state?** Sample active-low rst_n on clk, overriding halt. Set PC, general registers, flags and OUT to zero; idle CS high, SCK/MOSI low; start fetch after release. External RAM contents not reset.
- **Agreed — Clock, reset and selection: What should ena do?** Template selection only
- **Agreed — Clock targets and SPI timing: What is the hardening target versus the board rate?** Keep template CLOCK_PERIOD=20 ns initially; CPU run period is 100 ns. Sign off setup and hold in all required corners for 10 MHz; list missing coverage.
- **Agreed — Clock targets and SPI timing: What constrains the SPI implementation?** Bound CS# low including overhead and check SCK, read/write edges, CS-high recovery for actual parts at 10 MHz clk. No pause mid-RAM access. SCK and cycle counts await datasheet and verification. (research [F2.2](research.md#f2-2), a claim)
- **Agreed — One-tile budget and calibration: Which area numbers are targets rather than results?** 1x1 only. ~346.64×160.72 µm, ~52,000 µm² core, ~1,000–1,300 gates, ~120 flops and ~70% utilisation are estimates, not evidence or a placement-density override.
- **Agreed — One-tile budget and calibration: What precedes freezing the implementation?** Test and harden a trivial design with retained flops first; measure actual mapped cell areas/core before committing to the architecture. ~65 µm²/flop is unverified. Calibration does not sign off the CPU. (research [F4.1](research.md#f4-1), a claim)
- **Agreed — One-tile budget and calibration: What are the ordered fallback cuts?** Drop debug view, CMPI, ADDI, then indirect addressing, then use accumulator plus two registers. Document each necessary cut; never enlarge the tile.
- **Agreed — Tests and evidence: What is driven in simulation?** Pin-level cocotb against RTL and final gate netlist, with behavioral flash and RAM models checking opcodes, byte order, addresses, pin direction, exclusive CS and CS-low bound.
- **Agreed — Tests and evidence: What programs and coverage are required?** Python assembler, counter, Fibonacci and RAM round-trip; check output sequences and RAM values. Cover every instruction/address mode and both outcomes of each branch; add directed cases where needed.
- **Agreed — Tests and evidence: What evidence goes into the report?** Final CPU utilization, mapped flops/cells, worst setup/hold slack per corner, clocks per instruction, DRC/LVS and RTL/GL outcomes; deviations with reasons and anything unverified.
- **Agreed — Demo and datasheet: How should the output be visible without slowing RAM transactions?** Software-paced counter at 10 MHz
- **Agreed — Demo and datasheet: What must the project documentation cover?** Describe every pin and set clock_hz and tiles. Datasheet includes encoding table, block diagram, FSM, memory map and demo-board bring-up.
- **Agreed — Research gates: Which board facts need primary-source research or bench evidence?** Use the documented reference pinout for fabrication per [ADR 0004](adr/0004-reference-pmod-fabrication-assumption.md). Keep fitted-board identity, continuity, inactive levels, ramp, loading and actual SPI timing open until verified at bring-up. Device limits and digital timing checks remain required; stop on a fitted-board mismatch before driving the bus.
- **Agreed — Research gates: What workflow question blocks readiness?** Target ttgf26d, CI actions pinned ttgf26c. Verify official compatibility, PDK and required timing corners; no silent migration. (research [F3.1](research.md#f3-1))
- **Agreed — Optional features and handoff: What can be added after a measured baseline fit?** Only with room, in order: continuous sequential flash fetch (restart after taken branch or RAM access); 12-bit link register with CALL/RET; ADC/SBC; eight registers. Recheck clarity, fit and verification.
- **Agreed — Optional features and handoff: Who submits?** Deliver a verified submission-ready repo after final CI; user submits. This step is design agreement only.
