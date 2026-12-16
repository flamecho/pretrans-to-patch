import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

from qoo_psp_ks import inspect, project_record, scan, tag_at


PROFILE = {
    "schema": "qoo-ks-source/1",
    "blocks": ["MESSAGE", "BACKLOG"],
    "ignored_opening_tails": {},
    "ignored_inline": ["BR", "F", "/F", "BE"],
    "name_values": {"firstname": "合成名", "familyname": "合成姓"},
}


class QooSourceTests(unittest.TestCase):
    def test_soft_lines_and_macros(self):
        data = ('*empty\r\r\n*next\r\r\n[message window="heroine"]\r\r\n'
                '\t前。[br][F style="a"]後。[/F][be]\r\r\n'
                '[print value="FirstName"][print value="familyname"]\r\r\n'
                '[/message]\r\r\n').encode("cp932")
        result = scan(data, PROFILE)
        self.assertEqual(result["source_bytes"], len(data))
        self.assertEqual([item["command_index"] for item in result["labels"]], [0, 0])
        record = result["records"][0]
        self.assertEqual(record["byte_end"], len(data))
        self.assertEqual(project_record(record, PROFILE)["text"], "前。後。合成名合成姓")
        self.assertNotIn("speaker", record)
        self.assertFalse(result["click_boundaries_verified"])

    def test_quoted_delimiters(self):
        result = tag_at('[name value="a];b" other=\'x]y\']tail')
        self.assertEqual(result[1], {"value": "a];b", "other": "x]y"})
        self.assertEqual('[name value="a];b" other=\'x]y\']tail'[result[2]:], "tail")

    def test_exact_header_anomaly(self):
        data = '[message]X\n「！」\n[/message]\n'.encode("cp932")
        with self.assertRaises(ValueError):
            scan(data, PROFILE)
        profile = copy.deepcopy(PROFILE)
        profile["ignored_opening_tails"] = {"MESSAGE": ["X"]}
        result = scan(data, profile)
        self.assertEqual(result["opening_tail_anomalies"][0]["tail"], "X")
        self.assertEqual(project_record(result["records"][0], profile)["text"], "「！」")

    def test_repetitions_not_deduplicated(self):
        data = ('[message]\n同文。\n[/message]\n' * 2).encode("cp932")
        records = scan(data, PROFILE)["records"]
        self.assertEqual(len(records), 2)
        self.assertNotEqual(records[0]["byte_offset"], records[1]["byte_offset"])

    def test_refusals(self):
        for data in (b"[message]\na", b"[message]\na\n[/message]x\n",
                     b"unknown\n", b"\x81", b"\0", b"[broken\n",
                     b"[x a=1 a=2]\n", b"[/message]\n"):
            with self.subTest(data=data):
                with self.assertRaises((ValueError, UnicodeError)):
                    scan(data, PROFILE)
        for body in ('[print value="unknown"]', '[wait]', '[print value="firstname" x=1]'):
            record = scan(("[message]\n" + body + "\n[/message]").encode("cp932"), PROFILE)["records"][0]
            with self.assertRaises(ValueError):
                project_record(record, PROFILE)

    def test_cli_and_no_overwrite(self):
        root_value = os.environ.get("VN_TEST_TMPDIR")
        if not root_value:
            self.fail("Set VN_TEST_TMPDIR to a new, registered synthetic test directory")
        root = Path(root_value)
        root.mkdir(exist_ok=False)
        source = root / "synthetic.ks"
        profile = root / "profile.json"
        output = root / "records.json"
        source.write_bytes("[message]\n合成。\n[/message]\n".encode("cp932"))
        profile.write_text(json.dumps(PROFILE, ensure_ascii=False), encoding="utf-8")
        command = [sys.executable, "-B", "-X", "utf8", str(Path(__file__).with_name("qoo_psp_ks.py")),
                   str(source), "--profile", str(profile), "--out", str(output)]
        result = subprocess.run(command, cwd=root, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(output.read_text(encoding="utf-8"))["records"][0]["projection"]["text"], "合成。")
        prior = output.read_bytes()
        with self.assertRaises(FileExistsError):
            inspect(source, PROFILE, output)
        with self.assertRaises(FileExistsError):
            inspect(source, PROFILE, source)
        self.assertEqual(output.read_bytes(), prior)


if __name__ == "__main__":
    unittest.main()
