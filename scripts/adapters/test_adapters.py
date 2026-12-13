"""Resource-free invariants and CLI checks for the public guarded adapters."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

import csr_grouped as csr
import taskforce_tokens as tokens


CSR_PROFILE = {
    "schema": 1,
    "allowed_text_controls": [1],
    "commands": [
        {"op": "0602", "kind": "fixed", "bytes": 4, "label_id_offset": 0},
        {"op": "0100", "kind": "fixed", "bytes": 4, "target_id_offset": 0},
        {"op": "0601", "kind": "text", "prefix_bytes": 0, "suffix_bytes": 0},
        {"op": "0411", "kind": "text", "prefix_bytes": 1, "suffix_bytes": 4, "target_id_offset": 0},
        {"op": "0702", "kind": "fixed", "bytes": 11, "target_id_offset": 7},
        {"op": "0102", "kind": "fixed", "bytes": 0},
    ],
}
TOKEN_PROFILE = {
    "schema": 1, "name_mark": "○", "commands": ["WAIT", "SHOW"],
    "comment_prefixes": ["//", "#"], "macro_prefixes": ["@"],
    "allow_assignments": True, "strip_body_indent": False,
}


def csr_fixture():
    """Two labels, two text shapes, forward/backward references, opaque bytes."""
    parts = [
        b"\x06\x02" + struct.pack("<I", 7),
        b"\x06\x01" + b"synthetic-a\x01b\0",
        b"\x04\x11\xa5" + b"option\0" + struct.pack("<I", 9),
        b"\x07\x02" + b"opaque!" + struct.pack("<I", 7),
        b"\x06\x02" + struct.pack("<I", 9),
        b"\x01\x00" + struct.pack("<I", 7),
        b"\x01\x02",
    ]
    second = sum(map(len, parts[:4]))
    return b"CSR1.00\0" + struct.pack("<I", 28) + struct.pack("<4I", 7, 0, 9, second) + b"".join(parts)


def edit_document(data, replacements, profile=CSR_PROFILE):
    return {"schema": "csr-text-edits/1", "source_sha256": csr.sha256(data),
            "profile_sha256": csr.profile_hash(profile), "replacements": replacements}


class CsrTests(unittest.TestCase):
    def test_no_op_is_byte_identical(self):
        data = csr_fixture()
        self.assertEqual(csr.rewrite(data, CSR_PROFILE, edit_document(data, [])), data)

    def test_longer_and_shorter_text_relocate_labels_and_preserve_references(self):
        data = csr_fixture()
        before = csr.parse(data, CSR_PROFILE)
        replacements = [{"index": 1, "before": before["records"][1]["text"], "after": "expanded-synthetic-text"},
                        {"index": 2, "before": "option", "after": "x"}]
        result = csr.rewrite(data, CSR_PROFILE, edit_document(data, replacements))
        after = csr.parse(result, CSR_PROFILE)
        delta = len("expanded-synthetic-text".encode()) - len(before["records"][1]["text"].encode()) - 5
        self.assertEqual(after["labels"][1]["relative"], before["labels"][1]["relative"] + delta)
        self.assertEqual(after["records"][2]["prefix_hex"], "a5")
        self.assertEqual(after["records"][2]["target_id"], 9)
        for index in (0, 3, 4, 5, 6):
            self.assertEqual(after["records"][index]["raw_hex"], before["records"][index]["raw_hex"])
        inverse = edit_document(result, [{"index": r["index"], "before": after["records"][r["index"]]["text"],
                                          "after": r["before"]} for r in replacements])
        self.assertEqual(csr.rewrite(result, CSR_PROFILE, inverse), data)

    def test_unknown_opcode_and_trailing_fragment_rejected(self):
        for bad in (csr_fixture() + b"\xff\xff", csr_fixture() + b"\x01"):
            with self.subTest(tail=bad[-2:]), self.assertRaises(csr.FormatError):
                csr.parse(bad, CSR_PROFILE)

    def test_header_ranges_and_duplicate_labels_rejected(self):
        for size in (0, 13, 0xffffffff):
            bad = bytearray(csr_fixture())
            struct.pack_into("<I", bad, 8, size)
            with self.subTest(size=size), self.assertRaises(csr.FormatError):
                csr.parse(bytes(bad), CSR_PROFILE)
        bad = bytearray(csr_fixture())
        struct.pack_into("<I", bad, 20, 7)
        with self.assertRaises(csr.FormatError):
            csr.parse(bytes(bad), CSR_PROFILE)

    def test_label_must_point_to_matching_definition_boundary(self):
        for offset in (1, 6, 0xffffffff):
            bad = bytearray(csr_fixture())
            struct.pack_into("<I", bad, 16, offset)
            with self.subTest(offset=offset), self.assertRaises(csr.FormatError):
                csr.parse(bytes(bad), CSR_PROFILE)

    def test_undefined_target_and_truncated_target_rejected(self):
        bad = bytearray(csr_fixture())
        rec = csr.parse(bytes(bad), CSR_PROFILE)["records"][2]
        struct.pack_into("<I", bad, rec["end"] - 4, 123)
        with self.assertRaises(csr.FormatError):
            csr.parse(bytes(bad), CSR_PROFILE)
        with self.assertRaises(csr.FormatError):
            csr.parse(csr_fixture()[:-4], CSR_PROFILE)

    def test_missing_nul_invalid_utf8_and_controls_rejected(self):
        for payload in (b"missing-end", b"\xff\0", b"x\x02\0"):
            data = b"CSR1.00\0" + struct.pack("<I", 12) + b"\x06\x01" + payload
            with self.subTest(payload=payload), self.assertRaises(csr.FormatError):
                csr.parse(data, CSR_PROFILE)

    def test_stale_identity_and_wrong_before_text_rejected(self):
        data = csr_fixture()
        document = edit_document(data, [{"index": 1, "before": "incorrect", "after": "new"}])
        for field in ("source_sha256", "profile_sha256", None):
            bad = deepcopy(document)
            if field:
                bad[field] = "0" * 64
            with self.subTest(field=field), self.assertRaises(csr.FormatError):
                csr.rewrite(data, CSR_PROFILE, bad)

    def test_duplicate_nontext_out_of_range_and_nul_edits_rejected(self):
        data = csr_fixture()
        text = csr.parse(data, CSR_PROFILE)["records"][1]["text"]
        valid = {"index": 1, "before": text, "after": "new"}
        cases = [[valid, valid], [{"index": 0, "before": "", "after": "x"}],
                 [{"index": True, "before": text, "after": "x"}],
                 [{"index": 99, "before": "", "after": "x"}],
                 [{"index": 1, "before": text, "after": "bad\0text"}]]
        for replacements in cases:
            with self.subTest(replacements=replacements), self.assertRaises(csr.FormatError):
                csr.rewrite(data, CSR_PROFILE, edit_document(data, replacements))

    def test_ambiguous_profile_and_out_of_range_reference_rejected(self):
        cases = []
        p = deepcopy(CSR_PROFILE); p["commands"].append(p["commands"][0]); cases.append(p)
        p = deepcopy(CSR_PROFILE); p["commands"][1]["target_id_offset"] = 1; cases.append(p)
        p = deepcopy(CSR_PROFILE); p["commands"][0]["bytes"] = True; cases.append(p)
        p = deepcopy(CSR_PROFILE); p["commands"][0]["kind"] = "guess"; cases.append(p)
        for profile in cases:
            with self.subTest(profile=profile), self.assertRaises(csr.FormatError):
                csr.parse(csr_fixture(), profile)


class TokenTests(unittest.TestCase):
    def test_source_ledger_spans_reconstruct_exact_bytes(self):
        data = "// synthetic\r\nWAIT 1\r\n○仮役,voice-key\r\nあ＠\r\n　い＠\t \r\n\r\nう\r\n".encode("cp932")
        result = tokens.parse(data, TOKEN_PROFILE)
        self.assertEqual(b"".join(bytes.fromhex(r["raw_hex"]) for r in result["lines"]), data)
        self.assertEqual(len(result["messages"]), 2)
        first = result["messages"][0]
        self.assertEqual((first["speaker_key"], first["voice_key"]), ("仮役", "voice-key"))
        self.assertEqual(first["line_start"], 3)
        self.assertIsNone(result["messages"][1]["speaker_key"])
        span = data[first["offset"]:first["offset"] + first["length"]]
        self.assertEqual(first["raw_sha256"], hashlib.sha256(span).hexdigest())
        self.assertEqual(first["text_lines"], ["あ＠", "　い＠\t "])

    def test_projection_is_explicit_and_keeps_original_tokens(self):
        data = "○仮役,voice\nあ＠\nい＠\n".encode("cp932")
        result = tokens.parse(data, TOKEN_PROFILE)
        snapshot = deepcopy(result)
        policy = {"schema": 1, "remove_sequences": ["＠"], "aliases": {"仮役": "表示役"}}
        self.assertEqual(tokens.project_reading(result, policy)[0]["text"], "表示役あい")
        self.assertEqual(result, snapshot)
        self.assertEqual(len(result["messages"]), 1)

    def test_ascii_indent_policy_is_explicit(self):
        data = "  ○仮役\n \tあ \t\n".encode("cp932")
        preserved = tokens.parse(data, TOKEN_PROFILE)
        self.assertEqual(preserved["messages"][0]["text_lines"], [" \tあ \t"])
        profile = deepcopy(TOKEN_PROFILE); profile["strip_body_indent"] = True
        stripped = tokens.parse(data, profile)
        self.assertEqual(stripped["messages"][0]["text_lines"], ["あ \t"])
        self.assertEqual(preserved["messages"][0]["raw_sha256"], stripped["messages"][0]["raw_sha256"])

    def test_prefix_roles_do_not_become_messages(self):
        data = "# comment\n@synthetic\nvalue(1)=2\nSHOW item\n\nあ\n".encode("cp932")
        result = tokens.parse(data, TOKEN_PROFILE)
        self.assertEqual([r["role"] for r in result["lines"]],
                         ["comment", "macro_call", "assignment", "command", "blank", "body"])
        self.assertEqual(len(result["messages"]), 1)

    def test_unknown_ascii_and_mid_token_statements_rejected(self):
        for source in ("UNKNOWN x\n", ":label\n", "あ\nWAIT 1\n", "あ\n// comment\n", "あ\n@macro\n"):
            with self.subTest(source=source), self.assertRaises(tokens.FormatError):
                tokens.parse(source.encode("cp932"), TOKEN_PROFILE)

    def test_invalid_encoding_controls_and_bare_cr_rejected(self):
        for data in (b"\x81", b"\x81\0", b"a\v", "あ\rい".encode("cp932")):
            with self.subTest(data=data), self.assertRaises(tokens.FormatError):
                tokens.parse(data, TOKEN_PROFILE)

    def test_empty_or_second_speaker_rejected(self):
        for source in ("○\nあ\n", "○仮役\n\n", "あ\n○仮役\nい\n"):
            with self.subTest(source=source), self.assertRaises(tokens.FormatError):
                tokens.parse(source.encode("cp932"), TOKEN_PROFILE)

    def test_unknown_assignment_when_disabled_rejected(self):
        profile = deepcopy(TOKEN_PROFILE); profile["allow_assignments"] = False
        with self.assertRaises(tokens.FormatError):
            tokens.parse(b"value=1\n", profile)

    def test_ambiguous_prefix_or_name_mark_rejected(self):
        cases = []
        p = deepcopy(TOKEN_PROFILE); p["macro_prefixes"] = ["/"]; cases.append(p)
        p = deepcopy(TOKEN_PROFILE); p["comment_prefixes"] = ["○"]; cases.append(p)
        p = deepcopy(TOKEN_PROFILE); p["commands"] = ["WAIT", "wait"]; cases.append(p)
        p = deepcopy(TOKEN_PROFILE); p["name_mark"] = "A"; cases.append(p)
        for profile in cases:
            with self.subTest(profile=profile), self.assertRaises(tokens.FormatError):
                tokens.parse("あ\n".encode("cp932"), profile)

    def test_projection_empty_message_and_overlapping_removals_rejected(self):
        result = tokens.parse("＠\n".encode("cp932"), TOKEN_PROFILE)
        for sequences in (["＠"], ["＠", "＠＠"]):
            with self.subTest(sequences=sequences), self.assertRaises(tokens.FormatError):
                tokens.project_reading(result, {"schema": 1, "remove_sequences": sequences, "aliases": {}})


class CliTests(unittest.TestCase):
    def run_tool(self, name, *args):
        return subprocess.run([sys.executable, "-B", str(Path(__file__).with_name(name)), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8")

    def test_csr_cli_roundtrip_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="adapter-fixture-") as name:
            folder = Path(name); source = folder / "source.csr"; profile = folder / "profile.json"
            source.write_bytes(csr_fixture()); profile.write_text(json.dumps(CSR_PROFILE), encoding="utf-8")
            records = folder / "records.json"
            process = self.run_tool("csr_grouped.py", "inspect", source, "--profile", profile, "--out", records)
            self.assertEqual(process.returncode, 0, process.stderr)
            exported = json.loads(records.read_text(encoding="utf-8"))
            self.assertTrue(exported["no_op_identical"])
            edits = folder / "edits.json"; output = folder / "new.csr"
            edits.write_text(json.dumps(edit_document(source.read_bytes(), [])), encoding="utf-8")
            process = self.run_tool("csr_grouped.py", "rewrite", source, "--profile", profile,
                                    "--edits", edits, "--out", output)
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertEqual(output.read_bytes(), source.read_bytes())
            process = self.run_tool("csr_grouped.py", "rewrite", source, "--profile", profile,
                                    "--edits", edits, "--out", output)
            self.assertNotEqual(process.returncode, 0)
            self.assertEqual(output.read_bytes(), source.read_bytes())

    def test_token_cli_export_and_no_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="adapter-fixture-") as name:
            folder = Path(name); source = folder / "source.txt"; profile = folder / "profile.json"
            source.write_bytes("あ\n".encode("cp932")); profile.write_text(json.dumps(TOKEN_PROFILE), encoding="utf-8")
            output = folder / "records.json"
            process = self.run_tool("taskforce_tokens.py", source, "--profile", profile, "--out", output)
            self.assertEqual(process.returncode, 0, process.stderr)
            exported = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(exported["messages"][0]["text_lines"], ["あ"])
            original = output.read_bytes()
            process = self.run_tool("taskforce_tokens.py", source, "--profile", profile, "--out", output)
            self.assertNotEqual(process.returncode, 0)
            self.assertEqual(output.read_bytes(), original)

    def test_json_duplicate_keys_rejected(self):
        with tempfile.TemporaryDirectory(prefix="adapter-fixture-") as name:
            path = Path(name) / "profile.json"
            path.write_text('{"schema":1,"schema":1}', encoding="utf-8")
            for module in (csr, tokens):
                with self.subTest(module=module.__name__), self.assertRaises(ValueError):
                    module.load_json(path)


if __name__ == "__main__":
    unittest.main()
