"""Assemble smolcpu source into a raw, high-byte-first SPI flash image."""

import argparse
from pathlib import Path
import re


class AssemblyError(ValueError):
    """Invalid assembly source."""


REGISTER_OPS = {
    "ADD": 0x0000, "SUB": 0x0100, "AND": 0x0200, "OR": 0x0300,
    "XOR": 0x0400, "MOV": 0x0500, "CMP": 0x0600,
}
SINGLE_REGISTER_OPS = {"SHR": 0x0700, "IN": 0x6200, "OUT": 0x6300}
IMMEDIATE_OPS = {"LDI": 0x1000, "ADDI": 0x2000, "CMPI": 0x3000}
BRANCH_OPS = {
    "JMP": 0x8000, "JZ": 0x9000, "JNZ": 0xA000, "JC": 0xB000, "JNC": 0xC000,
}


LABEL = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
WORD_CAPACITY = 0x1000


def register(token: str) -> int:
    if not re.fullmatch(r"R[0-3]", token.upper()):
        raise AssemblyError(f"invalid register {token!r}; expected R0–R3")
    return int(token[1])


def number(token: str, maximum: int, field: str) -> int:
    if re.fullmatch(r"[0-9]+", token):
        base = 10
    elif re.fullmatch(r"0[xX][0-9a-fA-F]+", token):
        base = 16
    else:
        raise AssemblyError(f"invalid {field} {token!r}; expected decimal or 0x hex")
    try:
        value = int(token, base)
    except ValueError:
        raise AssemblyError(f"{field} out of range (0–{maximum})") from None
    if value > maximum:
        raise AssemblyError(f"{field} out of range (0–{maximum}): {token}")
    return value


def encode(instruction: str, labels: dict[str, int]) -> int:
    mnemonic, *rest = instruction.split(maxsplit=1)
    op = mnemonic.upper()
    operands = [part.strip() for part in rest[0].split(",")] if rest else []
    if op == "HLT":
        count = 0
    elif op in SINGLE_REGISTER_OPS or op in BRANCH_OPS:
        count = 1
    elif op in REGISTER_OPS or op in IMMEDIATE_OPS or op in ("LD", "ST"):
        count = 2
    else:
        raise AssemblyError(f"unknown instruction {mnemonic!r}")
    if len(operands) != count or not all(operands):
        noun = "operand" if count == 1 else "operands"
        raise AssemblyError(f"{op} expects {count} {noun}")

    if op == "HLT":
        return 0x6400
    if op in BRANCH_OPS:
        target = operands[0]
        if LABEL.fullmatch(target):
            if target not in labels:
                raise AssemblyError(f"unknown label {target!r}")
            return BRANCH_OPS[op] | labels[target]
        return BRANCH_OPS[op] | number(target, WORD_CAPACITY - 1, "word target")

    destination = register(operands[0]) << 4
    if op in REGISTER_OPS:
        return REGISTER_OPS[op] | destination | register(operands[1])
    if op in SINGLE_REGISTER_OPS:
        return SINGLE_REGISTER_OPS[op] | destination
    if op in IMMEDIATE_OPS:
        return IMMEDIATE_OPS[op] | (destination << 4) | number(operands[1], 0xFF, "immediate")

    address = operands[1]
    if not (address.startswith("[") and address.endswith("]")):
        raise AssemblyError(f"{op} expects a data address in brackets")
    address = address[1:-1].strip()
    if address.upper().startswith("R"):
        opcode = 0x6000 if op == "LD" else 0x6100
        return opcode | destination | register(address)
    opcode = 0x4000 if op == "LD" else 0x5000
    return opcode | (destination << 4) | number(address, 0xFF, "data address")


def assemble(source: str) -> bytes:
    """Return the flash image for source, raising AssemblyError on invalid input."""
    # First pass: one word per instruction, zero words per label.
    labels = {}
    instructions = []
    for line_number, line in enumerate(source.splitlines(), 1):
        instruction = line.partition(";")[0].strip()
        word_pc = len(instructions)
        while ":" in instruction:
            label, _, instruction = instruction.partition(":")
            label, instruction = label.strip(), instruction.strip()
            if not LABEL.fullmatch(label):
                raise AssemblyError(f"line {line_number}: invalid label {label!r}")
            if label in labels:
                raise AssemblyError(f"line {line_number}: duplicate label {label!r}")
            if word_pc == WORD_CAPACITY:
                raise AssemblyError(f"line {line_number}: label {label!r} out of range")
            labels[label] = word_pc
        if instruction:
            if word_pc == WORD_CAPACITY:
                raise AssemblyError(f"line {line_number}: image exceeds {WORD_CAPACITY} words")
            instructions.append((line_number, instruction))

    # Second pass: all branch labels can now be resolved, including forward ones.
    image = bytearray()
    for line_number, instruction in instructions:
        try:
            image.extend(encode(instruction, labels).to_bytes(2, "big"))
        except AssemblyError as error:
            raise AssemblyError(f"line {line_number}: {error}") from None
    return bytes(image)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="assembly source file")
    parser.add_argument("-o", "--output", type=Path, required=True, help="raw flash image")
    args = parser.parse_args()
    try:
        image = assemble(args.source.read_text(encoding="utf-8"))
    except AssemblyError as error:
        parser.exit(1, f"{args.source}:{error}\n")
    except (OSError, UnicodeError) as error:
        parser.exit(1, f"{args.source}: {error}\n")
    try:
        if (args.source.resolve() == args.output.resolve()
                or (args.output.exists() and args.source.samefile(args.output))):
            parser.exit(1, f"{args.output}: output must not overwrite the source\n")
        args.output.write_bytes(image)
    except OSError as error:
        parser.exit(1, f"{args.output}: {error}\n")


if __name__ == "__main__":
    main()
