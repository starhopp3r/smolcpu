# Research: smolcpu on one GF180 tile

Researched 2026-12-06 (Deep) for `tt_um_starhopp3r_smolcpu`, gf180mcuD, 1x1, 10 MHz. Basis: `docs/spec.md`, ADR 0001 and `.tapeloop/grilling.json`.

## Summary

A 40-bit RAM transfer is feasible on paper at 10 MHz SCK for the standard-grade RAM in the v2.2 schematic, but dividing the CPU clock by two provides no safe full-transfer margin. Prior one-tile CPUs support trying the baseline, not promising fit: calibrate first, then measure the CPU itself.

## Brief

- Expected PMOD pin order matches the published schematic. For single SPI use OE `FB`, mode-0 idle output `F1`. Check board revision, markings, CS links, voltage and optional clock capacitor. Do not assume a workshop unit is populated exactly as drawn.
- Host owns cold initialization; halt to a verified boundary before orderly warm reset or deselection ([ADR 0002](adr/0002-memory-startup-and-reset.md)). Specify the **standard APS6404L-3SQR-SN** or explicitly qualify alternatives. A proposed 10 MHz burst sends 40 clocks with CS low for 4.10 µs, below 8 µs for this grade; **not** below the extended grade's 4 µs. Verify CS width at pins, including entry/exit cycles. Cold-start qualification includes the ramp, quiet interval, and separate `66/99` device reset frames. The CPU reset need not clear RAM.
- Baseline instruction fetch uses 48 SCK pulses, not 48 CPU cycles per instruction. Keep CS separate per word. A continuation would cost 16 pulses but adds restart rules, including PC wrap. Delay the visible counter in software; do not slow active RAM transfers for the demo.
- One-tile GF references: an 8-bit SAP used 1,216 logic cells and 82.9%, an 8-bit MIPS-Lite 889 and 49.4%, a 4-bit SPI CPU 855 and 46.1%. These are not smolcpu. A bare `dffq_1` is 63.6608 µm² in the referenced Liberty, not the marginal cost of a resettable, enabled CPU bit.
- Target `ttgf26d` and existing `ttgf26c` actions resolved to the same action code on the lookup date. That does not by itself establish label acceptance, freeze support-tools, or prove precheck/STA. Report actual setup **and** hold for each required corner; compare logical RTL and GL separately from timing.

**Kit and workflow follow-up (2026-12-06).** The official GF26d import history establishes actual precedent for `ttgf26c`-labelled **Verilog RTL** and Wokwi submissions, and a `ttgf26d`-labelled RTL submission. The labels also resolve to the same action commit at lookup. No written portal rule or final acceptance for this project was found. GitHub Pages is disabled on the project repository as observed during this follow-up. The TT guide and v2.0–v2.2 reference boards agree with the provisional SPI map, but the public workshop report does not guarantee the user's kit revision or fitted parts. Keep #3 unverified and distinguish submission preparation from board sign-off; see the dated follow-up below.

Claims, not evidence: component timings and prior-design stats are source claims. This research did not perform RTL/GL simulation, hardening, board inspection or submission. Project-local runs are recorded separately.

## Prior designs

| Design | Shuttle, PDK | Tile size | Logic cells | Utilisation | Timing at its clock | Figures from |
|---|---|---|---:|---:|---|---|
| SAP 8 Bit Computer | ttgf26a, gf180mcuD | 1x1 | 1,216 | 82.9% | +42.26/+0.49 ns setup/hold at 100 ns | published in the shuttle repository's stats; [35e7026](https://github.com/TinyTapeout/tinytapeout-gf-26a/tree/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bitcustomcomputer), read 2026-11-30; layout confirms count/area |
| MIPS-Lite | ttgf26a, gf180mcuD | 1x1 | 889 | 49.4% | −11.53/+0.55 ns at 20 ns | published in the shuttle repository's stats; [35e7026](https://github.com/TinyTapeout/tinytapeout-gf-26a/tree/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_wokwi_465731481873367041), read 2026-12-06; layout confirms count/area |
| Super-Simple-SPI-CPU | ttgf0p2, gf180mcuD | 1x1 | 773 | 48.5% | +7.70/+0.48 ns at 33.34 ns | published in the shuttle repository's stats; [4150e96](https://github.com/TinyTapeout/tinytapeout-gf-0p2/tree/4150e9654790addc851ad2e6db8d7b6d9663e6ff/projects/tt_um_spi_cpu_top), read 2026-11-30; layout agrees on count, not area (44.9%) |
| SPI-CPU | ttgf26b, gf180mcuD | 1x1 | 855 | 46.1% | +4.93/+0.47 ns at 30.33 ns | published in the shuttle repository's stats; [8c92b24](https://github.com/TinyTapeout/tinytapeout-gf-26b/tree/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_spi_cpu_top), read 2026-11-30; layout confirms count/area |
| 4 bit Accumulator CPU | ttgf26b, gf180mcuD | 1x1 | 117 | 7.1% | −0.14/+0.66 ns at 20 ns | published in the shuttle repository's stats; [8c92b24](https://github.com/TinyTapeout/tinytapeout-gf-26b/tree/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_4b_accumulator_cpu), read 2026-11-30; layout confirms count/area |
| 8-bit RISC CPU | ttgf26a, gf180mcuD | 1x2 | 1,744 | 45.7% | +54.43/+0.49 ns at 200 ns | published in the shuttle repository's stats; [35e7026](https://github.com/TinyTapeout/tinytapeout-gf-26a/tree/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bit_risc_cpu), read 2026-11-30; layout confirms count/area |
| Arctic0 | ttgf26b, gf180mcuD | 1x2 | 3,164 | 84.2% | +3.09/+0.22 ns; constraint unavailable, not inferred from board clock | published in the shuttle repository's stats; [8c92b24](https://github.com/TinyTapeout/tinytapeout-gf-26b/tree/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_Arctic0), read 2026-11-30; layout confirms count/area |

Harden one locally for a like-for-like comparison: `/harden-prior navneetprasad1311/ttgf180-8bitcomputer@d01698d87ac8e777d2383236f59a4ebafa14e362` (asks once; never run unasked).

SAP's declared board rate is 10 **Hz**, not the 10 MHz frequency of its STA constraint. MIPS-Lite is single-cycle; the two SPI-CPU rows are related 4-bit designs, not two independent architectures. None combines precisely this register file, ISA and serial memories. Logic utilisation excludes physical-only cells; an OAS cross-check of a harden is not independent timing evidence.

## Options

| Option | Area | Speed | Pins | Effort | Risk |
|---|---|---|---|---|---|
| Fresh flash fetch; bit-indexed header | Reuse stable PC/address, count bits; still need instruction receive storage | 48 SCK/word plus control | Shared SPI | Explicit fetch/decode/execute | Lowest baseline control complexity |
| Fresh fetch; shift header | Up to 32 declared TX bits before optimisation | Same wire time | Same | Simple shift loop | Wastes scarce storage unless synthesis eliminates it |
| Continue flash reads | Retains stream state | First word 48, then 16 SCK | Same | Invalidate on branch, RAM access, wrap and reset | A stale prefetched word can look valid |
| RAM SCK = CPU/2 | Simple edge sequencer | 5 MHz, 40 periods = 8 µs before overhead | Same | Low | Not a robust read for standard grade |
| Controlled full-rate RAM burst | Gate only in idle clock phase; constrain half-cycle paths | 10 MHz, proposed CS low 4.10 µs | Same | Verify first/last pulse and I/O skew | SN-grade only; not yet implemented |

Recommendation: use the agreed indexed baseline (F6.1), investigate a glitch-free full-rate RAM burst (F2.2), and qualify the grade before freezing SCK. Do not use a raw combinational FSM decode to gate a running clock.

Fallback order (from `docs/spec.md`, not measured savings): remove the debug output mux (no mandatory state saving); CMPI then ADDI (decode/immediate steering, neither necessarily saves flops); register-indirect LD/ST (address mux/decoder, loses pointers); finally accumulator + two registers (eight fewer architectural register bits; changes operands, assembler and programs). Never assume gate equivalents equal mapped cells. For extra room: streaming first, then CALL/RET (+12 link bits, redirect/test sequencing), ADC/SBC (carry input and verification), eight registers (+32 data bits, broader muxes and new encoding fields). Rerun evidence for each change.

## Requirements checklist

- [ ] Follow the local teaching contract (`docs/spec.md`): readable Verilog-2001, four general registers unless a documented cut is necessary; datasheet has encoding table, block diagram, FSM, memory map, demo-board instructions. Match all pins, `tiles: "1x1"` and `clock_hz: 10000000` across spec, RTL and metadata; docs check alone does not verify agreement.
- [ ] Verify revision/markings and CS continuity against the [PMOD schematic][board]. Single SPI, MISO always an input, all other selects inactive.
- [ ] Frame flash reads per [Winbond §8.2.6][flash], two bytes at byte address `2*PC` in the assembler's order.
- [ ] Complete the [AP Memory][ram] power-up/reset procedure, bound every read/write CS pulse and obey recovery, duty, edge and load limits.
- [ ] Test a retained-flop calibration then harden it; extract mapped cell areas and counts, core/die, definition of utilisation. Repeat for actual CPU, including post-CTS cells.
- [ ] Run the same pin tests on both builds; inspect final post-route STA for every configured corner, clean DRC and LVS, and final CI including GF [precheck][precheck].

## Limits

AP Memory Rev 2.3 pp. 1, 7–12, 14, 18–19, 23: standard grade range 2.7–3.6 V, −40…85 °C, tCEM ≤8 µs; extended grade ≤4 µs. CS-high ≥18 ns, CS setup ≥2.5 ns, CS hold ≥3 ns. For read termination allow **more than one SCK period plus maximum clock-to-output**, not just 3 ns. Data setup/hold ≥2/2 ns, falling-edge to valid output ≤5.5 ns. Datasheet clock duty and edge/load limits matter: target a conservative 45–55 ns per half-phase at 10 MHz (project envelope), ≤1.5 ns rise/fall (20–80%), max CL 15 pF. Check optional board cap; no board timing sign-off from STA of the core alone. `03` reads have a 33 MHz ceiling, not the higher burst-write rating.

The referenced 1x1 core is ~51,967 µm², not the full die rectangle. `gf180mcu_fd_sc_mcu7t5v0` names the library, not permission to apply 5 V to a 3.3 V PMOD. Nine representative STA corners in [support tools][tech] combine nominal/min/max interconnect with TT 25 °C 3.30 V, SS 125 °C 3.00 V and FF −40 °C 3.60 V. Inspect the actual effective config at the build revision.

## Testing

Use a passive SPI decoder independent of the flash/RAM responders and a byte-level ISA scoreboard independent of the Python assembler. Check a hand-encoded golden ROM first. The [Tenstorrent BFM][bfm] illustrates responding to actual SCK or deselect edges; do not copy its octal pin mapping. The [cocotb timing model][cocotb] distinguishes an edge from settled values; use quiet-phase/ReadOnly architectural samples, timestamp raw SPI pin transitions, and model bounded MISO delay. A unit-delay GL pass is functional evidence, not [OpenSTA][sta] closure.

| Directed test | Pin-visible expectation (derived, not run) |
|---|---|
| Fetch at word 123 hex; wrap FFF→000 | Header `03 00 02 46`; on wrap, byte `001FFE` then `000000` |
| Store/load, cross absolute and indirect | `02 00 00 E1 96` write; `03 00 00 E1` then read `96`; check distinct neighbors and independently preloaded RAM |
| Flags | FF+01→00 ZC=11; 00−01→FF ZC=00; compare equal ZC=11 without writing rd; SHR 01→00,C=1 |
| Branch coverage | Each of JZ/JNZ/JC/JNC taken AND not taken; distinct targets and output signatures. [Branch test precedent][beq], not an imported ISA vector |
| Stop/reset | Halt request during RAM access completes transfer before pause; HLT/invalid PC held until reset. Check synchronized debug switch doesn't overwrite OUT |
| Program traces | Counter prefix; Fibonacci `00 01 01 02 03 05 08 0D`; RAM round-trip. Assert opcode/mode/effect bins, not just presence in the image |

Watchdog must fail while CS is *still low*. Check exclusive select, idle pins, edge count, byte order, direction, CS-high recovery and setup/hold windows. Measure core cycles from instruction boundary to boundary, by class, with separate reset/startup/stall accounting.

For the chosen nibble assignment independent golden examples are `JMP 0x123` → word `8123`, bytes `81 23`, followed by fetch header `03 00 02 46`; reject a target `0x1000`, a fifth register, or a malformed operand in the assembler. An unallocated primary opcode in a hand-authored word stops like HLT, not an assembler error at run time. Exercise all four register indices; MOV/loads/IN preserve flags, CMP preserves its destination, logic preserves C. Distinguish the complete encoding table still due in `/to-spec` from these locked primary opcodes.

Test asynchronous UI after two sampling stages, not for atomicity during transition. Include IN bits 6/7; level-high halt stops before the next fetch (IN with halt already active cannot execute), release resumes exactly once. Change debug while halted: OUT is restored unchanged. Reset overrides halt, clears state and restores idle pins; do not promise rollback of a reset-aborted store. Check first-stage fanout structurally; MISO is a source-synchronous half-cycle path, not a two-flop switch input.

Bring-up plan: follow [TT board guide][guide] to hand the bus to the host with the all-input project selected; program and verify the assembler's raw high-byte-first image from flash offset zero. Perform cold RAM initialization below, release host outputs before selecting/resetting smolcpu, and apply a continuous 10 MHz run clock. Use a software delay loop to see OUT count, boundary halt before switching to PC view. The user submits the exact verified revision after passing CI, not just after generating an artifact ([TT workshop guide](https://tinytapeout.com/guides/advanced-workshop/submit-your-design/)).

## Pitfalls

A `/2` SPI controller can satisfy the nominal read frequency and still violate the maximum *duration* of CS-low. Never pause the board clock in an active RAM transfer. Edge-only minima (`setup + 39T + hold`) are not a bound on actual pulse width. A store/load round trip alone can hide a symmetric address bug. Neither passing GL nor a green aggregate harden checks off every physical timing item.

## Risks

Most serious: unsupported RAM grade, missed power-on reset, or a runt SCK pulse. Next: input/output delays and optional loading not covered by a functional test. Tile fit, routed corner margins, and submission service acceptance remain project-specific. Keep measurements, device guarantees and tentative engineering budgets separate.

## Findings

- <a id="f1-1"></a>**F1.1** (claim) (decision: SPI pinout) [Board schematic](https://raw.githubusercontent.com/mole99/qspi-pmod/250aee2c4e1e92606529e1285b97740970104465/qspi-pmod.pdf) p. 1 names CS0, SD0/MOSI, SD1/MISO, SCK, SD2, SD3, CS1, CS2; [TT guide](https://tinytapeout.com/guides/configure-flash-qspi-pmod/) gives the same order. Hence OE=FB/idle=F1 in plain mode. v2.0 BOM says “W25Q128JVSIQ” and “W25Q128JVSIM”; v2.1+ consistently SIM. Rev 2.2 BOM/schematic “10k” differs from README “1k”. Check package and board, not just listing.
- <a id="f1-2"></a>**F1.2** (claim) (decision: flash framing) [Winbond](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf) Fig. 14 specifies `03h`, 24-bit address, rising-edge input, falling-edge output, sequential bytes without dummy clocks. [TT guide](https://tinytapeout.com/guides/configure-flash-qspi-pmod/) also reads with three address bytes and zero dummy bytes. Word endianness is the assembler's contract.
- <a id="f2-1"></a>**F2.1** (claim) (decision: supported RAM) [Board schematic](https://raw.githubusercontent.com/mole99/qspi-pmod/250aee2c4e1e92606529e1285b97740970104465/qspi-pmod.pdf) identifies APS6404L-3SQR-SN, [AP Memory](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf) pp. 7, 23 identifies standard vs extended grades. `03/02` use 8+24+8 bits for one byte; 8 µs and 4 µs apply to different grades, not arbitrary voltage choices. External links identify the design population, not a particular workshop unit.
- <a id="f2-2"></a>**F2.2** (claim) (decision: RAM burst schedule) (one source: only AP Memory guarantees device electrical parameters) [Datasheet][ram] pp. 10, 23: “tCHD > tACLK+tCLK” recommended after reads. Proposed SCK 10 MHz, CS asserted at 0, rises at 0.05…3.95 µs, falls at 0.10…4.00 µs; release CS at 4.10 µs, next select ≥4.20 µs. 150 ns final hold, 100 ns recovery, 3.90 µs nominal CS-low margin **on SN only**. 50 ns half-period minus 5.5 ns RAM delay leaves 44.5 ns for other delays/setup. This is a schedule, not a measured path. Keep clock running whenever selected.
- <a id="f2-3"></a>**F2.3** (claim) (decision: initialization before LD/ST) (one source: the part maker defines the power-up sequence) [AP Memory][ram] pp. 8, 18, 23 calls for 150 µs power-up wait and user RESET (66 then 99); wait ≥50 ns after reset. Define CPU or host ownership before freezing the design. Do not power-cycle at each CPU reset.
- <a id="f3-1"></a>**F3.1** (decision: workflow compatibility) [c ref](https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26c) and [d ref](https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26d) resolved to the same SHA df73a1e7b52e940423ff55f9354b2b8140d38cb7. A [different submitter's workflow](https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/.github/workflows/gds.yaml) used d. Same code does not establish same label authorization; support-tools defaults to main, so record the actual dependency set.
- <a id="f3-2"></a>**F3.2** (claim) (decision: sign-off coverage) [GF configuration](https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech.py) lists nine STA corners; [integrated design][integrated] has per-corner results and [submitter config](https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/src/config.json) explicitly enables wildcard violation checks. Compare final metrics per corner; verify constrained paths. GF CI [precheck][precheck] includes KLayout and separate antenna check, excludes density (later fill); the template harden's disabled KLayout deck is not CI precheck. `GATES=yes` is functional, not SDF.
- <a id="f4-1"></a>**F4.1** (claim) (decision: calibration) (one source: the PDK publisher defines the cell footprint; LEF/Liberty are distinct artifacts, not vendors) [`dffq_1` Liberty][dff] gives 63.6608 µm². Compare actual cell variants and support logic after hardening an observable registered design. Do not multiply this number by state bits to infer total placed area.
- <a id="f5-1"></a>**F5.1** (claim) (decision: retain 1x1 baseline) [SAP's manifest](https://github.com/navneetprasad1311/ttgf180-8bitcomputer/blob/d01698d87ac8e777d2383236f59a4ebafa14e362/info.yaml) and [published shuttle stats](https://github.com/TinyTapeout/tinytapeout-gf-26a/blob/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bitcustomcomputer/stats/metrics.csv) show one feasible 8-bit example, not our cell budget. Other comparisons and their limitations above. No architectural cuts justified solely by an analogy.
- <a id="f6-1"></a>**F6.1** (claim) (decision: fresh fetch and indexed header) [Indexed TT RTL](https://github.com/jk2102/tt06-csit-luks/blob/218072f2d4ca4355cd5866f95912e9215452d2cc/src/spi_flash/spi_flash.v) selects command/address bits; [PicoSoC](https://github.com/YosysHQ/picorv32/blob/100e421be0aa5fb130b6e4f532d15fc7d1a03f02/picosoc/spimemio.v) restarts a stream on non-sequential CPU requests. Fresh `48N` vs streaming `32+16N` SCK for N sequential 16-bit words; choosing not to shift headers saves potential state, not wire time. Stop/restart stream on PC wrap if later implemented.
- <a id="f7-1"></a>**F7.1** (decision: verification boundary) [cocotb](https://docs.cocotb.org/en/stable/timing_model.html) and [SPI BFM](https://github.com/tenstorrent/tt-oca-harness/blob/1e8bb574750923ebce7f726ad69022e5ba448e9a/hw/common/dv/vip/ocah_spi_vip/cocotb/ocah_sep_spi_flash.py) support a pin-only responder/monitor. Pair [taken/not-taken tests][beq] with a hand-derived oracle; use [STA][sta] for timing. None are external golden smolcpu vectors.

### Round 2: conditions on the recommendations

- <a id="f8-1"></a>**F8.1** (claim) (decision: cold-start ownership) [AP Memory](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf) p. 8 requires 150 µs after VDD stabilizes and user RESET; recommends CS track VDD, SCK and **all four data nets low during the ramp/wait**. This is distinct from **normal** SPI idle with SD2/3 high. A script running after boot cannot guarantee ramp levels. Recommend host-owned cold init on the bench: qualify ramp/bias first, then issue separate RAM-A `66`, `99` frames with no intervening command. [Zephyr driver](https://github.com/zephyrproject-rtos/zephyr/blob/fd3e8135dc0a70df86397f514b91455da911a3c2/drivers/memc/memc_mspi_aps6404l.c) separately corroborates the frame sequence. Propose 100 ns CS high between and after commands; 50 ns minimum after `99`, not after `66`. Return RAM to single SPI; [TT guide][guide] describes ROM/host bus ownership. Do not try to drive pins against a selected CPU in reset. Host owns cold init; CPU warm reset need not reset the RAM chip. Host ownership confirmed in ADR 0002.
- <a id="f8-2"></a>**F8.2** (claim) (decision: shared-bus release) [Winbond](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf) PDF pp. 62, 65–66: 20 µs minimum to first select, 7 ns max output disable, 10 ns read deselect, 3 ns select setup; [AP Memory](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf) p. 23: 5.5 ns max disable, 18 ns burst recovery, 2.5 ns select setup. Proposed 100 ns both selects high in both directions, then 50 ns to first SCK rise; check at the connector. Do not copy the guide's long RAM test bursts.
- <a id="f9-1"></a>**F9.1** (decision: timing proof for forwarded clock) With an inverted forwarded clk, CPU↑ launches MOSI/SCK↓, CPU↓ captures MISO/SCK↑. Arm and disarm only in forwarded-clock low phase with a characterized gate or demonstrated enable hold; never mask with raw reset/CS. [OpenSTA SDC](https://github.com/The-OpenROAD-Project/OpenSTA/blob/e2115821206855472602ab60bb0197f88d309ed0/sdc/Sdc.tcl) generated-clock edges `{2 3 4}` describe this phase; [AP](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf) launches on SCK↓. In a separate 100 ns board-mode STA analysis of the routed design, constrain min/max fall-referenced return and rise-referenced output delays. Account for clock outbound + RAM valid + MISO inbound exactly once; 44.5 ns nominal remaining is **not slack**. Confirm half-cycle paths in both directions plus enable checks, CDC exceptions, unconstrained endpoints, bus turnaround and first/last edge. The original study proposed 20 ns for implementation. [ADR 0003](adr/0003-board-clock-implementation-target.md) now sets 100 ns, with 20 ns retained only for characterization; even at 100 ns generic I/O delays are not board-mode SPI constraints.
- <a id="f10-1"></a>**F10.1** (decision: effective violation policy) TT [tech settings](https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech.py) choose analyzed corners; [LibreLane checker](https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/steps/checker.py) separately filters errors vs warnings and may warn on missing metrics. Capture resolved config/build versions and require actual per-corner values, not a checker badge.
- <a id="f11-1"></a>**F11.1** (claim) (decision: calibration comparison) (one source: PDK publisher defines both views) [LEF](https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/cells/dffq/gf180mcu_fd_sc_mcu7t5v0__dffq_1.lef) `SIZE 16.24 BY 3.92` equals [Liberty][dff] 63.6608 µm². Installed node manifest names SCL `5641d172…`, open_pdks harden `54435919…`; precheck `e8daeda7…`. Record what the actual run consumes. Drive distinct flop D inputs, expose all outputs so flops survive optimization; compare Yosys mapped histogram vs final post-CTS count, actual macro dimensions, multiplier per type, core bbox and physical-only exclusions. Prior single-tile stats confirm the denominator; 0p2 discrepancy is in the numerator, not core or count. Avoid using it to calibrate this project.

### Round 3: closure plan

- <a id="f12-1"></a>**F12.1** (claim) (decision: shared SPI timing envelope) [Winbond](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf) PDF pp. 64–66 specifies 50 MHz max for `03`, clock low to valid 6 ns and hold 1.5 ns under 30 pF test load, data setup/hold 1/2 ns. At 10 MHz nominal MOSI launch on CPU↑/SCK↓ and read capture next CPU↓/SCK↑, flash leaves **44 ns**, RAM **44.5 ns** per [AP](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf). Neither is slack. At a 45 ns half-phase they become 39 and 39.5 ns. Check common MOSI setup/hold ≥2/2 ns. Winbond pulse floor uses 45% of the period at its max clock, not necessarily 45% of the running clock; use 45–55 ns as a project envelope. Leave optional CK/22 pF link open and verify the actual load (RAM system limit 15 pF).
- <a id="f12-2"></a>**F12.2** (decision: warm reset versus interrupted access) [AP](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf) Fig. 9 defines complete writes, not partial-byte atomicity; [Winbond](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf) Fig. 14 terminates reads by deselect. Keep CPU synchronous reset as agreed. For an orderly warm reset/deselection assert boundary halt first, keep clock running through a verified worst-case instruction+sync+recovery bound, **then** reset. A single observation of both CS high is not proof of a halt. Arbitrary reset aborts an in-flight frame: monitor legal electrical edges and turnaround, discard partial read, do not require a complete frame or guarantee interrupted store data. If every reset must finish every frame, drain-before-idle would require a different reset contract.
- <a id="f13-1"></a>**F13.1** (decision: board handoff) (one source: only Tiny Tapeout maintains the applicable board API, mux and guide) With host drivers off, [TT guide](https://tinytapeout.com/guides/configure-flash-qspi-pmod/) uses chip ROM (bidirs all inputs). After cold qualification/initialization, program byte offset 0 and compare full readback. Deactivate host SPI/PIO, clear all eight host drivers/pulls, `tt.uio_oe_pico.value=0`; only then select CPU under reset, apply `tt.clock_project_PWM(10_000_000)` and sample reset before releasing it. Audit firmware auto-configuration; [board API](https://github.com/TinyTapeout/tt-micropython-firmware/blob/15ba5ced7aae7746ea2f9004cb412109c9fe9c83/src/ttboard/demoboard.py) and [shuttle wrapper](https://github.com/TinyTapeout/tt-multiplexer/blob/aab1e278ef8e10eaa78b30369438c86107d02a8b/rtl/tt_user_module.v.mak) distinguish board ownership from CPU OE. Reverse only at verified halt/idle: select ROM before host drives. `ena` is selection, not a transaction pause, and reset CPU outputs are not high impedance. Confirm physical carrier and matching firmware pin map.
- <a id="f14-1"></a>**F14.1** (claim) (decision: explicit per-corner exit criteria) Installed LibreLane 3.0.14 PDK compatibility defaults `TIMING_VIOLATION_CORNERS=["*tt*"]`, hold overrides `["*"]`; [checker](https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/steps/checker.py) plus [TT corner list](https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech.py) imply setup errors on three TT views, hold on all nine absent overrides. Missing metrics may warn. Base SDC 20%-of-20 ns blanket I/O delays are 4 ns against CPU clk, not board SCK. Read merged config and reports for this run. Installed GF gates include latch-based `icgtp_1` (disabled low) and `icgtn_1` (disabled high): choose polarity/inversion deliberately, verify mapped cell and enable timing, and provide functional RTL simulation without changing portable CPU semantics.

Paper budget, not synthesis: GPRs 32 + PC 12 + Z/C 2 + OUT 8 + ui synchronizers 16 = **70 bits** before instruction/control. A 16-bit instruction receive/hold register gives 86; a six-bit count spanning 0–47 gives 92. A candidate 8-bit RAM RX buffer, 2–4 FSM bits, MOSI and burst enable bring the illustrative sum to 104–106; address snapshot, phase, holding registers, reset style and sharing can change it. This enumerates the ~120-flop hypothesis without making it an area claim. Compare actual histogram and usable core; 1,000–1,300 gates ≠ a mapped-cell limit and ~70% is not `PL_TARGET_DENSITY_PCT`.

## Checks

A fresh researcher reread the primary sources (2026-12-06). Confirmed: F1.1 v2.2 pin order/OE/normal idle; F1.2 flash frame and derived 48 clocks; F2.1 SN vs X-SN limits and RAM frame; F2.2 device limits and **arithmetic only** for 4.10 µs normal pulse, 150 ns tail and 3.90 µs margin; F8.1 150 µs startup and reset sequence; F12.1 flash/RAM timing figures, with 45–55 ns a project envelope rather than a vendor guarantee; F4.1 `dffq_1` LEF and Liberty footprint; F3.2 nine configured corners; F5.1 SAP precedent only. Not independently rechecked: other prior-design rows, historic BOM differences, or ancillary precheck details. No connector, area, slack or instruction latency of this CPU measured.

Final review clarifications: for min input delay use early outbound/return plus RAM tKOH ≥1.5 ns after SCK falling during successive data bits ([AP][ram] p. 23), not the deselect high-Z max. Arbitrary reset at the next CPU↑ can give just 50 ns after the last SCK↑, below the recommended >105.5 ns read tail; no such tail guarantee under abort. Verify the reset behavior and exclude aborts only from the *normal completion* assertions. Test reserved suboperations in groups 0 and 6, not only unallocated primary nibbles; assembler emits zero in unused fields of valid ops, while hardware may ignore them. For the versioned GF default definitions, SDC and both ICG Liberty functions see the last source group; run config is authoritative. For U1 SIM/SIQ discrepancy and R1–R3 CS pull-ups see v2.0/v2.1/v2.2 BOMs and board README in the first and last hardware source groups.

Follow-up independent check: **confirmed** the exact imported GF26d SHA and run, Verilog manifest and c-tag workflow (F19.2); the independent reviewer could not reopen the raw historical job log (F19.3). **Confirmed** both current action refs and the Docs default and invocation (F18.1/F18.4), and **confirmed** the v2.2 reference map and 10 kΩ design value (F17.1/F17.2). **Confirmed by OCR** the RAM 150 µs, 200 mV, 8/4 µs limits and the characterized flash 20 µs and 5 ms windows (F20.1/F20.2), with the conditions stated below. Nothing checked establishes fitted hardware or final portal acceptance.

## Added 2026-12-06: Public confirmation of the GF26d workshop kit and CI workflow

**Scope.** Follow-up for #3/#4, not CPU-fit research; the prior-design area table above remains unchanged. The pertinent precedents here are exact imported revisions and runs rather than equivalent circuits. All findings and new sources were read on 2026-12-06.

| Option | Area / speed / pins | Effort | Risk and evidence |
|---|---|---|---|
| Keep the official GF template's `@ttgf26c` refs | No intentional design change | None for refs | Both RTL and Wokwi import precedents exist; final CI and the portal still need their own checks. |
| Use consistently `@ttgf26d` refs, only with approval | Same action code at lookup; no intended pin change | Small workflow edit and rerun | Aligns the labels with the destination; support-tools provenance is separate. |
| Continue design work against the documented reference PMOD | No pin change | Keep a post-delivery checklist and track acceptance of reference-only assumptions | Cannot qualify shipped hardware or timing; existing agreement about physical verification is not superseded. |

**Recommendation.** Treat the existing GF template as the reference, not a reason to migrate solely on the label mismatch. Check actual Pages setup read-only and retain exact action, tools and project revisions when CI runs. Preserve the logical PMOD pinout provisionally. Do not treat the reference board mapping as an as-built check.

- [ ] Passing GDS and Docs Actions for the revision submitted, per the [workshop submission guide](https://tinytapeout.com/guides/advanced-workshop/submit-your-design/); verify CI precheck and viewer on that revision. Pages must publish from GitHub Actions, per the [TT FAQ](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part).
- [ ] Qualify the fitted hardware and handoff separately; [ADR 0002](adr/0002-memory-startup-and-reset.md) handles reset and ownership, and the [timing plan](spi-board-timing.md) covers actual routed and board delays. The existing #7 tests cover flash only, not RAM or physical SPI timing.
- [ ] For cold flash programming of the reference W25Q128JV, verify the flash's `/CS` supply tracking and make sure the reviewed host procedure respects the characterized 20 µs first-select and 5 ms first-write windows from VCC minimum (Winbond pp. 13, 62; F20.2). The RAM's 150 µs wait is not a substitute for the flash write delay. Confirm limits for the fitted part before use.

### Follow-up findings from round 1

- <a id="f15-1"></a>**F15.1** (decision: keep kit identity unverified) (one source: TT is the only public source found linking the event to this shuttle). The [official SUTD workshop report](https://tinytapeout.com/news/vensa-singapore/) says “Their designs will be part of the TTGF26d shuttle,” but does not identify the attendee package or promised carrier and PMOD. The [standalone store catalog](https://store.tinytapeout.com/) lists a QSPI Pmod; the [museum listing](https://www.marinabaysands.com/museum/programmes/in-the-ether.html) is for a separate event. Neither is this kit's bill of materials.
- <a id="f16-1"></a>**F16.1** (decision: workflow policy) (one source: only TT publishes its own submission requirements). The [submission guide](https://tinytapeout.com/guides/advanced-workshop/submit-your-design/) calls for “Passing GDS and Docs Actions” and a specific revision. The [official template at the project base](https://github.com/TinyTapeout/ttgf-verilog-template/blob/e0d770f2c5683019858465324f6a4c36e94504db/.github/workflows/gds.yaml) uses `@ttgf26c`; the [GF26d shuttle config](https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/config.yaml) says `gf180mcuD`, not a workflow-tag policy. No public rule requiring `@ttgf26d` or guaranteeing acceptance of every `@ttgf26c` RTL submission was found.
- <a id="f17-1"></a>**F17.1** (decision: keep provisional normal SPI map) The [v2.0](https://github.com/mole99/qspi-pmod/blob/ea69313215c68641fb56a656f23a4526bcdb8d29/qspi-pmod.kicad_sch), [v2.1](https://github.com/mole99/qspi-pmod/blob/0a7106c03cd6aee94e0db79100c9c3fa797b0b50/qspi-pmod.kicad_sch) and [v2.2](https://raw.githubusercontent.com/mole99/qspi-pmod/250aee2c4e1e92606529e1285b97740970104465/qspi-pmod.pdf) reference designs match the logical sequence `CS0, MOSI, MISO, SCK, SD2, SD3, CS1, CS2` on `uio[0]`–`uio[7]`. The [TT guide](https://tinytapeout.com/guides/configure-flash-qspi-pmod/) corroborates the mapping and single-lane operation. The project's normal `OE=FB`, `uio_out=F1` follow from that map and the agreed sidebands; neither demonstrates the MISO pad level or ramp behavior.
- <a id="f17-2"></a>**F17.2** (decision: no BOM-based claim about the shipped unit) (claim) The [v2.1/v2.2 design release notes and BOMs](https://github.com/mole99/qspi-pmod/releases) resolve the v2.0 SIQ/SIM BOM inconsistency toward JVSIM; [Winbond p. 77](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf) pairs `W25Q128JVSIM` with the `25Q128JVSM` marking (read by OCR), resolving the apparent disagreement with the generic TT guide. Reference RAMs are `APS6404L-3SQR-SN`. The old README's 1 kΩ pull-ups and v2.2 BOM's 10 kΩ refer to revision-dependent documentation; the release notes confirm the change. Neither says what is fitted to the user's unit.
- <a id="f18-1"></a>**F18.1** (decision: no forced action migration based on code) (one source: GitHub is authoritative for TT's Git refs). The [c ref](https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26c) and [d ref](https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26d) both returned `df73a1e7b52e940423ff55f9354b2b8140d38cb7`. The [action](https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/action.yml) defaults `tools-ref` to `main`; matching tags do not freeze support-tools. The [docs action](https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/docs/action.yml) defaults to `sky130A` unless `pdk` is supplied independently of GDS.
- <a id="f18-2"></a>**F18.2** (decision: Pages setup not a change to the viewer job) The [TT FAQ](https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part) says to set Pages Source to GitHub Actions; [GitHub](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages) documents `pages: write`, `id-token: write`, and the build dependency. The local viewer workflow already has them. No setting was changed.
- <a id="f19-1"></a>**F19.1** (decision: label mismatch is not a universal GF26d blocker) Tiny Tapeout's [import #3](https://github.com/TinyTapeout/tinytapeout-gf-26d/pull/3) records [Mud's workflow commit](https://github.com/admud/tt-muds-first-wokwi/blob/c8ed174f0183140f0557580701946e5b540a33b5/.github/workflows/gds.yaml) and [successful artifact run](https://github.com/admud/tt-muds-first-wokwi/actions/runs/36079206984), `@ttgf26c`; [import #39](https://github.com/TinyTapeout/tinytapeout-gf-26d/pull/39) similarly records [Sasha's workflow commit](https://github.com/starspangledsky/tt-sashas-first-chip/blob/1b01324242712b992080a65224600f8f8fedac49/.github/workflows/gds.yaml) and [run](https://github.com/starspangledsky/tt-sashas-first-chip/actions/runs/45361045397), also `@ttgf26c`. These are Wokwi designs. The [Le Poisson Steve RTL import](https://github.com/TinyTapeout/tinytapeout-gf-26d/commit/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3), [workflow](https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/.github/workflows/gds.yaml) and [run](https://github.com/tanyanquan/tt-yqs-tiny-tapeout/actions/runs/47360096698) use `@ttgf26d`. Import shows precedent; it is not a guaranteed portal decision, byte-for-byte artifact comparison, nor historical tag-to-SHA proof.
- <a id="f20-1"></a>**F20.1** (decision: no physical sign-off from reference documents) (claim, read by OCR) The [ETR reference schematic](https://raw.githubusercontent.com/TinyTapeout/tt-demo-pcb/bbf3dd1f771d5aed249b07ddf130b3ddc8261d60/doc/tt-etr-dbv3.pdf) corroborates the BIDIR wiring, not the delivered carrier. [AP Memory pp. 8, 18, 23](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf) specifies ramp tracking, 150 µs after stable supply, separate `66`/`99`, and differing 8/4 µs CS limits for standard/extended grade. [Winbond](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf) independently specifies its own supply-tracking and serial timing limits, not AP's. TT's [published GPIO measurements](https://tinytapeout.com/specs/gpio/) are for earlier silicon, not the actual GF path. Keep ramp, host release, load, and min/max board delays open.

### Follow-up findings from round 2

- <a id="f19-2"></a>**F19.2** (decision: keep existing GDS action label without assuming final acceptance) **SAP-2 8-bit CPU gives an exact Verilog RTL precedent.** The [merged GF26d import PR #157](https://github.com/TinyTapeout/tinytapeout-gf-26d/pull/157) and [official import record](https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/1975ca7379ef951e285671f950bfb75f4b8d9576/projects/tt_um_khkhiu_sap_cpu/commit_id.json) identify commit `73438974e2bbd53f6303325d13c14341e1a1a258` and run `46818632965`. The separate author's [Verilog source](https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/blob/73438974e2bbd53f6303325d13c14341e1a1a258/src/project.v) and [workflow at that same commit](https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/blob/73438974e2bbd53f6303325d13c14341e1a1a258/.github/workflows/gds.yaml) show clocked RTL and `@ttgf26c` with `pdk: gf180mcuD`; [GitHub Actions](https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/actions/runs/46818632965) shows the successful run and `tt_submission` artifact. This is recorded import to GF26d, not evidence of a universal policy or smolcpu acceptance.
- <a id="f18-3"></a>**F18.3** (decision: prepare Pages and investigate explicit Docs PDK separately from tag) The local [GDS workflow](../.github/workflows/gds.yaml) explicitly sets `pdk: gf180mcuD` on GDS, `needs: gds` on precheck, GL and viewer, and both Pages permissions. The separate [Docs workflow](../.github/workflows/docs.yaml) does not override the [action's `sky130A` default](https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/docs/action.yml). [The repository API](https://api.github.com/repos/starhopp3r/smolcpu), read 2026-12-06, returned `has_pages: false`. The [base GDS run](https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825760/jobs) has success for GDS, precheck and GL but failure for viewer; the [base Docs run](https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825797/jobs) failed. These are for template-base `4178203d1823306958c277f8ac18edd3df71c9b6`, not the current work. Earlier read-only CLI log retrieval returned [base GDS job 145899741114](https://api.github.com/repos/starhopp3r/smolcpu/actions/jobs/145899741114/logs), [precheck 145901005558](https://api.github.com/repos/starhopp3r/smolcpu/actions/jobs/145901005558/logs), [viewer 145901005559](https://api.github.com/repos/starhopp3r/smolcpu/actions/jobs/145901005559/logs) and [Docs 145899740877](https://api.github.com/repos/starhopp3r/smolcpu/actions/jobs/145899740877/logs): `PDK: gf180mcuD` for the first three, `PDK: sky130A` for Docs. Docs said `Please fill in the 'pinout' section` and reported missing `How it works` and `How to test`; not a demonstrated PDK-caused failure. The retained local researcher transcript `.tapeloop/runs/20261206-035411-303-subagents/3-researcher.jsonl` has the CLI excerpts (lines 1275, 1480, 2031), including `Collecting librelane==3.0.14` and support-tools checkout `53ac72e47ea11d042505263ca35e0a7683d12a86`; later direct log requests were forbidden, as noted below.
- <a id="f20-2"></a>**F20.2** (decision: keep power-ramp qualification distinct from logic idle) (claim, read by OCR) The [AP Memory reference](https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf#page=8) asks CE# to track VDD within 200 mV during ramp and to remain inactive through at least 150 µs after VDD stabilizes, with all data lines and SCK low. The independent [Winbond reference](https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf#page=13) says `/CS` must track VCC on power-up until VCC-min plus the `tVSL` interval is reached, and during power-down. PDF p. 62 gives 20 µs to first `/CS` low and 5 ms before a write (characterized only). These are supply-relative requirements during ramp, not the stable-supply logic-high idle of spec Timing. The first-read and write windows are distinct; neither proves compliance on a fitted board.
- <a id="f15-2"></a>**F15.2** (decision: do not assume GF carrier variant) The official [breakout repository](https://github.com/TinyTapeout/breakout-pcb) lists `breakout-dip-gf` and `breakout-gf-cob`. The [Vensa site](https://vensa.si/) mentions Tiny Tapeout but no kit BOM or breakout revision; the [TT workshop report](https://tinytapeout.com/news/vensa-singapore/) still does not guarantee either. Only shipment-specific documentation or inspection can identify the actual parts, configuration and voltage.

### Follow-up findings from round 3

- <a id="f19-3"></a>**F19.3** (decision: verify RTL provenance, not just repository language) The [exact imported manifest](https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/blob/73438974e2bbd53f6303325d13c14341e1a1a258/info.yaml#L7-L17) lists `language: Verilog` and `source_files: project.v`. At the logged support-tools checkout `01145c35bd99e27b4b7499883aca2d238b9b8077`, [`project_info.py`](https://github.com/TinyTapeout/tt-support-tools/blob/01145c35bd99e27b4b7499883aca2d238b9b8077/project_info.py) and [`project.py`](https://github.com/TinyTapeout/tt-support-tools/blob/01145c35bd99e27b4b7499883aca2d238b9b8077/project.py) select declared sources for Verilog and fetch generated sources only for Wokwi. The independent project's [job log](https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/actions/runs/46818632965/job/143246475784), read via `gh`, records the `@ttgf26c` resolution to `df73a1e7b52e940423ff55f9354b2b8140d38cb7` (CLI log line 33), `project.v:166` synthesized under `tt_um_khkhiu_sap_cpu` (line 1291), and finalized `tt_submission` artifact `15574925996` (line 12917).
- <a id="f18-4"></a>**F18.4** (decision: explicit GF Docs input is a manifest-check alignment, not a GDS or timing change) The [Docs action at the resolved commit](https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/docs/action.yml) runs `tt_tool.py --check-docs --pdk ...`. At the historical support-tools checkout `53ac72e47ea11d042505263ca35e0a7683d12a86`, [`tt_tool.py`](https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tt_tool.py) passes that PDK to [`project_checks.py`](https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/project_checks.py), which loads `tech/{pdk}/tile_sizes.yaml` for manifest validation and checks Markdown separately. The [base config](https://github.com/starhopp3r/smolcpu/blob/4178203d1823306958c277f8ac18edd3df71c9b6/src/config.json) sets `CLOCK_PERIOD: 20`, with no explicit corner filter; the base GDS log records LibreLane 3.0.14 and gf180mcuD, consistent with the [pinned GDS action](https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/action.yml). The current worktree sets 100 ns and has not run CI. The executed base job and published action are distinct evidence for resolved behavior versus defaults.

### Publication gaps

Not published in the [SUTD report](https://tinytapeout.com/news/vensa-singapore/) or the [TT store](https://store.tinytapeout.com/): a carrier/PMOD BOM or revision guarantee for this attendee's workshop bundle. Purchase/kit documentation or physical delivery could settle this; no organizer was contacted. The store product views and app listings did not expose further details to the reader.

Not published in the [submission guide](https://tinytapeout.com/guides/advanced-workshop/submit-your-design/) or [official shuttle config](https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/config.yaml): a server-side workflow tag/provenance acceptance rule. The repository imports provide observable precedent. A site rule or an actual result for the final project revision would settle the remaining policy gap.

Not published in retrievable base-run evidence: installed PDK/SCL revisions and the effective base-run setup and hold corner filters. The [GDS jobs API](https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825760/jobs) publishes outcomes, not resolved configuration. The [artifact listing](https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825760/artifacts) shows `GDS_logs` but the ZIP request was unauthorized; direct job-log requests were forbidden in the follow-up track. Capture the resolved config, timing summary, and PDK/tool revisions in the final run rather than substituting local defaults.

## Follow-up pass

This was a Deep run: three gathering rounds and an independent check instead of a separate Quick/Standard follow-up pass. Rounds 2 and 3 verified the exact Verilog import and the Docs PDK behavior; see F18.3–F18.4 and F19.2–F19.3.

## Conflicts with what we agreed

Cold ramp vs always-high SD2/3: AP p. 8 recommends all data lines low during power-up; the normal SPI pin agreement cannot apply through the ramp. User confirmed host-owned cold initialization with physical ramp qualification and unchanged selected-operation OE. User also kept immediate synchronous reset; orderly reset requires a verified boundary halt, arbitrary abort does not guarantee the read tail or an interrupted write. Recorded in ADR 0002. SCK is not the run clock: 5 MHz SCK was a risk example, not an agreement. The actual fitted grade remains to be confirmed.

## Open questions

Not published: the [shuttle app](https://app.tinytapeout.com/shuttles/ttgf26d) and [official submission guide](https://tinytapeout.com/guides/advanced-workshop/submit-your-design/) do not establish c-tag authorization. Obtain an organizer ruling or separately approve a d-labelled workflow. Same SHA is not policy.

Not published: the [board schematic][board] and [TT guide][guide] cannot identify the user's physical unit, actual ramp levels, loading or I/O delays. Inspect the markings, continuity and jumpers and measure the connector. Implement ADR 0002; do not promise safe arbitrary hot insertion. Routed margins and CPU fit need this project's own calibration/CPU runs. Default checker filter resolution and flash-specific I/O constraints should be checked before freezing sign-off.

## Unresolved

No public source verified the user's exact carrier/PMOD kit, as-built timing and cold-start bias, guaranteed portal acceptance of this project's final revision, or the historical base run's fully resolved PDK/SCL revisions and corner filters. The dated follow-up's publication gaps and the board-mode timing plan list what would settle each. These gaps do not erase the documented SPI mapping or the exact GF26d RTL import precedent.

## Angles left out

None; prior art, architecture, standards, limits, verification and pitfalls all covered.

## Documents not read

Tagged v2.0/v2.1 schematic PDF URLs and Arctic0's pinned upstream config/manifest returned 404; tagged BOMs and shuttle manifest available. TT store pages yielded no useful part data; Mouser part detail failed. The shuttle app did not expose a readable policy page. OpenROAD-hosted STA link failed; primary OpenSTA README used instead.

## Method

Deep, round 1: seven tracks, 33 searches, 75 reads, 64 distinct sources from 24 origins; 8 documents, 10 failed reads, 6 refused at budget. 49 of 300 run credits used; 251 cap credits left. Initial gathering 13 minutes. Reviewer found 11 decision-relevant gaps. Round 2: four tracks on startup/turnaround, board-mode STA, corner/policy evidence and calibration; three completed, calibration straggler contributed verified LEF/Liberty and PDK metadata before cancellation. Round 2 review found six gaps. Round 3: flash vs RAM electrical bounds and reset, board handoff, actual GF checker defaults and gate candidates. Two tracks completed; the third contributed checker and cell findings before cancellation. Round 3 reviewer identified five remaining points: RAM min-delay, reset-aborted read termination, GF default and ICG citations, invalid suboperations, and revision-specific BOM references. Clarifications recorded under Checks; the reviewer supports testing the baseline, not claiming fit. Stop reason: the 3 rounds are done. Final: 14 tracks (7+4+3), 45 searches, 156 reads, 87 distinct sources from 27 origins, 11 documents, 11 failed reads, 15 refusals, 12/12 check steps, ~35 min. 67 of 300 credits used; 233 run-cap credits left. Device electrical guarantees have a single manufacturer source; an independent driver, different board document or prior layout can corroborate usage but not those guarantees.

The workshop/CI follow-up ran three rounds (6+3+2 tracks), 29 searches and 145 reads, 103 distinct sources from 15 origins, 8 documents, 14 failed reads, 23 budget refusals and a 12-step check. About 22 minutes; 98 credits used, 202 of the 300 run-cap credits left. Stop reason: the 3 rounds are done. After round 1 the reviewer asked for an exact RTL import, resolved CI settings, clearer ramp criteria and reconciliation of the 20/100 ns wording. After round 2 it asked for the Verilog synthesis provenance and what Docs PDK controls. In round 3 the reviewer found that the exact import plus synthesis log is enough for precedent (not a guarantee); the last two report gaps were base CI log traceability and the flash write window, addressed in the follow-up. Portal policy, fitted kit and base-run PDK revision/corner filters remain publication gaps.

## Sources

Every address below was read **2026-12-06**. Grouped by research question; a storefront was read but yielded no substantive board evidence.

### PMOD revision and flash framing — read 2026-12-06
- https://tinytapeout.com/guides/configure-flash-qspi-pmod/
- https://github.com/mole99/qspi-pmod
- https://store.tinytapeout.com/products/QSPI-Pmod-p716541602
- https://raw.githubusercontent.com/mole99/qspi-pmod/c06702a2c5fb924d304c804a2bb8bf69d5418f22/qspi-pmod.pdf
- https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf
- https://github.com/mole99/qspi-pmod/releases
- https://github.com/mole99/qspi-pmod/releases/download/v2.2/bom.csv
- https://github.com/mole99/qspi-pmod/blob/ea69313215c68641fb56a656f23a4526bcdb8d29/qspi-pmod.kicad_sch
- https://github.com/mole99/qspi-pmod/releases/download/v2.1/bom.csv
- https://github.com/mole99/qspi-pmod/releases/download/v2.0/bom.csv
- https://github.com/mole99/qspi-pmod/blob/7c2eba639f0943fcee50f377f3496cd3a7a1eb56/README.md
- https://github.com/mole99/qspi-pmod/blob/ea69313215c68641fb56a656f23a4526bcdb8d29/README.md

### RAM grade and waveform — read 2026-12-06
- https://github.com/TinyTapeout/awesome-tinytapeout-pmods
- https://raw.githubusercontent.com/mole99/qspi-pmod/250aee2c4e1e92606529e1285b97740970104465/qspi-pmod.pdf
- https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf
- https://tinytapeout.com/specs/memory/
- https://tinytapeout.company.site/products/QSPI-Pmod-p716541602
- https://www.apmemory.com/en/product/iotram

### Shuttle and sign-off workflow — read 2026-12-06
- https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26c
- https://api.github.com/repos/TinyTapeout/tinytapeout-gf-26d/commits/HEAD
- https://github.com/TinyTapeout/tinytapeout-gf-26d
- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/action.yml
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/config.yaml
- https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/.github/workflows/gds.yaml
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/.github/workflows/verification.yaml
- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/precheck/action.yml
- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/gl_test/action.yml
- https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26d
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/projects/tt_um_tanyanquan_le_poisson_steve/stats/metrics.csv
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/BUILDING.md
- https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/src/config.json
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech.py
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/precheck/precheck.py
- https://api.github.com/repos/librelane/librelane/commits/3.0.14

### Prior CPUs and published statistics — read 2026-12-06
- https://github.com/TinyTapeout/tinytapeout-gf-26b/blob/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_spi_cpu_top/stats/metrics.csv
- https://github.com/TinyTapeout/tinytapeout-gf-0p2/blob/4150e9654790addc851ad2e6db8d7b6d9663e6ff/projects/tt_um_spi_cpu_top/stats/metrics.csv
- https://github.com/TinyTapeout/tinytapeout-gf-26b/blob/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_4b_accumulator_cpu/stats/metrics.csv
- https://github.com/TinyTapeout/tinytapeout-gf-26b/blob/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_Arctic0/stats/metrics.csv
- https://github.com/TinyTapeout/tinytapeout-gf-26a/blob/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bit_risc_cpu/stats/metrics.csv
- https://github.com/cyrilprasannarajp/tt_MS_Engg_Clg_SPI/blob/343e0e95b784eeae786eb8e2c3c48628adae0d0f/info.yaml
- https://github.com/hofi505/risc-v-tt26a/blob/5a70ced955ad0e710997d317c1afcaa56065de65/info.yaml
- https://github.com/Cambridge-CIT-ASIC-Tapeouts/ttgf-4b-accumulator-cpu/blob/928fa3e913200ca5c8aa30d02dbc33a46959ad55/info.yaml
- https://github.com/Sheffield-Chip-Design-Team/SPI-CPU-Final/blob/3aeeb62e81a5e1cb4311aa5932b03603e4719786/info.yaml
- https://github.com/TinyTapeout/tinytapeout-gf-26b/blob/8c92b24e237fd724e4f4af38bcd777ad012159f4/projects/tt_um_Arctic0/info.yaml
- https://github.com/jalperdev/tt-chip-design-nucleo/blob/2c633702b2ba747080109e4485fe478e3ae65407/info.yaml
- https://github.com/navneetprasad1311/ttgf180-8bitcomputer/blob/d01698d87ac8e777d2383236f59a4ebafa14e362/info.yaml
- https://github.com/TinyTapeout/tinytapeout-gf-26a/blob/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bitcustomcomputer/stats/metrics.csv
- https://github.com/TinyTapeout/tinytapeout-gf-26a/blob/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_wokwi_465731481873367041/stats/metrics.csv

### Cell library and calibration — read 2026-12-06
- https://api.github.com/repos/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/git/trees/5641d172662a7d9086e5b99c5d54506c05e65cee
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech/gf180mcuD/tile_sizes.yaml
- https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/cells/dffq/gf180mcu_fd_sc_mcu7t5v0__dffq_1.lef
- https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/README.rst
- https://api.github.com/repos/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/contents/cells/dffq?ref=5641d172662a7d9086e5b99c5d54506c05e65cee
- https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/cells/dffq/gf180mcu_fd_sc_mcu7t5v0__dffq_1__tt_025C_3v30.lib

### Sequencer architecture — read 2026-12-06
- https://github.com/thecharge/sndv-hdl/blob/7bd2a996d8eac655f994f1ceee8754cc995dded8/cpu/rtl/nibble4_flash.v
- https://github.com/lfantoniosi/CoCoTANG/blob/5ae53148237d87f8ff3792c04511cf7e58e54d3b/fpga/src/memory/spi_flash_reader.v
- https://github.com/jk2102/tt06-csit-luks/blob/218072f2d4ca4355cd5866f95912e9215452d2cc/src/spi_flash/spi_flash.v
- https://api.github.com/repos/YosysHQ/picorv32/commits?path=picosoc/spimemio.v&per_page=1
- https://github.com/YosysHQ/picorv32/blob/100e421be0aa5fb130b6e4f532d15fc7d1a03f02/picosoc/spimemio.v

### Pin-level verification — read 2026-12-06
- https://docs.cocotb.org/en/stable/timing_model.html
- https://api.github.com/repos/riscv-software-src/riscv-tests/commits/master
- https://github.com/riscv-software-src/riscv-tests/blob/77a23fc344f6c89305c95d58aa4cf959f7d014b0/isa/rv64ui/beq.S
- https://github.com/tenstorrent/tt-oca-harness/blob/1e8bb574750923ebce7f726ad69022e5ba448e9a/hw/common/dv/vip/ocah_spi_vip/cocotb/ocah_sep_spi_flash.py
- https://github.com/The-OpenROAD-Project/OpenSTA/blob/e2115821206855472602ab60bb0197f88d309ed0/README.md

### Full-rate clock and constraints — read 2026-12-06
- https://github.com/The-OpenROAD-Project/OpenSTA/blob/e2115821206855472602ab60bb0197f88d309ed0/sdc/Sdc.tcl
- https://librelane.readthedocs.io/en/latest/reference/common_pdk_vars.html

### POR and turnaround — read 2026-12-06
- https://github.com/zephyrproject-rtos/zephyr/blob/fd3e8135dc0a70df86397f514b91455da911a3c2/drivers/memc/memc_mspi_aps6404l.c

### Portal and violation policy — read 2026-12-06
- https://api.github.com/repos/librelane/librelane/git/ref/tags/3.0.14
- https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/flows/classic.py
- https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/steps/checker.py
- https://tinytapeout.com/guides/advanced-workshop/submit-your-design/

### Physical area cross-check — read 2026-12-06
- https://raw.githubusercontent.com/TinyTapeout/tinytapeout-gf-0p2/4150e9654790addc851ad2e6db8d7b6d9663e6ff/projects/tt_um_spi_cpu_top/stats/metrics.csv
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech/gf180mcuD/def/tt_block_1x1_pgvdd.def
- https://raw.githubusercontent.com/TinyTapeout/tinytapeout-gf-26a/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bitcustomcomputer/stats/metrics.csv

### Host bus ownership — read 2026-12-06
- https://api.github.com/repos/TinyTapeout/tinytapeout-gf-26d/git/trees/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3
- https://api.github.com/repos/TinyTapeout/tt-micropython-firmware/commits/HEAD
- https://github.com/TinyTapeout/tt-micropython-firmware/blob/15ba5ced7aae7746ea2f9004cb412109c9fe9c83/src/ttboard/demoboard.py
- https://api.github.com/repos/TinyTapeout/tt-multiplexer/git/trees/aab1e278ef8e10eaa78b30369438c86107d02a8b?recursive=1
- https://github.com/TinyTapeout/tt-micropython-firmware/blob/15ba5ced7aae7746ea2f9004cb412109c9fe9c83/src/ttboard/project_mux.py
- https://github.com/TinyTapeout/tt-multiplexer/blob/aab1e278ef8e10eaa78b30369438c86107d02a8b/rtl/tt_mux.v
- https://github.com/TinyTapeout/tt-multiplexer/blob/aab1e278ef8e10eaa78b30369438c86107d02a8b/rtl/tt_user_module.v.mak

### Reset and connector loading — read 2026-12-06
- https://github.com/mole99/qspi-pmod/blob/250aee2c4e1e92606529e1285b97740970104465/README.md

### Effective flow and ICG candidates — read 2026-12-06
- https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/scripts/base.sdc
- https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/cells/icgtp/gf180mcu_fd_sc_mcu7t5v0__icgtp_1__tt_025C_3v30.lib
- https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/config/pdk_compat.py
- https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/cells/icgtn/gf180mcu_fd_sc_mcu7t5v0__icgtn_1__tt_025C_3v30.lib
- https://github.com/librelane/librelane/blob/f24e0ea5db2260719e9a0c7d51d07db74a87fa23/librelane/scripts/pyosys/synthesize.py

[board]: https://raw.githubusercontent.com/mole99/qspi-pmod/250aee2c4e1e92606529e1285b97740970104465/qspi-pmod.pdf
[guide]: https://tinytapeout.com/guides/configure-flash-qspi-pmod/
[flash]: https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf
[ram]: https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf
[tech]: https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech.py
[precheck]: https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/precheck/precheck.py
[refc]: https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26c
[refd]: https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26d
[submitter]: https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/.github/workflows/gds.yaml
[integrated]: https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/projects/tt_um_tanyanquan_le_poisson_steve/stats/metrics.csv
[othercfg]: https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/src/config.json
[dff]: https://github.com/fossi-foundation/globalfoundries-pdk-libs-gf180mcu_fd_sc_mcu7t5v0/blob/5641d172662a7d9086e5b99c5d54506c05e65cee/cells/dffq/gf180mcu_fd_sc_mcu7t5v0__dffq_1__tt_025C_3v30.lib
[sap]: https://github.com/navneetprasad1311/ttgf180-8bitcomputer/blob/d01698d87ac8e777d2383236f59a4ebafa14e362/info.yaml
[sapstats]: https://github.com/TinyTapeout/tinytapeout-gf-26a/blob/35e70261e686a9f7a51b6fccbdee815c3cefaaab/projects/tt_um_8bitcustomcomputer/stats/metrics.csv
[indexed]: https://github.com/jk2102/tt06-csit-luks/blob/218072f2d4ca4355cd5866f95912e9215452d2cc/src/spi_flash/spi_flash.v
[pico]: https://github.com/YosysHQ/picorv32/blob/100e421be0aa5fb130b6e4f532d15fc7d1a03f02/picosoc/spimemio.v
[bfm]: https://github.com/tenstorrent/tt-oca-harness/blob/1e8bb574750923ebce7f726ad69022e5ba448e9a/hw/common/dv/vip/ocah_spi_vip/cocotb/ocah_sep_spi_flash.py
[cocotb]: https://docs.cocotb.org/en/stable/timing_model.html
[sta]: https://github.com/The-OpenROAD-Project/OpenSTA/blob/e2115821206855472602ab60bb0197f88d309ed0/README.md
[beq]: https://github.com/riscv-software-src/riscv-tests/blob/77a23fc344f6c89305c95d58aa4cf959f7d014b0/isa/rv64ui/beq.S

### Workshop kit and workflow follow-up — source index

### Follow-up: What workflow refs or artifact provenance does ttgf26d publicly require, and is a ttgf26c-labelled workflow explicitly accepted or rejected?

- https://tinytapeout.com/guides/advanced-workshop/submit-your-design/ — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3/config.yaml — read 2026-12-06 (repository file)
- https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26d — read 2026-12-06 (page)
- https://api.github.com/repos/TinyTapeout/tt-gds-action/git/ref/tags/ttgf26c — read 2026-12-06 (page)
- https://github.com/TinyTapeout/ttgf-verilog-template/blob/e0d770f2c5683019858465324f6a4c36e94504db/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/ttgf-verilog-template/blob/e0d770f2c5683019858465324f6a4c36e94504db/.github/workflows/docs.yaml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tinytapeout_www/blob/121df2e11afba2d9304bae3aa249e8f01c2a4d1c/content/news/vensa-singapore/_index.en.md — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tinytapeout_www/blob/121df2e11afba2d9304bae3aa249e8f01c2a4d1c/content/faq/_index.en.md — read 2026-12-06 (repository file)

### Follow-up: Which carrier and PMOD are publicly listed for the specific ttgf26d workshop or its bundle, and are their revisions and parts guaranteed?

- https://tinytapeout.com/chips/ — read 2026-12-06 (page)
- https://tinytapeout.com/guides/configure-flash-qspi-pmod/ — read 2026-12-06 (page)
- https://store.tinytapeout.com/products/QSPI-Pmod-p716541602 — read 2026-12-06 (page)
- https://tinytapeout.com/workshops/ — read 2026-12-06 (page)
- https://app.tinytapeout.com/prepurchase — read 2026-12-06 (page)
- https://github.com/mole99/qspi-pmod/releases/download/v2.2/bom.csv — read 2026-12-06 (document)
- https://tinytapeout.com/news/vensa-singapore/ — read 2026-12-06 (page)
- https://tinytapeout.company.site/products/QSPI-Pmod-p716541602 — read 2026-12-06 (page)
- https://store.tinytapeout.com/ — read 2026-12-06 (page)
- https://www.marinabaysands.com/museum/programmes/in-the-ether.html — read 2026-12-06 (page)

### Follow-up: What is the actual mapping and BOM of publicly documented first-party PMOD revisions, and does single-lane SPI match the project’s provisional pinout?

- https://github.com/mole99/qspi-pmod/releases — read 2026-12-06 (page)
- https://github.com/TinyTapeout/awesome-tinytapeout-pmods — read 2026-12-06 (page)
- https://github.com/mole99/qspi-pmod — read 2026-12-06 (page)
- https://github.com/mole99/qspi-pmod/releases/download/v2.0/bom.csv — read 2026-12-06 (document)
- https://github.com/mole99/qspi-pmod/releases/download/v2.1/bom.csv — read 2026-12-06 (document)
- https://raw.githubusercontent.com/mole99/qspi-pmod/741f05416758ba6f45e7aacf8477049dcd6914a6/qspi-pmod.pdf — read 2026-12-06 (document)
- https://tinytapeout.com/specs/memory/ — read 2026-12-06 (page)
- https://github.com/mole99/qspi-pmod/blob/7c2eba639f0943fcee50f377f3496cd3a7a1eb56/README.md — read 2026-12-06 (repository file)
- https://github.com/mole99/qspi-pmod/blob/ea69313215c68641fb56a656f23a4526bcdb8d29/qspi-pmod.kicad_sch — read 2026-12-06 (repository file)
- https://github.com/mole99/qspi-pmod/blob/0a7106c03cd6aee94e0db79100c9c3fa797b0b50/qspi-pmod.kicad_sch — read 2026-12-06 (repository file)
- https://www.mouser.com/datasheet/2/949/w25q128jv_revf_03272018_plus-1489608.pdf — read 2026-12-06 (document)
- https://cdn.sparkfun.com/assets/0/a/3/d/e/APS6404L_3SQR_Datasheet.pdf — read 2026-12-06 (document)
- https://github.com/mole99/qspi-pmod/blob/ea69313215c68641fb56a656f23a4526bcdb8d29/README.md — read 2026-12-06 (repository file)
- https://github.com/mole99/qspi-pmod/commit/c06702a2c5fb924d304c804a2bb8bf69d5418f22 — read 2026-12-06 (page)

### Follow-up: What do differences in pinned action tags, support tools, and viewer setup imply for a minimal compatible CI configuration?

- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26c/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26c/viewer/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/viewer/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/precheck/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26c/precheck/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/ttgf-verilog-template/blob/e0d770f2c568/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/ttgf-verilog-template/blob/main/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://tinytapeout.com/faq/#my-github-action-is-failing-on-the-pages-part — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/gl_test/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/fpga/ice40up5k/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26c/fpga/ice40up5k/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26c/gl_test/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26c/docs/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/ttgf26d/docs/action.yml — read 2026-12-06 (repository file)
- https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages — read 2026-12-06 (page)

### Follow-up: What precedents exist among publicly listed ttgf26d projects, and can their acceptance be tied to the exact workflow revision used?

- https://github.com/TinyTapeout/tinytapeout-gf-26d — read 2026-12-06 (page)
- https://github.com/tanyanquan/tt-yqs-tiny-tapeout/blob/32d3cc3fb794e3a2cd4e70bb80c77045edea0d13/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/tanyanquan/tt-yqs-tiny-tapeout/actions/runs/47360096698 — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/pull/39 — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/pull/3 — read 2026-12-06 (page)
- https://github.com/starspangledsky/tt-sashas-first-chip/blob/1b01324242712b992080a65224600f8f8fedac49/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/admud/tt-muds-first-wokwi/blob/c8ed174f0183140f0557580701946e5b540a33b5/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/starspangledsky/tt-sashas-first-chip/actions/runs/45361045397 — read 2026-12-06 (page)
- https://github.com/admud/tt-muds-first-wokwi/actions/runs/36079206984 — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/commit/fa82303d5738d9ed92d9a41e9a870ea7f1fd43c3 — read 2026-12-06 (page)
- https://api.github.com/repos/tanyanquan/tt-yqs-tiny-tapeout/actions/runs/47360096698 — read 2026-12-06 (page)
- https://github.com/tanyanquan/tt-yqs-tiny-tapeout/actions/runs/47360096698/job/145134990785 — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/46d776c86a25a3a378fb33f83140258da7792c9b/projects/tt_um_wokwi_476093216227788801/commit_id.json — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/1599cd09b13409064f3aa34917397eda282cd715/projects/tt_um_wokwi_481549839147147265/commit_id.json — read 2026-12-06 (repository file)

### Follow-up: Which pre-fabrication hardware assumptions remain unverified even if published documents match, especially cold-start bias, variant differences, and signal load

- https://raw.githubusercontent.com/mole99/qspi-pmod/250aee2c4e1e92606529e1285b97740970104465/qspi-pmod.pdf — read 2026-12-06 (document)
- https://github.com/mole99/qspi-pmod/blob/250aee2c4e1e92606529e1285b97740970104465/README.md — read 2026-12-06 (repository file)
- https://tinytapeout.com/specs/gpio/ — read 2026-12-06 (page)
- https://tinytapeout.com/specs/pcb/ — read 2026-12-06 (page)
- https://tinytapeout.com/specs/pcb-etr/ — read 2026-12-06 (page)
- https://api.github.com/repos/TinyTapeout/tt-demo-pcb/commits/HEAD — read 2026-12-06 (page)
- https://github.com/TinyTapeout/tt-demo-pcb/blob/bbf3dd1f771d5aed249b07ddf130b3ddc8261d60/README.md — read 2026-12-06 (repository file)
- https://api.github.com/repos/TinyTapeout/breakout-pcb/contents — read 2026-12-06 (page)
- https://api.github.com/repos/TinyTapeout/breakout-pcb/contents/breakout-gf-cob — read 2026-12-06 (page)
- https://raw.githubusercontent.com/TinyTapeout/tt-demo-pcb/bbf3dd1f771d5aed249b07ddf130b3ddc8261d60/doc/tt-etr-dbv3.pdf — read 2026-12-06 (document)
- https://api.github.com/repos/TinyTapeout/breakout-pcb/commits?path=breakout-gf-cob&per_page=1 — read 2026-12-06 (page)

### Follow-up: Find exact workshop package or GF breakout compatibility documentation without outbound contact.

- https://vensa.si/ — read 2026-12-06 (page)
- https://github.com/TinyTapeout/breakout-pcb — read 2026-12-06 (page)
- https://api.github.com/repos/TinyTapeout/breakout-pcb/commits/HEAD — read 2026-12-06 (page)

### Follow-up: Find an exact ttgf26d RTL import using the ttgf26c GDS ref at the imported artifact commit.

- https://github.com/TinyTapeout/ttgf26c-factory-test/blob/2194dea53333627355d255ab39945a5a3f09a40a/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/blob/73438974e2bbd53f6303325d13c14341e1a1a258/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/AyushmanMalla/tt-ayushmanttdesign/blob/e8c225c9678ee7f4d961a609eba00a4e3461d1fa/.github/workflows/gds.yaml — read 2026-12-06 (repository file)
- https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/blob/73438974e2bbd53f6303325d13c14341e1a1a258/info.yaml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/pull/157 — read 2026-12-06 (page)
- https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/actions/runs/46818632965 — read 2026-12-06 (page)
- https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/blob/73438974e2bbd53f6303325d13c14341e1a1a258/src/project.v — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tinytapeout-gf-26d/blob/1975ca7379ef951e285671f950bfb75f4b8d9576/projects/tt_um_khkhiu_sap_cpu/commit_id.json — read 2026-12-06 (repository file)

### Follow-up: Verify effective local Actions configuration read-only and separate Pages settings, timing defaults and acceptance.

- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/docs/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/precheck/action.yml — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-gds-action/blob/df73a1e7b52e940423ff55f9354b2b8140d38cb7/viewer/action.yml — read 2026-12-06 (repository file)
- https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site — read 2026-12-06 (page)

### Follow-up: Trace the Docs PDK to its checker and distinguish base run resolved settings from the current unpushed revision.

- https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825797/jobs — read 2026-12-06 (page)
- https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825760/jobs — read 2026-12-06 (page)
- https://api.github.com/repos/starhopp3r/smolcpu/actions/runs/47591825760/artifacts — read 2026-12-06 (page)
- https://github.com/starhopp3r/smolcpu/actions/runs/47591825797/job/145899740877 — read 2026-12-06 (page)
- https://github.com/starhopp3r/smolcpu/blob/4178203d1823306958c277f8ac18edd3df71c9b6/src/config.json — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tt_tool.py — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/project_checks.py — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-support-tools/blob/53ac72e47ea11d042505263ca35e0a7683d12a86/tech.py — read 2026-12-06 (repository file)

### Follow-up: Confirm from SAP-2 exact workflow dispatch and action implementation whether the imported run used Verilog rather than Wokwi.

- https://github.com/TinyTapeout/tt-support-tools/blob/main/tt_tool.py — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-support-tools/blob/01145c35bd99e27b4b7499883aca2d238b9b8077/tt_tool.py — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-support-tools/blob/01145c35bd99e27b4b7499883aca2d238b9b8077/project.py — read 2026-12-06 (repository file)
- https://github.com/TinyTapeout/tt-support-tools/blob/01145c35bd99e27b4b7499883aca2d238b9b8077/project_info.py — read 2026-12-06 (repository file)

### Follow-up: Independently recheck GF26d provenance, reference pinout, and power-up numbers

- https://github.com/mole99/qspi-pmod/releases/tag/v2.2 — read 2026-12-06 (page)
- https://github.com/khkhiu/Tiny-Tapeout-8bit-SAP-CPU/actions/runs/46818632965/job/143246475784 — read 2026-12-06 (page)
