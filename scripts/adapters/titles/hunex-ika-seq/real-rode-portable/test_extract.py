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
    def test_hfu_message_and_malformed(self):
        import struct
        value = "合成。".encode("cp932")
        record = b"\x26\x44\x24\x01\x5c" + bytes([len(value)+4]) + value + bytes(2)
        data = b"HFU2" + bytes(0x4000-4) + record + bytes(10)
        parsed = reader.extract(data)
        self.assertEqual(reader.to_lines(parsed), ["合成。"])
        self.assertIsNone(reader.strrec(b"\x5c", 0, 1))
        self.assertIsNone(reader.strrec(b"\x5c\x03\0", 0, 3))

if __name__ == "__main__":
    unittest.main()
