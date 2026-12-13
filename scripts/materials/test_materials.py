"""Synthetic search and source-preparation checks; no historical code is run."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import find
import prepare


class MaterialTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for name in ("source.py", "_lib.py"):
            (self.root / name).write_text("raise RuntimeError('must not execute')\n", encoding="utf-8")
        self.rows = [dict(id="source-a", kind="source", title="架空物語", aliases=["Example Game"],
                         engines=["Example VM"], platform="NS", status="synthetic-reference",
                         files=["source.py"], restore_relative="scripts/reader.py", namespace="one",
                         dependency_ids=["source-b"], sha256=hashlib.sha256((self.root/"source.py").read_bytes()).hexdigest()),
                     dict(id="source-b", kind="source", title="helper", aliases=[], engines=[],
                         status="synthetic-reference", files=["_lib.py"], restore_relative="scripts/_lib.py",
                         namespace="one", dependency_ids=[], sha256=hashlib.sha256((self.root/"_lib.py").read_bytes()).hexdigest())]

    def test_search_nfkc_alias_and_filters(self):
        self.assertEqual(find.search(self.rows, ["ＥＸＡＭＰＬＥ", "game"], platform="ns"), self.rows[:1])
        self.assertEqual(find.search(self.rows, ["架空・物語"], engine="vm"), self.rows[:1])
        self.assertEqual(find.search(self.rows, ["example"], platform="PSV"), [])
        self.rows[0]["search_terms"] = ["Data.ssb", "default-name"]
        self.assertEqual(find.search(self.rows, ["Data.ssb", "default name"]), self.rows[:1])

    def test_load_without_importing_sources(self):
        p = self.root/"catalog.json"
        p.write_text(json.dumps(dict(schema=find.SCHEMA, entries=self.rows)), encoding="utf-8")
        self.assertEqual(find.load_catalog(p), self.rows)

    def test_replacement_is_explicit_and_history_is_opt_in(self):
        current = dict(self.rows[0], id="current", availability="active")
        old = dict(self.rows[0], id="old", availability="superseded", superseded_by="current")
        unknown = dict(self.rows[0], id="uncertain", availability="reference")
        self.assertEqual(find.search([old, unknown, current]), [current, unknown])
        self.assertEqual(find.search([old, unknown, current], include_history=True), [current, unknown, old])
        current["title"] = "Maintained ASAR Reader"
        current["aliases"] = ["asar_reader.py"]
        unknown["title"] = "asar_reader.py"
        self.assertEqual(find.search([unknown, current], ["asar_reader.py"]), [current, unknown])
        p = self.root / "catalog.json"
        old["superseded_by"] = "missing"
        p.write_text(json.dumps(dict(schema=find.SCHEMA, entries=[old])), encoding="utf-8")
        with self.assertRaises(ValueError):
            find.load_catalog(p)

    def test_object_storage_restores_distinct_module_names(self):
        self.rows[1]["files"] = self.rows[0]["files"][:]
        self.rows[1]["sha256"] = self.rows[0]["sha256"]
        for row in self.rows:
            row["origin_path"] = "historical/" + row["restore_relative"]
        rows, _ = prepare.plan(self.rows, ["source-a"])
        out = self.root / "restored-object"
        records = prepare.copy_sources(self.root, rows, out)
        self.assertEqual((out/"scripts/reader.py").read_bytes(), (out/"scripts/_lib.py").read_bytes())
        self.assertEqual({r["origin_path"] for r in records}, {r["origin_path"] for r in self.rows})

    def test_format_container_and_engine_are_independent(self):
        self.rows[0].update(engines=["SyntheticHost"], formats=["SYNTHVM"], containers=["SYNTHARC"], codecs=["synthetic-codec"])
        self.assertEqual(find.search(self.rows, engine="SYNTHVM"), [])
        self.assertEqual(find.search(self.rows, format="SYNTHVM", container="SYNTHARC"), self.rows[:1])
        self.assertEqual(find.search(self.rows, engine="SyntheticHost", codec="synthetic-codec"), self.rows[:1])

    def test_old_keyword_is_searchable_but_not_runtime_identity(self):
        self.rows[0].update(engines=[], search_terms=["ExcludedOldEngine"])
        self.assertEqual(find.search(self.rows, ["ExcludedOldEngine"]), self.rows[:1])
        self.assertEqual(find.search(self.rows, engine="ExcludedOldEngine"), [])

    def test_bad_paths_and_duplicates(self):
        for p in ("../source.py", "/source.py", "dir//source.py", "dir/./source.py", "drive:source.py", "dir\\source.py"):
            with self.subTest(path=p), self.assertRaises(ValueError):
                find.relative(p)
        p = self.root/"catalog.json"
        p.write_text(json.dumps(dict(schema=find.SCHEMA, entries=self.rows+self.rows[:1])), encoding="utf-8")
        with self.assertRaises(ValueError):
            find.load_catalog(p)

    def test_dependency_closure_and_cycle(self):
        self.rows[1]["dependency_ids"] = ["source-a"]
        plan, unresolved = prepare.plan(self.rows, ["source-a"])
        self.assertEqual(len(plan), 2)
        self.assertEqual(unresolved, [])

    def test_cross_namespace_and_missing_dependency(self):
        self.rows[1]["namespace"] = "other"
        with self.assertRaises(ValueError):
            prepare.plan(self.rows, ["source-a"])
        with self.assertRaises(ValueError):
            prepare.plan(self.rows, ["unknown"])

    def test_case_collision_rejected(self):
        self.rows[1]["restore_relative"] = "scripts/READER.py"
        with self.assertRaises(ValueError):
            prepare.plan(self.rows, ["source-a"])

    def test_copy_preserves_namespace_and_does_not_execute(self):
        plan, _ = prepare.plan(self.rows, ["source-a"])
        target = self.root/"new"
        records = prepare.copy_sources(self.root, plan, target)
        self.assertEqual(len(records), 2)
        self.assertEqual((target/"scripts/reader.py").read_bytes(), (self.root/"source.py").read_bytes())
        with self.assertRaises(FileExistsError):
            prepare.copy_sources(self.root, plan, target)

    def test_hash_mismatch_creates_no_output(self):
        self.rows[0]["sha256"] = "0"*64
        plan, _ = prepare.plan(self.rows, ["source-a"])
        target = self.root/"not-created"
        with self.assertRaises(ValueError):
            prepare.copy_sources(self.root, plan, target)
        self.assertFalse(target.exists())

    def test_reserved_manifest_collision_rejected(self):
        self.rows[0]["restore_relative"] = "source-manifest.json"
        plan, _ = prepare.plan(self.rows, ["source-a"])
        target = self.root/"not-created"
        with self.assertRaises(ValueError):
            prepare.copy_sources(self.root, plan, target)
        self.assertFalse(target.exists())

    def test_mismatched_source_dependency_is_not_substituted(self):
        self.rows[0]["dependency_ids"] = ["missing-module"]
        with self.assertRaises(ValueError):
            prepare.plan(self.rows, ["source-a"])

    def test_source_companions_are_copied_once_with_hashes(self):
        helper = self.root/"config.py"
        helper.write_text("VALUE = None\n", encoding="utf-8")
        companion = dict(path="config.py", restore_relative="config.py",
                         sha256=hashlib.sha256(helper.read_bytes()).hexdigest())
        for row in self.rows:
            row["companion_files"] = [companion]
        rows, _ = prepare.plan(self.rows, ["source-a"])
        out = self.root/"with-config"
        records = prepare.copy_sources(self.root, rows, out)
        self.assertEqual(len(records), 3)
        self.assertEqual((out/"config.py").read_bytes(), helper.read_bytes())
        self.assertEqual(sum(r["role"] == "companion" for r in records), 1)

    def test_companion_collision_and_hash_fail_before_writing(self):
        self.rows[0]["companion_files"] = [dict(path="_lib.py", restore_relative="scripts/reader.py",
            sha256=self.rows[1]["sha256"])]
        rows, _ = prepare.plan(self.rows, ["source-a"])
        target = self.root/"no-collision"
        with self.assertRaises(ValueError):
            prepare.copy_sources(self.root, rows, target)
        self.assertFalse(target.exists())
        self.rows[0]["companion_files"][0]["restore_relative"] = "config.py"
        self.rows[0]["companion_files"][0]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            prepare.copy_sources(self.root, rows, target)
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
