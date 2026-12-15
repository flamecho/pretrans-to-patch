"""只运行构造源码，核对统一执行入口的拒绝和依赖准备。"""
from pathlib import Path
import hashlib
import tempfile
import unittest

import run as source_run


class SourceRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / "object.py"
        self.source.write_text("VALUE = 7\n", encoding="utf-8")
        self.row = dict(id="synthetic", kind="source", title="Synthetic", status="static-reviewed-cli",
            files=["object.py"], sha256=hashlib.sha256(self.source.read_bytes()).hexdigest(),
            restore_relative="tool.py", namespace="one", dependency_ids=[], unresolved_dependencies=[],
            source_contract={"dependencies": {"internal": []}})
        source_run._ACTIVE_NAMESPACE = None
        self.addCleanup(setattr, source_run, "_ACTIVE_NAMESPACE", None)

    def test_protected_source_rejected_before_creating_copy(self):
        self.row["status"] = "protected-historical-source"
        target = self.root / "rejected"
        with self.assertRaises(ValueError):
            source_run.prepare_entry([self.row], "synthetic", target, root=self.root, cli=True)
        self.assertFalse(target.exists())

    def test_legacy_dependency_list_can_be_described_without_importing(self):
        from tool_contract import describe, dependency_groups
        contract = self.row['source_contract']
        contract['dependencies'] = [dict(module='sibling', kind='sibling', status='included'),
                                    dict(module='missing', kind='sibling', status='external-required'),
                                    dict(module='example_pkg', kind='external-package', status='separately-installed')]
        result = describe(self.root, self.row, [self.row])
        self.assertEqual(result['external_dependencies'], ['example_pkg'])
        self.assertEqual([x['module'] for x in dependency_groups(contract)[0]], ['sibling'])

    def test_unresolved_internal_dependency_rejected(self):
        self.row["unresolved_dependencies"] = [dict(module="unknown_local", kind="missing-source")]
        target = self.root / "rejected"
        with self.assertRaises(ValueError):
            source_run.prepare_entry([self.row], "synthetic", target, root=self.root)
        self.assertFalse(target.exists())

    def test_cli_is_rebuilt_by_original_name_and_process_cannot_mix_copies(self):
        target = self.root / "prepared"
        entry = source_run.prepare_entry([self.row], "synthetic", target, root=self.root, cli=True)
        self.assertEqual((target / "tool.py").read_bytes(), self.source.read_bytes())
        old_path = __import__("sys").path[:]
        self.addCleanup(setattr, __import__("sys"), "path", old_path)
        file = source_run.configure(entry, target)
        self.assertEqual(file, target / "tool.py")
        with self.assertRaises(ValueError):
            source_run.prepare_entry([self.row], "synthetic", self.root / "other", root=self.root)


if __name__ == "__main__":
    unittest.main()
