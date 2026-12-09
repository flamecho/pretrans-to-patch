"""Resource-free tests for the native bitmap audit; no files are generated."""
from copy import deepcopy
from _lib.uf_font import Font, write_font, utf8key
from audit_indexed_uf_metrics import audit


def fixture():
    header = bytearray(32)
    header[:2] = b'UF'
    header[8:16] = b'opaque01'
    prefix = bytearray(72)
    # Nonzero transparent index, nonmonotonic opacity and opaque black outline.
    colors = [(0, 0, 0, 255), (255, 255, 255, 255)] + [(0, 0, 0, 0)] * 14
    colors[7] = (255, 255, 255, 64)
    for i, color in enumerate(colors):
        prefix[8 + i*4:12 + i*4] = bytes(color)
    return Font(bytes(header), bytes(prefix), b'footer',
                [(3, 2, bytes([0x12, 0x20, 0x22, 0x22, 0x72, 0x22, 0x22, 0x22])),
                 (3, 2, bytes([0x22, 0x22, 0x22, 0x22, 0x01, 0x22, 0x22, 0x22]))],
                {utf8key('2'): 0, utf8key('中'): 1})


def main():
    original = fixture()
    source = write_font(original)
    same = audit(source, source, '2中缺', allowed_changes='2')
    assert same['declared_scope_pass'] and same['changed_glyphs'] == []
    assert same['samples'][0]['before']['alpha_bbox'] == [0, 0, 1, 1]
    assert same['samples'][1]['before']['alpha_bbox'] == [0, 1, 2, 2]  # black is visible
    assert same['samples'][2]['before'] == {'present': False}
    extended = deepcopy(original)
    w, h, pixels = extended.glyphs[0]
    extended.glyphs[0] = w, 3, pixels + bytes([0x22] * 4)
    actual = audit(source, write_font(extended), '2中', allowed_changes='2')
    assert actual['declared_scope_pass'] and actual['changed_glyphs'] == ['2']
    assert actual['samples'][0]['before']['alpha_bbox'] == actual['samples'][0]['after']['alpha_bbox']
    # Larger storage alone does not enlarge the glyph.
    assert actual['samples'][0]['ink_height_ratio'] == 1
    assert audit(source, write_font(extended), '2', allowed_changes='中')['declared_scope_pass'] is False
    changed_palette = deepcopy(original)
    p = bytearray(changed_palette.prefix)
    p[8:12] = bytes((0, 0, 0, 0))
    changed_palette.prefix = bytes(p)
    assert audit(source, write_font(changed_palette), '中', allowed_changes='2')['declared_scope_pass'] is False
    for threshold in (0, 256):
        try:
            audit(source, source, '2', alpha_threshold=threshold)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid alpha threshold accepted')
    low = audit(source, source, '2', alpha_threshold=32)
    assert low['samples'][0]['before']['ink_height'] == 2
    print('PASS: palette-decoded ink, storage-vs-size, declared diff scope, missing glyphs and thresholds')


if __name__ == '__main__':
    main()
