"""Verify final font GDI coverage and approved-sample pixel identity."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
import ctypes as C
import hashlib
import json
import sys
import unicodedata
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
FONT = WORK / 'patch-payload/fonts/GrimmDC-SourceHanSansSC-Regular.otf'
FAMILY = 'GrimmDC Source Han Sans SC'
sys.path.insert(0, str(WORK))
from native_gdi_preview import add_font, remove_font, create_dc, select_object, delete_dc, delete_object, create_font, get_face, get_indices, NativeFonts
from intake_grimmdc import save, progress

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def lf_for(face, size=20):
    import struct
    return struct.pack('<5i8B', -size, 0, 0, 0, 400, 0, 0, 0, 128, 0, 0, 3, 0) + face.encode('utf-16-le').ljust(64, b'\x00')

def main():
    rows = [json.loads(line) for line in (WORK / 'story-translation-candidates.jsonl').read_text('utf8').splitlines()]
    vm = [json.loads(line) for line in (WORK / 'vm-surface-translation-candidates.jsonl').read_text('utf8').splitlines()]
    aux = [json.loads(line) for line in (WORK / 'auxiliary-frozen-translations.jsonl').read_text('utf8').splitlines()]
    text = (REPORT / 'original-visible-body-characters.txt').read_text('utf8')
    for row in rows:
        text += row.get('translation_candidate_body') or ''
    for row in vm:
        text += row.get('translation_candidate') or ''
    for row in aux:
        text += row['source'] + row['frozen_translation']
    required = {c for c in text if unicodedata.category(c) not in ('Cc', 'Cf')}
    required.update((chr(code) for code in range(32, 127)))
    required.update((chr(code) for code in range(160, 256)))
    font = TTFont(FONT)
    cmap = font.getBestCmap()
    missing_cmap = sorted((c for c in required if ord(c) not in cmap))
    assert not missing_cmap, missing_cmap[:50]
    assert add_font(str(FONT), 16, None) > 0
    try:
        dc = create_dc(None)
        handle = create_font(C.create_string_buffer(lf_for(FAMILY)))
        assert handle
        old = select_object(dc, handle)
        try:
            actual = C.create_unicode_buffer(128)
            assert get_face(dc, 128, actual)
            joined = ''.join(sorted(required))
            indices = (C.c_uint16 * len(joined))()
            assert get_indices(dc, joined, len(joined), indices, 1) != 4294967295
            missing_gdi = [char for char, glyph in zip(joined, indices) if glyph in (0, 65535)]
            assert not missing_gdi, missing_gdi[:50]
        finally:
            select_object(dc, old)
            delete_object(handle)
            delete_dc(dc)
        native = NativeFonts()
        approved = json.loads((REPORT / 'approved-font-preview-v3.json').read_text('utf8'))
        old_raster = json.loads((REPORT / 'native-font-preview-raster-evidence.json').read_text('utf8'))
        white = json.loads((REPORT / 'font-whiteness-preview-v3.json').read_text('utf8'))
        ten = '少女世界物語運命夢愛'
        test_samples = []
        for size in (16, 20, 24, 29):
            mask, edge, audit = native.render(FAMILY, size, ten)
            expected = next((row for row in old_raster['samples'] if row['face'] == 'GrimmDC Sans Sample' and row['size'] == size and (row['sample'] == ten)))
            assert sha(mask.tobytes()) == expected['sha256'], (size, sha(mask.tobytes()), expected['sha256'])
            assert sha(edge.tobytes()) == expected['native_edge_sha256'], size
            lut = [round(255 * (i / 255) ** 0.65) for i in range(256)]
            whitened = bytes((lut[value] for value in mask.tobytes()))
            approved_mask = next((sample for sample in white['samples'] if sample['level'] == 'moderate' and sample['sample'] == str(size)))
            assert sha(whitened) == approved_mask['output_mask_sha256'], size
            test_samples.append({'size': size, 'native_mask_sha256': sha(mask.tobytes()), 'unchanged_edge_sha256': sha(edge.tobytes()), 'approved_whitened_sha256': sha(whitened), 'preview_identity': True})
        bounds_chars = '(),；ｙ'
        mask, edge, audit = native.render(FAMILY, 20, bounds_chars)
        mask.save(WORK / 'patch-payload' / 'fonts' / 'full-font-bounds-probe.png')
        edge.save(WORK / 'patch-payload' / 'fonts' / 'full-font-bounds-probe-edge.png')
        rows_pixels = [sum(mask.crop((0, y, mask.width, y + 1)).getdata()) for y in range(mask.height)]
        bounds = {'characters': bounds_chars, 'mask_size': mask.size, 'top_row_coverage': rows_pixels[0], 'bottom_row_coverage': rows_pixels[-1], 'nonzero_rows': [i for i, value in enumerate(rows_pixels) if value], 'mask_sha256': sha(mask.tobytes()), 'limitation': 'GDI mask edge audit only; comparing to the outlined metric preflight and original advances.'}
        result = {'font': str(FONT), 'sha256': sha(FONT.read_bytes()), 'face_selected_by_GDI': actual.value, 'weight': 400, 'required_characters': len(required), 'cmap_missing': [], 'gdi_missing': [], 'approved_samples': test_samples, 'approved_preview_hashes_identical': True, 'vertical_bounds_probe': bounds, 'runtime_tested': False, 'game_launched': False}
        save(REPORT / 'full-patch-font-verification.json', result)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        progress(f"正式字库已重制并通过{len(required)}{_ptp_config.value('text_data_be117e717c')}")
    finally:
        assert remove_font(str(FONT), 16, None)
if __name__ == '__main__':
    main()
