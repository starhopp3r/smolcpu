from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from assemble import AssemblyError, assemble


class AssemblerTests(unittest.TestCase):
    def test_spec_examples(self):
        self.assertEqual(assemble("LDI R1,0x2A\nOUT R1\nHLT\n"),
                         bytes.fromhex("11 2A 63 10 64 00"))
        self.assertEqual(assemble("JMP 0x123"), bytes.fromhex("81 23"))

    def test_all_canonical_encodings(self):
        vectors = (
            ("ADD R2,R3", "00 23"), ("SUB R1,R2", "01 12"),
            ("AND R3,R0", "02 30"), ("OR R0,R2", "03 02"),
            ("XOR R2,R1", "04 21"), ("MOV R3,R2", "05 32"),
            ("CMP R0,R3", "06 03"), ("SHR R3", "07 30"),
            ("LDI R2,0", "12 00"), ("ADDI R3,255", "23 FF"),
            ("CMPI R1,0x80", "31 80"),
            ("LD R3,[0xFF]", "43 FF"), ("ST R2,[0]", "52 00"),
            ("LD R2,[R2]", "60 22"), ("ST R1,[R3]", "61 13"),
            ("IN R2", "62 20"), ("OUT R3", "63 30"), ("HLT", "64 00"),
            ("JMP 0", "80 00"), ("JZ 0xFFF", "9F FF"),
            ("JNZ 0x234", "A2 34"), ("JC 0x345", "B3 45"),
            ("JNC 0x456", "C4 56"),
        )
        for source, expected in vectors:
            with self.subTest(source=source):
                self.assertEqual(assemble(source), bytes.fromhex(expected))

    def test_forward_and_backward_labels_are_word_addresses(self):
        source = """
            ; Comments and labels consume no words.
        start:
            jmp done
            ldi r0, 42
        loop: jnz loop
        done: jmp start ; backward
        """
        self.assertEqual(assemble(source), bytes.fromhex("80 03 10 2A A0 02 80 00"))

    def test_invalid_source_reports_line_and_reason(self):
        cases = (
            ("LDI R4,0", "invalid register"), ("LDI R0,256", "immediate out of range"),
            ("JMP missing", "unknown label"), ("JMP 0x1000", "word target out of range"),
            ("LD R0,[256]", "data address out of range"), ("ST R0,[R4]", "invalid register"),
            ("LDI R0,-1", "invalid immediate"), ("ADD R0 R1", "expects 2 operands"),
            ("HLT R0", "expects 0 operand"), ("NOP", "unknown instruction"),
            ("LD R0,2", "in brackets"), ("again: again: HLT", "duplicate label"),
            ("4bad: HLT", "invalid label"),
        )
        for source, reason in cases:
            with self.subTest(source=source):
                with self.assertRaisesRegex(AssemblyError, f"^line 2: .*{reason}"):
                    assemble("; blank first line\n" + source)

    def test_image_limit_and_last_word_label(self):
        source = "JMP last\n" + "HLT\n" * 4094 + "last: HLT\n"
        self.assertEqual(assemble(source), bytes.fromhex("8F FF" + " 64 00" * 4095))
        with self.assertRaisesRegex(AssemblyError, "^line 4097: .*4096 words"):
            assemble(source + "HLT\n")
        with self.assertRaisesRegex(AssemblyError, "^line 4097: .*label.*out of range"):
            assemble(source + "past_end:\n")

    def test_cli_writes_raw_bytes_and_rejects_invalid_source(self):
        with TemporaryDirectory() as directory:
            source = Path(directory) / "demo.asm"
            output = Path(directory) / "demo.bin"
            script = Path(__file__).with_name("assemble.py")
            command = [sys.executable, str(script), str(source), "-o", str(output)]

            source.write_text("LDI R1,0x2A\nOUT R1\nHLT\n", encoding="utf-8")
            run = subprocess.run(command, capture_output=True, text=True, timeout=10)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertTrue(output.is_file(), "assembler did not create the output image")
            self.assertEqual(output.read_bytes(), bytes.fromhex("11 2A 63 10 64 00"))

            source.write_text("JMP missing\n", encoding="utf-8")
            run = subprocess.run(command, capture_output=True, text=True, timeout=10)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn(f"{source}:line 1: unknown label", run.stderr)
            self.assertEqual(output.read_bytes(), bytes.fromhex("11 2A 63 10 64 00"))
