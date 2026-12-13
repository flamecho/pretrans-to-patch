"""只查询合成知识卡，验证按需展开、标点搜索与运行时筛选。"""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import query_corpus


class CorpusQueryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "cards").mkdir()
        (self.root / "cards/one.md").write_text("# 合成\n\n## 操作路径与使用条件\n\n保留WAIT。\n", encoding="utf-8", newline="\n")
        self.catalog = self.root / "catalog.json"
        self.catalog.write_text(json.dumps({"entries": [{"id": "one", "title": "Example Game", "aliases": [],
            "relative_path": "cards/one.md", "engines": ["SyntheticRuntime"], "facets": {"format": ["SyntheticFormat"]},
            "operational_note_reviewed": True, "tool_contract_matches": 1}]}), encoding="utf-8", newline="\n")

    def query(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(query_corpus.main(["--catalog", str(self.catalog), *args]), 0)
        return json.loads(out.getvalue())

    def test_nfkc_title_and_operations_are_available_without_private_facts(self):
        data = self.query("ＥＸＡＭＰＬＥ・ＧＡＭＥ", "--show", "operations")
        self.assertEqual(data["returned"], 1)
        row = data["results"][0]
        self.assertTrue(row["operational_note_reviewed"])
        self.assertTrue(row["content"]["text"].startswith("## 操作路径"))
        self.assertIn("WAIT", row["content"]["text"])

    def test_punctuation_only_query_does_not_match_everything(self):
        self.assertEqual(self.query("★★★")["returned"], 0)

    def test_format_does_not_satisfy_runtime_filter(self):
        self.assertEqual(self.query("--engine", "SyntheticFormat")["returned"], 0)
        self.assertEqual(self.query("--engine", "SyntheticRuntime")["returned"], 1)

    def test_expansion_is_bounded_and_opt_in(self):
        self.assertNotIn("content", self.query("--id", "one")["results"][0])
        item = self.query("--id", "one", "--show", "card", "--max-chars", "7")["results"][0]["content"]
        self.assertEqual(len(item["text"]), 7)
        self.assertTrue(item["truncated"])


if __name__ == "__main__":
    unittest.main()
