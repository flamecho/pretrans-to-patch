"""Diagnostic archive: frozen scripts and approved glyphs in the source carrier.

Retain every original character plus the final corpus. Preserve source Texture2D
bytes, native 2048x4096 Alpha8 dimensions and its external resS read path.
This is a diagnosis candidate, not an accepted release or a managed UI repair.
"""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy
import sys
from project import *
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image
from build_font_preview import glyph_mask
from title_psarc import Psarc

def main():
    output = WORK / 'diagnostic_native_font_streamed_v2_20261205'
    assert not (output / 'probe_manifest.json').exists(), output
    media = output / 'Media'
    media.mkdir(parents=True, exist_ok=True)
    original = UnityPy.load(str(WORK / 'psarc/Media/resources.assets'))
    original_objects = {o.path_id: o for o in original.objects}
    original_font = original_objects[4384].read_typetree()
    original_texture = original_objects[10].read_typetree()
    assert original_texture['m_Width'] == 2048
    assert original_texture['m_Height'] == 4096
    assert original_texture['m_TextureFormat'] == 1
    assert original_texture['m_StreamData'] == {'offset': 0, 'size': 8388608, 'path': 'resources.assets.resS'}
    assert not original_texture['image data']
    approved = UnityPy.load(str(WORK / 'build/Media/resources.assets'))
    objects = {o.path_id: o for o in approved.objects}
    font = objects[4384].read_typetree()
    atlas = objects[10].read().image.getchannel('A')
    glyphs = {g['index']: g for g in font['m_CharacterRects']}
    frozen = json.loads((WORK / 'script_translation_frozen.json').read_text('utf8'))
    ui = json.loads((WORK / 'managed_layout_plan.json').read_text('utf8'))
    required = {ord(c) for r in frozen + ui for c in r['target'].replace('%name%', '千寻') if c not in '\r\n\t\x00'}
    original_codepoints = {g['index'] for g in original_font['m_CharacterRects']}
    codepoints = original_codepoints | required
    assert codepoints <= glyphs.keys()
    masks = {cp: glyph_mask(atlas, glyphs[cp]) for cp in codepoints}
    native_atlas = Image.new('L', (2048, 4096))
    placements = {}
    x = y = 1
    row_height = 0
    for cp in sorted(codepoints, key=lambda cp: (-masks[cp].height, -masks[cp].width, cp)):
        mask = masks[cp]
        if x + mask.width + 1 > native_atlas.width:
            x = 1
            y += row_height + 2
            row_height = 0
        assert y + mask.height + 1 <= native_atlas.height, cp
        native_atlas.paste(mask.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        placements[cp] = (x, y)
        x += mask.width + 2
        row_height = max(row_height, mask.height)
    new_glyphs = []
    for cp in sorted(codepoints):
        g = deepcopy(glyphs[cp])
        x, top = placements[cp]
        mask = masks[cp]
        g['uv'] = {'x': x / 2048, 'y': 1 - top / 4096, 'width': mask.width / 2048, 'height': -mask.height / 4096}
        g['flipped'] = False
        new_glyphs.append(g)
    font['m_CharacterRects'] = new_glyphs
    objects[4384].save_typetree(font)
    objects[10].set_raw_data(original_objects[10].get_raw_data())
    assets = media / 'resources.assets'
    stream = media / 'resources.assets.resS'
    assets.write_bytes(objects[4384].assets_file.save())
    stream.write_bytes(native_atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes())
    assert stream.stat().st_size == 8388608
    reloaded = UnityPy.load(str(assets))
    actual = {o.path_id: o for o in reloaded.objects}
    actual_font = actual[4384].read_typetree()
    actual_atlas = actual[10].read().image.getchannel('A')
    assert actual_atlas.size == (2048, 4096)
    assert actual[10].get_raw_data() == original_objects[10].get_raw_data()
    assert {g['index'] for g in actual_font['m_CharacterRects']} == codepoints
    for g in actual_font['m_CharacterRects']:
        cp = g['index']
        assert glyph_mask(actual_atlas, g).tobytes() == masks[cp].tobytes(), cp
        assert g['vert'] == glyphs[cp]['vert'] and g['advance'] == glyphs[cp]['advance'], cp
    before = UnityPy.load(str(WORK / 'build/Media/resources.assets'))
    before_objects = {o.path_id: o for o in before.objects}
    changed = {pid for pid in actual if actual[pid].get_raw_data() != before_objects[pid].get_raw_data()}
    assert changed == {10, 4384}, changed
    archive = output / 'archive.psarc'
    proof = Psarc(WORK / 'dec/archive.psarc').rebuild(archive, {'Media/resources.assets': assets.read_bytes(), 'Media/resources.assets.resS': stream.read_bytes()})
    report = {'status': 'static_verified_diagnostic_pending_user_test', 'archive': str(archive), 'archive_sha256': sha(archive), 'archive_bytes': archive.stat().st_size, 'font_glyphs': len(codepoints), 'original_characters_retained': len(original_codepoints), 'final_corpus_characters': len(required), 'missing_glyphs': [], 'atlas_size': [2048, 4096], 'used_height': y + row_height, 'original_texture_object_byte_identical': True, 'native_stream_path_preserved': True, 'glyph_pixels_vertices_advances_equal_approved': True, 'scripts_and_other_assets_equal_previous_patch': True, 'changed_objects_from_previous_patch': sorted(changed), 'psarc_members': proof, 'runtime_tested': False, 'managed_dll_expected': 'original source for this isolated resource diagnostic', 'limitation': 'Unused extra font cmap characters outside original map/corpus omitted; UI/AOT repair still pending.'}
    save(output / 'probe_manifest.json', report)
    save(DURABLE / 'Vita3K启动排查_20261205/原版尺寸外置字库对照构建.json', report)
    log(f"原版字库载体对照候选完成：{len(codepoints)}{_ptp_config.value('text_data_e96a5985d5')}")
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
