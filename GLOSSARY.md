# smolcpu

A one-tile teaching CPU for students who want to assemble a program and watch it run on the demo board.

## Language

### Assembly and execution

**Instruction word**: One 16-bit instruction, stored high byte first. Its top nibble selects an opcode or a group of operations.

**Word PC**: Address of an **instruction word**, not of a byte. Sequential execution advances modulo 4096; all jump and branch targets are absolute word addresses.
_Unit_: instruction words, 0–4095 (12 bits)

**General register**: One of four 8-bit registers, each holding a byte from 0 to 255. A register-indirect operand treats that byte as a **data address**.

**Z (zero flag)**: One bit denoting that the last flag-setting result was zero after truncation to 8 bits. `CMP` and `CMPI` test the subtraction result without writing a register.

**C (carry flag)**: One bit denoting carry-out after addition, *no borrow* after subtraction or comparison, or the bit shifted out after `SHR`. For unsigned compare, C set means left operand ≥ right operand, including equality.

**Instruction boundary**: The point after all side effects of one instruction (including any RAM transaction) and before the next fetch.

**Baseline fetch**: One flash transaction per **instruction word**, followed by decode and execute. In the **paired fetch** candidate, a header-bearing `MOV` may keep flash selected for exactly one adjacent **continuation word**. The local LDI extension trial also allows a header-bearing `LDI`; the local OUT extension trial adds a header-bearing `OUT`. Neither trial lets a continuation open another pair. Only the first word has a transmitted command/address. See the [baseline schedule](docs/paired-fetch.md).

### Ports and stops

**Input port**: The eight synchronized switch levels read by `IN`, including the **boundary halt** and **debug view** controls. Changes on multiple switches need not appear in the same cycle.
_Lives in_: `ui_in[7:0]` at the pins

**OUT register**: The 8-bit byte retained by `OUT` and normally shown on `uo_out[7:0]`. Selecting **debug view** does not change its value.

**Debug view**: The display of the low 8 bits of the **word PC** instead of the **OUT register** while `ui_in[7]` is high.

**Boundary halt**: A level request on `ui_in[6]` to pause at the next **instruction boundary**, where the **word PC** identifies the next fetch. Release resumes execution.
_Avoid_: HLT (a different kind of stop)

**Instruction halt**: The reset-only stop caused by `HLT` or an undefined opcode. The **word PC** holds the stopping instruction's address.

### Memory and timing

**Flash byte address**: The start byte of an **instruction word**, equal to twice the **word PC**. The 24-bit address on the wire names even start bytes 0x000000–0x001FFE; the low byte follows the high byte.

**Data address**: An 8-bit byte address in RAM (0x00–0xFF), sent as a zero-extended 24-bit SPI address. Absolute mode gets it from the instruction, indirect mode from a **general register**.

**CS-low time**: The entire elapsed interval from assertion to release of the RAM's active-low chip select, including setup, command, address, data and any extra cycles. It is not just the number of bits divided by the SCK rate.

**Run clock**: The board's 10 MHz CPU clock (100 ns per cycle), distinct from SCK and from the template's initial 20 ns hardening constraint. Report clocks per instruction in CPU cycles, not SCK edges.

**Calibration harden**: A trivial registered design built in the target flow to measure cell and core areas. It supplies planning measurements, not timing, fit or functional evidence for the CPU.
