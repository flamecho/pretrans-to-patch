"""Build an uninstalled, font-storage-only PCSG01048 candidate from v0.2.2."""
import _ptp_source_config_fdbd0264e7 as _ptp_config
from common import *
from copy import deepcopy
import ast
import shutil
import struct
import zipfile
import UnityPy
from PIL import Image, ImageDraw, ImageFont
from title_psarc import Psarc
OUT = W / 'candidate_v023'
MEDIA = OUT / 'Media'

def decode_psv_la88(data, width, height):
    assert len(data) == width * height * 2
    alpha = Image.frombytes('L', (width, height), data[0::2])
    gray = Image.frombytes('L', (width, height), data[1::2])
    return Image.merge('RGBA', (gray, gray, gray, alpha)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def load_preview_functions():
    tree = ast.parse((CASE / 'preview_continuous_outline_20261205.py').read_text('utf8'))
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ['glyph_rgba', 'render']]
    assert len(nodes) == 2
    namespace = {'Image': Image}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<inspected native glyph renderer>', 'exec'), namespace)
    return (namespace['glyph_rgba'], namespace['render'])

def make_preview(before, after, font):
    _, render = load_preview_functions()
    face = ImageFont.truetype(_ptp_config.value('input_7645bedf7b'), 20)
    small = ImageFont.truetype(_ptp_config.value('input_7645bedf7b'), 17)
    canvas = Image.new('RGB', (1720, 756), 'white')
    d = ImageDraw.Draw(canvas)
    d.text((22, 16), '字库内存修订：实际字库像素对照（CPU静态还原）', font=face, fill=(25, 30, 36))
    d.text((22, 50), '同一寒蝉全圆体、字号与1px灰描边；仅改变像素存储方式，全部14,613字形逐一核对。', font=small, fill=(60, 65, 72))
    samples = ['春夏秋冬花月山水天地', '喂，把腿借我枕着。啊？', '不就是膝枕，有什么好害羞的。', '千寻，12月07日……']
    for col, (name, atlas) in enumerate([('v0.2.2：RGBA32 / 64 MiB', before), ('v0.2.3：原生灰度+透明度 / 32 MiB', after)]):
        x = 22 + col * 850
        d.text((x, 90), name, font=face, fill=(25, 30, 36))
        for row, text in enumerate(samples):
            y = 132 + row * 146
            pic = render(atlas, font['m_CharacterRects'], text, True)
            assert pic.width < 415
            canvas.paste(pic.convert('RGB'), (x, y))
            zoom = pic.resize((pic.width * 2, pic.height * 2), Image.Resampling.NEAREST)
            canvas.paste(zoom.convert('RGB'), (x, y + 50))
    d.text((22, 726), '整张图集RGBA完全一致；这不是实机或模拟器截图，运行时显示与存档仍需复测。', font=small, fill=(60, 65, 72))
    path = DOC / 'v0.2.3_实际字库像素对照.png'
    canvas.save(path)
    return path

def main():
    assert not OUT.exists(), 'Inspect partial output before re-running this build.'
    assert sha(BASE) == BASE_SHA
    proof = json.loads((W / 'native-la88-proof.json').read_text('utf8'))
    assert proof['status'].startswith('PASS') and proof['all_actual_rgba_pixels_roundtrip']
    raw_eboot = (W / 'eboot.elf').read_bytes()
    assert struct.unpack_from('<I', raw_eboot, 15775772 + 224 + 9 * 4)[0] == 2
    MEDIA.mkdir(parents=True)
    env = UnityPy.load(str(W / 'baseline/Media/resources.assets'))
    objects = {o.path_id: o for o in env.objects}
    old_hashes = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
    oldtree = objects[10].read_typetree()
    font = objects[4384].read_typetree()
    assert len(font['m_CharacterRects']) == 14613
    assert (oldtree['m_Width'], oldtree['m_Height'], oldtree['m_TextureFormat']) == (4096, 4096, 4)
    raw = bytes(oldtree['image data'])
    assert len(raw) == 67108864 and sha(raw) == proof['baseline_rgba_sha256']
    assert raw[0::4] == raw[1::4] == raw[2::4]
    pixels = bytearray(33554432)
    pixels[0::2] = raw[3::4]
    pixels[1::2] = raw[0::4]
    assert sha(pixels) == proof['packed_sha256']
    (MEDIA / 'resources.assets.resS').write_bytes(pixels)
    newtree = deepcopy(oldtree)
    newtree.update(m_TextureFormat=9, m_CompleteImageSize=len(pixels))
    newtree['image data'] = b''
    newtree['m_StreamData'] = {'offset': 0, 'size': len(pixels), 'path': 'resources.assets.resS'}
    objects[10].save_typetree(newtree)
    (MEDIA / 'resources.assets').write_bytes(objects[10].assets_file.save())
    log('v0.2.3资源候选已写入独立工作目录：32MiB灰度/透明度外置流，主资源不再内嵌64MiB纹理。开始全部对象、字形与封包回读；未安装。')
    actual_env = UnityPy.load(str(MEDIA / 'resources.assets'))
    actual = {o.path_id: o for o in actual_env.objects}
    assert set(actual) == set(objects)
    changed = [pid for pid in sorted(actual) if sha(actual[pid].get_raw_data()) != old_hashes[pid]]
    assert changed == [10], changed
    written = actual[10].read_typetree()
    allowed = {'m_TextureFormat', 'm_CompleteImageSize', 'image data', 'm_StreamData'}
    assert {k: v for k, v in oldtree.items() if k not in allowed} == {k: v for k, v in written.items() if k not in allowed}
    assert not written['image data']
    assert written['m_StreamData'] == newtree['m_StreamData']
    before = Image.frombytes('RGBA', (4096, 4096), raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    after = decode_psv_la88((MEDIA / 'resources.assets.resS').read_bytes(), 4096, 4096)
    assert before.tobytes() == after.tobytes()
    glyph_rgba, _ = load_preview_functions()
    glyphs = {}
    for glyph in font['m_CharacterRects']:
        original = glyph_rgba(before, glyph)
        new = glyph_rgba(after, glyph)
        assert original.size == new.size and original.tobytes() == new.tobytes(), glyph['index']
        glyphs[str(glyph['index'])] = {'size': list(new.size), 'rgba_sha256': sha(new.tobytes())}
    save(OUT / 'glyph_pixel_hashes.json', glyphs)
    preview = make_preview(before, after, font)
    baseline = Psarc(OLD / 'accepted-v022/app' / TITLE / 'archive.psarc')
    members = baseline.rebuild(OUT / 'archive.psarc', {'Media/resources.assets': (MEDIA / 'resources.assets').read_bytes(), 'Media/resources.assets.resS': (MEDIA / 'resources.assets.resS').read_bytes()})
    assert [i['name'] for i in members if i['changed']] == ['Media/resources.assets', 'Media/resources.assets.resS']
    original = Psarc(OLD / 'original/archive.psarc')
    origfont = next((o for o in UnityPy.load(original.read('Media/resources.assets')).objects if o.path_id == 4384)).read_typetree()
    codes = {g['index'] for g in font['m_CharacterRects']}
    original_codes = {g['index'] for g in origfont['m_CharacterRects']}
    assert len(original_codes) == 8206 and original_codes <= codes
    original_bytes = sum((e['size'] for e in baseline.entries))
    new_archive = Psarc(OUT / 'archive.psarc')
    new_bytes = sum((e['size'] for e in new_archive.entries))
    report = dict(status='PASS_NATIVE_LA88_EXTERNAL_FONT_CANDIDATE', title_id=TITLE, version='0.2.3', baseline_version='0.2.2', baseline_zip=str(BASE), baseline_zip_sha256=BASE_SHA, archive_sha256=sha(OUT / 'archive.psarc'), resources_sha256=sha(MEDIA / 'resources.assets'), stream_sha256=sha(MEDIA / 'resources.assets.resS'), selected_unity_serialized_format=9, native_gxm_format='0x07003000 / U8U8_RGGG', native_texture_bytes_before=67108864, native_texture_bytes_after=33554432, native_texture_bytes_saved=33554432, original_game_texture_bytes_corrected=8388608, original_game_format='2048x4096 Alpha8 external stream', serialized_inline_texture_bytes_before=67108864, serialized_inline_texture_bytes_after=0, resources_bytes_before=(W / 'baseline/Media/resources.assets').stat().st_size, resources_bytes_after=(MEDIA / 'resources.assets').stat().st_size, psarc_total_decompressed_bytes_before=original_bytes, psarc_total_decompressed_bytes_after=new_bytes, glyphs=14613, original_input_glyphs_retained=8206, all_baseline_extra_glyphs_retained=True, full_atlas_rgba_sha256=sha(after.tobytes()), all_rgba_pixels_identical=True, all_glyph_pixels_sizes_uvs_advances_baselines_identical=True, object_count=len(actual), only_changed_object_ids=changed, all_other_objects_raw_byte_identical=True, font_material_shader_scripts_text_wrap_and_native_modules_frozen=True, psarc_members=members, preview=str(preview), runtime_tested=False, game_installed=False, gpu_verified=False, peak_memory_measured=False, save_error_fixed=False, limitations=['Native texture byte count reduced; real CPU/GPU/temporary peak not measured.', 'Physical-console save C2-2000-2 root cause and fix not established.', 'Use the title-specific PSV decoder; generic Unity R16 decode is not this native format.', 'Prior paired DLL/SELF hardware/rePatch compatibility remains unverified.'])
    save(OUT / 'build_report.json', report)
    save(DOC / 'v0.2.3_字库构建回读.json', report)
    shutil.copyfile(W / 'native-la88-proof.json', DOC / 'v0.2.3_原生双通道依据.json')
    log(f"v0.2.3静态构建通过：14613字形、全部RGBA像素及Font原始字节一致；仅Texture10存储元数据变化。资源主文件{report['resources_bytes_before']}→{report['resources_bytes_after']}字节，纹理64→32MiB，准备正式候选ZIP。")
    print(json.dumps({k: report[k] for k in ['archive_sha256', 'glyphs', 'object_count', 'native_texture_bytes_after', 'resources_bytes_after', 'preview']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
