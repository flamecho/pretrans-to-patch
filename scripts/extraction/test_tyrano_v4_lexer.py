import unittest

from tyrano_v4_lexer import parse_parameters, scan


class TyranoV4LexerTests(unittest.TestCase):
    def test_old_parameter_space_and_equals_rules(self):
        self.assertEqual(parse_parameters('tag text="a b=c" value = 7'),
                         ("tag", {"text": "ab=c", "value": "7"}))

    def test_empty_parameter_and_star(self):
        self.assertEqual(parse_parameters('tag text="" *'),
                         ("tag", {"text": "", "*": ""}))

    def test_soft_break_is_not_wait(self):
        tokens = scan("甲[r]乙[p]\n".encode("utf-8"))
        self.assertEqual([token["name"] for token in tokens],
                         ["text", "r", "text", "p"])

    def test_name_assignment_and_clear_are_not_waits(self):
        tokens = scan("#甲\n文\n#\n続[p]\n".encode("utf-8"))
        self.assertEqual([token["name"] for token in tokens],
                         ["chara_ptext", "text", "chara_ptext", "text", "p"])
        self.assertEqual(tokens[2]["pm"]["name"], "")

    def test_label_face_and_annotation(self):
        tokens = scan("*branch|表示\n#甲:smile\n".encode("utf-8"))
        self.assertEqual(tokens[0]["pm"],
                         {"label_name": "branch", "val": "表示"})
        self.assertEqual(tokens[1]["pm"], {"name": "甲", "face": "smile"})

    def test_missing_bracket_does_not_invent_wait(self):
        tokens = scan("甲[p\n乙[p]\n".encode("utf-8"))
        self.assertEqual([token["name"] for token in tokens], ["text", "text", "p"])
        self.assertEqual(tokens[1]["line"], 2)

    def test_script_brackets_are_not_scenario_tags(self):
        tokens = scan(b"@iscript\nvalue = [1,2];\n@endscript\n")
        self.assertEqual([token["name"] for token in tokens],
                         ["iscript", "text", "endscript"])
        self.assertEqual(tokens[1]["literal"], "value = [1,2];")

    def test_comments_do_not_change_physical_line_number(self):
        tokens = scan(";注記\n/*\n非表示\n*/\n甲[p]\n".encode("utf-8"))
        self.assertEqual(tokens[0]["line"], 5)
        self.assertEqual(tokens[0]["index"], 0)

    def test_unicode_line_byte_spans_and_crlf(self):
        content = "\ufeff#甲\r\n本文[p]\r\n".encode("utf-8")
        tokens = scan(content)
        self.assertEqual(tokens[1]["line_byte_start"], len("\ufeff#甲\r\n".encode("utf-8")))
        self.assertEqual(tokens[1]["line_byte_end"], len(content))
        self.assertEqual(content[tokens[1]["line_byte_start"]:tokens[1]["line_byte_end"]],
                         tokens[1]["raw_line"].encode("utf-8"))
        self.assertEqual(tokens[1]["line"], 2)
        self.assertEqual(tokens[1]["index"], 1)

    def test_escaped_indentation(self):
        tokens = scan("_　甲[p]\n".encode("utf-8"))
        self.assertEqual(tokens[0]["literal"], "　甲")

    def test_native_tab_after_tag_is_retained(self):
        tokens = scan('[tag value="x"]\t]甲[p]\n'.encode("utf-8"))
        self.assertEqual(tokens[1]["literal"], "\t]甲")

    def test_invalid_utf8_rejected(self):
        with self.assertRaises(UnicodeDecodeError):
            scan(b"\xff")


if __name__ == "__main__":
    unittest.main()
