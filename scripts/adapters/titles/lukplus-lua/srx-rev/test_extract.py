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
    def test_literal_calls_comments_and_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"script"; (source/"game").mkdir(parents=True)
            script=source/"game"/"sample.lua"
            script.write_text('-- Msg(0,"不要读取")\nMsg(0,"合成。")\nMsgSelect("甲","乙")\n',encoding="utf-8")
            reader.main([str(source), str(root/"out.txt")])
            self.assertEqual((root/"out.txt").read_text(encoding="utf-8-sig"), "合成。\n甲\n乙\n")
            script.write_text('Msg(0,"坏串',encoding="utf-8")
            with self.assertRaises(ValueError):
                list(reader.iter_calls(str(script)))

if __name__ == "__main__":
    unittest.main()
