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
    def test_kuv_round_read_and_unknown_rejection(self):
        import struct
        from _lib.tengoku_tatc import parse_kuv, select_default_variant
        values=["合成。","GuideMess"]
        pool=b""; descriptors=[]
        for value in values:
            raw=value.encode("utf-16le"); descriptors.append((len(pool),len(raw))); pool+=raw+bytes(2)
        desc=0x64; pool_start=desc+8*len(values); start=pool_start+len(pool)
        code=b"\x2e"+bytes(8)+b"\x0e"+struct.pack(">I",0)+b"\x0e"+struct.pack(">I",1)+b"\x2b\x2c\x01\0\x2d"
        header=[0]*24; header[3]=desc; header[4]=len(values); header[11]=pool_start; header[16]=pool_start; header[17]=start; header[18]=start; header[19]=len(code)
        h=bytearray(struct.pack("<24I",*header)+bytes(4));h[:8]=b"\xc1\xab\xde\xc0KUV "
        data=bytes(h)+b"".join(struct.pack("<II",*pair) for pair in descriptors)+pool+code
        _,calls,_=parse_kuv(data)
        self.assertEqual(calls[0]["command"],"GuideMess")
        self.assertEqual(calls[0]["arguments"],["合成。"])
        with self.assertRaises(ValueError):
            parse_kuv(data[:-1]+b"\xff")
        self.assertEqual(select_default_variant("A#T1B#T2C"),("AB",True))

    def test_exact_source_guard_refuses_unknown_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); common=root/"common"; common.mkdir()
            (common/"script.memfs").write_bytes(b"synthetic")
            with self.assertRaises(ValueError):
                reader.main([str(common),"--out",str(root/"out.txt"),"--audit",str(root/"audit")])
            self.assertFalse((root/"out.txt").exists())

if __name__ == "__main__":
    unittest.main()
