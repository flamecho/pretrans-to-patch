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
    def test_typed_parameter_macros_and_unknown_expression(self):
        from _lib.ukkari import heroize, parameter
        self.assertEqual(heroize("{G_FamilyNameja}　{G_GivenNameja}合成。","主角"),"主角合成。")
        self.assertEqual(parameter({"Text":{"hasValue":True,"value":"合成。"}},"Text"),"合成。")
        with self.assertRaises(ValueError):
            heroize("{Unknown}","主角")
        with self.assertRaises(ValueError):
            parameter({"Text":{"hasValue":True,"value":42}},"Text")

    def test_title_modules_import_without_unitypy(self):
        from _lib import ukkari,tokuso,saigonokoi,stc
        self.assertEqual(len(stc.CHARACTERS),6)
        self.assertEqual(len(saigonokoi.CHARACTERS),5)

if __name__ == "__main__":
    unittest.main()
