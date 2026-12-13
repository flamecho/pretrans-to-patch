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
    def test_spt_record_closure_and_act_mapping(self):
        import struct
        data=struct.pack("<I8I",1,1,0x0d,0,0,1,2,0,0)
        self.assertEqual(reader.read_spt(data)[0][4:6],(1,2))
        with self.assertRaises(ValueError):
            reader.read_spt(data[:-1])
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"source"; source.mkdir()
            for letter in "ABCDEFGH":
                (source/("ACT_"+letter+".txt")).write_bytes(b"")
            (source/"ACT_A.txt").write_bytes("***SC_A0001_1\r\n合成第一行\r\n　第二行。".encode("cp932"))
            (source/"A0001_1.spt").write_bytes(data)
            reader.main([str(source),str(root/"out.txt")])
            self.assertEqual((root/"out.txt").read_text(encoding="utf-8-sig"),"合成第一行第二行。\n")

if __name__ == "__main__":
    unittest.main()
