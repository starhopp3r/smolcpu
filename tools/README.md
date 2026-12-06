# smolcpu assembler

From the repository root, with Python 3.9 or newer and no extra packages:

```sh
python3 tools/assemble.py test/programs/counter.asm -o counter.bin
python3 -B -m unittest discover -s tools -v
```

Use the same command with the counter, Fibonacci, or RAM round-trip assembly
source and a separate output file for each demo. The `.bin` is raw flash data
starting at byte address 0: one high byte followed by one low byte per instruction,
with no header or padding. The assembler does not program the flash. On invalid
source it exits nonzero, reports the source line and leaves the output unchanged.

Write one instruction per line. Use commas between operands and `;` to start a
comment. Mnemonics and registers are case-insensitive; label names are
case-sensitive and use letters, digits and underscores, starting with a letter
or underscore. Write a label followed by `:` on its own line or before an
instruction. Labels consume no words; branches accept forward and backward
labels or numeric **word** addresses (0–4095). Numbers are unsigned decimal or
`0x` hexadecimal. Use `[0xE1]` for absolute RAM addresses and `[R2]` for indirect
ones. See the [instruction encodings](../docs/spec.md#instruction-encoding).

For a walkthrough of the counter loops and expected output, see the [counter demo](../README.md#a-software-paced-8-bit-counter).
