import sys
from pathlib import Path
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parent))
import extract as reader
from output_guard import prepare, write_rows

class OutputTests(unittest.TestCase):
    def test_existing_and_source_outputs_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            with self.assertRaises(ValueError):
                prepare(source, source / "output.txt")
            output = root / "output.txt"
            output.write_text("sentinel", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                prepare(source, output)
            self.assertEqual(output.read_text(), "sentinel")

    def test_exclusive_rows_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            source.mkdir()
            _, output, audit = prepare(source, root / "out.txt", root / "audit")
            write_rows(output, ["合成测试。"], audit)
            self.assertEqual(output.read_text(encoding="utf-8-sig"), "合成测试。\n")
            self.assertTrue((audit / "summary.json").is_file())
            with self.assertRaises(FileExistsError):
                write_rows(output, ["不能覆盖。"])

class ParserTests(unittest.TestCase):
    def test_message_choice_neighborhood(self):
        import struct
        value = "`名@合成。".encode("utf-16le")
        record = b"\x21\x03" + struct.pack("<4H",1,2,3,len(value)//2) + value + bytes(2)
        data = bytes(0x290) + record
        messages, choices = reader.scan(data)
        self.assertEqual(len(messages), 1)
        self.assertEqual(choices, [])
        self.assertEqual(reader.clean(messages[0][3]), "合成。")
        self.assertEqual(reader.scan(data[:-1]), ([], []))

if __name__ == "__main__":
    unittest.main()
