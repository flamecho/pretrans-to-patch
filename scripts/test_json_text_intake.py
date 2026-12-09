"""Resource-free JSON intake regressions; does not load or modify any game."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib.json_text_intake import parse_text_json, string_leaves


class JsonTextIntakeTests(unittest.TestCase):
    def test_strict_json_and_exact_escaped_controls(self):
        result = parse_text_json('{"text":"首段\\r\\n次段\\t㌣"}')
        self.assertEqual(result.mode, "strict")
        self.assertIsNone(result.strict_error)
        self.assertEqual(result.value["text"], "首段\r\n次段\t㌣")

    def test_raw_controls_require_opt_in(self):
        with self.assertRaises(json.JSONDecodeError):
            parse_text_json('{"text":"首段\r\n次段"}')

    def test_reported_fallback_preserves_paragraphs_and_tokens(self):
        raw = '{"text":"首段\r\n\r\n㌣\\\"！\t次段"}'
        result = parse_text_json(raw, allow_unescaped_controls=True)
        self.assertEqual(result.mode, "unescaped-controls")
        self.assertEqual(result.value["text"], '首段\r\n\r\n㌣"！\t次段')
        self.assertIsInstance(result.strict_error["offset"], int)
        self.assertEqual(json.loads(json.dumps(result.value)), result.value)
        self.assertIn("\r\n\r\n", raw)

    def test_broken_syntax_remains_failure(self):
        for raw in ('{"text":"首\n次",}', '{"text":"unfinished', '["x"] trailing'):
            with self.subTest(raw=raw), self.assertRaises(json.JSONDecodeError):
                parse_text_json(raw, allow_unescaped_controls=True)

    def test_duplicate_nested_keys_never_overwrite(self):
        for raw in ('{"x":1,"x":2}', '{"data":{"x":"一\n二","x":3}}'):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "Duplicate"):
                parse_text_json(raw, allow_unescaped_controls=True)

    def test_nonfinite_constants_rejected(self):
        for raw in ('NaN', '[Infinity]', '{"x":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaisesRegex(ValueError, "Non-JSON"):
                parse_text_json(raw, allow_unescaped_controls=True)

    def test_leaves_keep_identity_and_do_not_classify_visibility(self):
        value = {"text": "对白", "internal": "scene01", "data": [3, None, {"name": "名字"}]}
        self.assertEqual(list(string_leaves(value)), [
            (("text",), "对白"), (("internal",), "scene01"), (("data", 2, "name"), "名字")])

    def test_bytes_are_not_silently_decoded(self):
        with self.assertRaises(TypeError):
            parse_text_json(b'{}')


if __name__ == "__main__":
    unittest.main()
