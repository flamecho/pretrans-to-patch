"""Resource-free checks: a nonblank .notdef must not establish coverage."""

import unittest

from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

from check_font_source_coverage import audit_font


def source_font(mapping):
    font = TTFont()
    font.setGlyphOrder([".notdef", "uni4E2D", "space"])
    table = newTable("cmap")
    table.tableVersion = 0
    subtable = CmapSubtable.newSubtable(4)
    subtable.platformID, subtable.platEncID, subtable.language = 3, 1, 0
    subtable.cmap = mapping
    table.tables = [subtable]
    font["cmap"] = table
    return font


class SourceCoverageTests(unittest.TestCase):
    def test_real_mapping_and_intentional_space_are_source_supported(self):
        report = audit_font(source_font({0x4E2D: "uni4E2D", 32: "space"}), "中中 \r\n")
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["checked_characters"], 2)
        self.assertFalse(report["native_coverage_or_runtime_proven"])

    def test_no_cmap_entry_is_not_covered(self):
        report = audit_font(source_font({}), "中")
        self.assertEqual(report["missing_source_mappings"], ["U+4E2D"])

    def test_notdef_mapping_is_not_coverage(self):
        report = audit_font(source_font({0x4E2D: ".notdef"}), "中")
        self.assertEqual(report["status"], "FAIL")
        self.assertEqual(report["characters"][0]["source_glyph_id"], 0)

    def test_missing_format_control_is_not_automatically_exempt(self):
        report = audit_font(source_font({0x4E2D: "uni4E2D"}), "中\u200b")
        self.assertEqual(report["missing_source_mappings"], ["U+200B"])
        self.assertEqual(report["control_characters_requiring_native_review"], ["U+200B"])

    def test_corrupt_glyph_reference_is_not_coverage(self):
        report = audit_font(source_font({0x4E2D: "absent_glyph"}), "中")
        self.assertEqual(report["status"], "FAIL")

    def test_empty_repertoire_does_not_pass(self):
        self.assertEqual(audit_font(source_font({}), "\r\n")["status"], "FAIL")


if __name__ == "__main__":
    unittest.main()
