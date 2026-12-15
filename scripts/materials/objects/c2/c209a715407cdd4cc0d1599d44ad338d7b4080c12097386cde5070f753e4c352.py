"""Audit font mappings and host GDI identity for the known text repertoire."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
import sys
import unicodedata
from fontTools.ttLib import TTFont
from fontTools.pens.recordingPen import RecordingPen
WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK))
from intake_grimmdc import REPORT, save, progress
from native_gdi_preview import G, api, HANDLE, PTR, UINT, INT, add_font, remove_font, create_font, create_dc, select_object, delete_dc, delete_object, get_face, get_indices
SOURCE = WORK.parent / 'resources/fonts/GrimmDC_PC_candidates_20261206/source-han-sans/SourceHanSansSC-Regular.otf'

def main():
    donor = set((REPORT / 'donor-required-characters.txt').read_text(encoding='utf8'))
    auxiliary = set()
    for line in (WORK / 'auxiliary-frozen-translations.jsonl').read_text(encoding='utf8').splitlines():
        row = json.loads(line)
        for key in ['frozen_translation', 'target', 'zh', 'translation', 'target_frozen']:
            if key in row:
                auxiliary.update(row[key])
                break
        else:
            raise ValueError(('Missing auxiliary target selector', row.keys()))
    original = set((REPORT / 'original-visible-body-characters.txt').read_text(encoding='utf8'))
    required = donor | auxiliary | original | set('亨利艾塔0123456789Aa，。！？「」『』……——、；：（）～')
    required.discard('�')
    required = {char for char in required if unicodedata.category(char) not in ('Cc', 'Cf')}
    font = TTFont(SOURCE)
    cmap = font.getBestCmap()
    cmap_missing = ''.join(sorted((char for char in required if ord(char) not in cmap)))
    text = ''.join(sorted(required))
    (REPORT / 'font-required-repertoire-preview-stage.txt').write_text(text, encoding='utf8')
    loaded = add_font(str(SOURCE), 16, None)
    assert loaded > 0
    dc = create_dc(None)
    lf = C.create_string_buffer(92)
    C.memmove(lf, struct_font('Source Han Sans SC'), 92)
    handle = create_font(lf)
    assert handle
    old = select_object(dc, handle)
    try:
        face = C.create_unicode_buffer(128)
        assert get_face(dc, 128, face)
        get_font_data = api('GetFontData', UINT, HANDLE, UINT, UINT, PTR, UINT)
        table_hashes = []
        for table in ['name', 'CFF ', 'cmap']:
            tag = int.from_bytes(table.encode('ascii'), 'little')
            length = get_font_data(dc, tag, 0, None, 0)
            assert length not in (0, 4294967295)
            buf = C.create_string_buffer(length)
            assert get_font_data(dc, tag, 0, buf, length) == length
            expected = font.reader[table]
            assert buf.raw == expected, ('GDI selected a different font', table, face.value)
            table_hashes.append({'table': table, 'bytes': length, 'sha256': hashlib.sha256(buf.raw).hexdigest()})
        indices = (C.c_uint16 * len(text))()
        assert get_indices(dc, text, len(text), indices, 1) != 4294967295
        gdi_missing = ''.join((char for char, glyph in zip(text, indices) if glyph in (0, 65535)))
    finally:
        select_object(dc, old)
        delete_object(handle)
        delete_dc(dc)
        assert remove_font(str(SOURCE), 16, None)
    sample_font = TTFont(WORK / 'font-previews-v2/GrimmDC-Sans-Sample.otf')
    source_glyphs, target_glyphs = (font.getGlyphSet(), sample_font.getGlyphSet())
    target_cmap = sample_font.getBestCmap()
    for code, glyph_name in target_cmap.items():
        left, right = (RecordingPen(), RecordingPen())
        source_glyphs[cmap[code]].draw(left)
        target_glyphs[glyph_name].draw(right)
        assert left.value == right.value, ('Changed sample contours', chr(code))
        assert source_glyphs[cmap[code]].width == target_glyphs[glyph_name].width
    result = {'stage': 'pre-approval known corpus; final supplemented text must be reaudited', 'source_font': str(SOURCE), 'source_font_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(), 'required_unique_characters': len(required), 'donor_unique_characters_before_control_filter': len(donor), 'auxiliary_unique_characters': len(auxiliary), 'original_body_unique_characters': len(original), 'fonttools_cmap_missing': cmap_missing, 'native_gdi_missing': gdi_missing, 'gdi_actual_face': face.value, 'gdi_font_tables_match_exact_candidate': table_hashes, 'sample_contours_and_advances_equal_full_source': True, 'arbitrary_custom_name_range_guaranteed': False, 'runtime_tested': False, 'patch_built': False}
    save(REPORT / 'native-font-coverage-preview-stage.json', result)
    assert not cmap_missing and (not gdi_missing), result
    print(json.dumps(result, ensure_ascii=False, indent=2))
    progress(f'字体覆盖核验完成：已盘点正文译库、已固定界面译文、原剧情字形合计{len(required)}个有效字符，候选字体cmap及GDI均无缺字；GDI读取的name/CFF/cmap表与候选文件逐字节一致。后续新增补译仍须终检。')

def struct_font(face):
    import struct
    return struct.pack('<5i8B', -20, 0, 0, 0, 400, 0, 0, 0, 128, 0, 0, 3, 0) + face.encode('utf-16-le').ljust(64, b'\x00')
if __name__ == '__main__':
    main()
