"""显式编辑合同拒绝过时身份、错误源文、重复行列及写入键的隐式选择。"""
import copy
import hashlib
import unittest

import gbnl_table
from test_gbnl64_footer import fixture


class GbnlTableTests(unittest.TestCase):
    def document(self, raw):
        return {"schema": "pretrans-gbnl-edits/1", "source_sha256": hashlib.sha256(raw).hexdigest(),
                "replacements": [{"row": 0, "column": 16, "before": "原説明", "after": "合成中文说明"}]}

    def test_inspect_and_exact_rewrite_preserve_key(self):
        raw = fixture()
        result = gbnl_table.inspect(gbnl_table.rewrite(raw, self.document(raw)))
        values = {(x["row"], x["column"]): x["text"] for x in result["values"]}
        self.assertEqual(values[(0, 16)], "合成中文说明")
        self.assertEqual(values[(0, 8)], "resource_key")
        self.assertEqual(values[(1, 16)], "共通文")

    def test_rejects_wrong_identity_before_and_selector(self):
        raw = fixture()
        doc = self.document(raw)
        for mutate in (lambda d: d.update(source_sha256="0"*64),
                       lambda d: d["replacements"][0].update(before="错误原文"),
                       lambda d: d["replacements"].append(d["replacements"][0].copy()),
                       lambda d: d["replacements"][0].update(row=True),
                       lambda d: d["replacements"][0].update(column=0)):
            bad = copy.deepcopy(doc)
            mutate(bad)
            with self.assertRaises(ValueError):
                gbnl_table.rewrite(raw, bad)

    def test_empty_edits_are_byte_identical(self):
        raw = fixture()
        doc = self.document(raw)
        doc["replacements"] = []
        self.assertEqual(gbnl_table.rewrite(raw, doc), raw)


if __name__ == "__main__":
    unittest.main()
