"""Resource-free positive/negative controls for saved TMP append validation."""
from copy import deepcopy
import unittest
from verify_tmp_sparse_append import AuditError, verify_tmp_append


def fixture():
    old = {'m_AtlasPopulationMode': 0, 'm_AtlasTextureIndex': 0,
           'm_IsMultiAtlasTexturesEnabled': 0, 'm_AtlasTextures': [{'m_FileID': 0, 'm_PathID': 1}],
           'm_AtlasWidth': 10, 'm_AtlasHeight': 10, 'm_AtlasPadding': 1,
           'm_CharacterTable': [{'m_Unicode': 65, 'm_GlyphIndex': 1}],
           'm_GlyphTable': [{'m_Index': 1, 'm_AtlasIndex': 0,
                             'm_GlyphRect': {'m_X': 2, 'm_Y': 7, 'm_Width': 1, 'm_Height': 1},
                             'm_Metrics': {'m_HorizontalAdvance': 3.0}}],
           'm_UsedGlyphRects': [{'m_X': 1, 'm_Y': 6, 'm_Width': 3, 'm_Height': 3}],
           'm_FaceInfo': {'m_PointSize': 12, 'm_AscentLine': 8.0}}
    new = deepcopy(old)
    new['m_CharacterTable'].append({'m_Unicode': 0x50D5, 'm_GlyphIndex': 2})
    new['m_GlyphTable'].append({'m_Index': 2, 'm_AtlasIndex': 0,
                              'm_GlyphRect': {'m_X': 2, 'm_Y': 2, 'm_Width': 1, 'm_Height': 1},
                              'm_Metrics': {'m_HorizontalAdvance': 3.0}})
    new['m_UsedGlyphRects'].append({'m_X': 1, 'm_Y': 1, 'm_Width': 3, 'm_Height': 3})
    a = bytearray(100)
    a[2 * 10 + 2] = 240
    b = a.copy()
    b[7 * 10 + 2] = 240
    return old, new, bytes(a), bytes(b), [{'codepoint': 0x50D5, 'glyph_index': 2}]


class SparseTests(unittest.TestCase):
    def test_bottom_left_to_top_left_and_preservation(self):
        report = verify_tmp_append(*fixture())
        self.assertEqual(report['glyphs_added'][0]['top_left_box'], [1, 6, 4, 9])
        self.assertEqual(report['raster']['changed_pixels'], 1)

    def test_old_metrics_refused(self):
        old, new, a, b, additions = fixture()
        new['m_GlyphTable'][0]['m_Metrics']['m_HorizontalAdvance'] = 4.0
        with self.assertRaises(AuditError):
            verify_tmp_append(old, new, a, b, additions)

    def test_global_metadata_refused(self):
        old, new, a, b, additions = fixture()
        new['m_FaceInfo']['m_AscentLine'] = 9.0
        with self.assertRaises(AuditError):
            verify_tmp_append(old, new, a, b, additions)

    def test_outside_pixels_refused(self):
        old, new, a, b, additions = fixture()
        b = bytearray(b)
        b[99] = 200
        with self.assertRaises(AuditError):
            verify_tmp_append(old, new, a, bytes(b), additions)

    def test_occupied_tail_refused(self):
        old, new, a, b, additions = fixture()
        a = bytearray(a)
        a[7 * 10 + 3] = 1
        with self.assertRaises(AuditError):
            verify_tmp_append(old, new, bytes(a), b, additions)

    def test_duplicate_codepoint_refused(self):
        old, new, a, b, additions = fixture()
        new['m_CharacterTable'][-1]['m_Unicode'] = 65
        additions[0]['codepoint'] = 65
        with self.assertRaises(AuditError):
            verify_tmp_append(old, new, a, b, additions)

    def test_wrong_tile_orientation_refused(self):
        old, new, a, _, additions = fixture()
        b = bytearray(a)
        b[2 * 10 + 2] = 250
        with self.assertRaises(AuditError):
            verify_tmp_append(old, new, a, bytes(b), additions)


if __name__ == '__main__':
    unittest.main()
