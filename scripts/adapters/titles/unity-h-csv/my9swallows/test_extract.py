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
    def test_flow_dialogue_choices_and_glossary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); source=root/"source";source.mkdir()
            (source/"STORYFLOW.csv").write_text("id,x,script\n1,x,scene\n",encoding="utf-8")
            (source/"CHOICE.csv").write_text("id,a,b,text\n7,,,合成选项。\n",encoding="utf-8")
            (source/"scene.h").write_text('SET_TALK( A, WIN, "甲", voice, "合成正文。" )\nCHOICE_JUMP( 7, target )\n',encoding="utf-8")
            reader.main([str(source),str(root/"out.txt")])
            self.assertEqual((root/"out.txt").read_text(encoding="utf-8-sig"),"合成正文。\n合成选项。\n")

if __name__ == "__main__":
    unittest.main()
