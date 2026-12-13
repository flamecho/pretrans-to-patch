"""Synthetic tests for the actual title opcode profile; no game input."""
import importlib.util
import json
from pathlib import Path
import struct
import unittest

spec = importlib.util.spec_from_file_location("akuyaku_tool", Path(__file__).with_name("tool.py"))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.codec = tool.reader()
        self.profile = json.loads(Path(__file__).with_name("profile.json").read_text("utf-8"))
        code = b"\x06\x02" + struct.pack("<I", 7)
        code += b"\x06\x01" + "甲".encode("utf-8") + b"\0"
        self.second = len(code)
        code += b"\x06\x02" + struct.pack("<I", 9)
        code += b"\x04\x11\0" + "乙".encode("utf-8") + b"\0" + struct.pack("<I", 7)
        code += b"\x01\x00" + struct.pack("<I", 9)
        self.source = b"CSR1.00\0" + struct.pack("<I", 28) + struct.pack("<IIII", 7, 0, 9, self.second) + code

    def edits(self):
        return dict(schema="csr-text-edits/1", source_sha256=self.codec.sha256(self.source),
                    profile_sha256=self.codec.profile_hash(self.profile),
                    replacements=[dict(index=1, before="甲", after="合成测试文本")])

    def test_noop_exact(self):
        parsed = self.codec.parse(self.source, self.profile)
        self.assertEqual(self.codec._serialize(self.source, parsed, {}), self.source)

    def test_longer_relocates_and_preserves_branch(self):
        result = self.codec.rewrite(self.source, self.profile, self.edits())
        parsed = self.codec.parse(result, self.profile)
        self.assertEqual(parsed["records"][1]["text"], "合成测试文本")
        self.assertGreater(parsed["labels"][1]["relative"], self.second)
        self.assertEqual(parsed["records"][-1]["target_id"], 9)

    def test_unknown_opcode_refused(self):
        with self.assertRaisesRegex(ValueError, "Unknown opcode"):
            self.codec.parse(self.source + b"\xff\xfe", self.profile)

    def test_stale_source_refused(self):
        edits = self.edits()
        edits["source_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "Source hash mismatch"):
            self.codec.rewrite(self.source, self.profile, edits)


if __name__ == "__main__":
    unittest.main()
