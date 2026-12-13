"""静态参数/配置说明不导入源码；准备副本能独立理解所需配置。"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import prepare
import tool_contract


class ToolContractTests(unittest.TestCase):
    def test_configuration_targets_and_argument_shape_without_execution(self):
        source = '''import argparse
raise RuntimeError("must never import")
OUTPUT = Path(_ptp_config.value("output_123"))
FONT_FILE = _ptp_config.path("font_456")
def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", help="已解包资源")
    p.add_argument("--out", required=True, help="新输出")
    p.add_argument("--check", action="store_true")
'''
        result = tool_contract.inspect_python(source)
        self.assertEqual(len(result["barriers"]), 1)
        self.assertEqual(result["arguments"][0]["names"], ["source"])
        self.assertTrue(result["arguments"][1]["required"])
        config = {x["key"]: x for x in result["configuration"]}
        self.assertEqual(config["output_123"]["targets"], ["OUTPUT"])
        self.assertEqual(config["output_123"]["role"], "输出位置或输出配置")
        self.assertEqual(config["font_456"]["role"], "字体或字体位置")

    def test_copy_keeps_source_and_generates_empty_configuration(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = 'import _ptp_config\nDEST = _ptp_config.path("dest_abc")\n'
            (root / "source.py").write_text(source, encoding="utf-8", newline="\n")
            row = dict(id="synthetic-source", kind="source", title="Synthetic", status="configuration-required-cli",
                       files=["source.py"], sha256=hashlib.sha256(source.encode()).hexdigest(),
                       restore_relative="tool.py", namespace="one", dependency_ids=[])
            out = root / "prepared"
            prepare.copy_sources(root, [row], out, [row["id"]])
            self.assertEqual((out / "tool.py").read_text(encoding="utf-8"), source)
            self.assertEqual(json.loads((out / "CONFIG-TEMPLATE.json").read_text(encoding="utf-8")), {"dest_abc": None})
            data = json.loads((out / "TOOL-CONTRACT.json").read_text(encoding="utf-8"))
            self.assertFalse(data["executed_code"])
            self.assertEqual(data["entries"][0]["configuration"][0]["uses"][0]["targets"], ["DEST"])

    def test_reserved_generated_files_cannot_overwrite_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "source.py").write_text("VALUE = 1\n", encoding="utf-8", newline="\n")
            row = dict(id="synthetic", kind="source", title="Synthetic", status="static-library",
                       files=["source.py"], sha256=hashlib.sha256(b"VALUE = 1\n").hexdigest(),
                       restore_relative="TOOL-USAGE.md", namespace="one", dependency_ids=[])
            with self.assertRaises(ValueError):
                prepare.copy_sources(root, [row], root / "rejected")
            self.assertFalse((root / "rejected").exists())


if __name__ == "__main__":
    unittest.main()
