"""Revise only FAN's font texture storage; preserve its own modules/shader."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from dual_common import *
from copy import deepcopy
import shutil
import zipfile
from PIL import Image, ImageDraw, ImageFont
import UnityPy
TITLE = 'PCSG01049'
NAME = 'TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.1_字库内存优化_32MiB_待实机复测_20261207.zip'
OUT = W / 'fan_candidate_v021'
STAGE = W / 'fan_release_stage_v021'

def get_glyph(atlas, record):
    uv = record['uv']
    box = (round(uv['x'] * atlas.width), round((1 - uv['y']) * atlas.height), round((uv['x'] + uv['width']) * atlas.width), round((1 - uv['y'] - uv['height']) * atlas.height))
    assert not record['flipped']
    return atlas.crop(box).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def preview(before, after, font):
    tree = ast.parse((CASE / 'sources/fan/revision_mainstd_20261205/build_matching_font.py').read_text('utf8'))
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'render'))
    namespace = {'Image': Image, 'glyph': get_glyph}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), '<inspected bitmap-position preview>', 'exec'), namespace)
    render = namespace['render']
    label = ImageFont.truetype(_ptp_config.value('input_a76cfde441'), 20)
    small = ImageFont.truetype(_ptp_config.value('input_a76cfde441'), 17)
    canvas = Image.new('RGB', (1720, 756), 'white')
    draw = ImageDraw.Draw(canvas)
    draw.text((22, 16), 'FAN DISC：字库存储优化前后实际像素对照（CPU静态还原）', font=label, fill=(25, 30, 36))
    draw.text((22, 50), '原版8 MiB；本候选32 MiB，仍为原版4倍。外置存储不代表按需加载或实测峰值。', font=small, fill=(65, 65, 70))
    samples = ['春夏秋冬花月山水天地', '喂，把腿借我枕着。啊？', '不就是膝枕，有什么好害羞的。', '千寻，12月07日……']
    for col, (title, atlas) in enumerate([('FAN v0.2.0：64 MiB RGBA32', before), ('FAN v0.2.1：32 MiB 灰度＋透明度', after)]):
        x = 22 + 850 * col
        draw.text((x, 90), title, font=label, fill=(25, 30, 36))
        for row, text in enumerate(samples):
            y = 132 + row * 146
            img = render(atlas, font['m_CharacterRects'], text, True)
            assert img.width < 415
            canvas.paste(img, (x, y))
            canvas.paste(img.resize((img.width * 2, img.height * 2), Image.Resampling.NEAREST), (x, y + 50))
    draw.text((22, 726), '全部14,613字形RGBA、字号、坐标与间距保持；这不是实机或模拟器截图。', font=small, fill=(65, 65, 70))
    target = DOC / 'FAN_v0.2.1_实际字库像素对照.png'
    canvas.save(target)
    return target

def main():
    assert not OUT.exists() and (not STAGE.exists()) and (not (W / NAME).exists()) and (not (RELEASES / NAME).exists())
    native = json.loads((W / 'fan_native/native-texture-compatibility.json').read_text('utf8'))
    assert native['status'].startswith('PASS')
    assert sha(RELEASES / PACKAGES['fan_v020']['name']) == PACKAGES['fan_v020']['sha256']
    source = Psarc(runtime_dir('fan_v020') / 'archive.psarc')
    owners = []
    for name in source.names:
        if name.endswith('.resS'):
            continue
        content = source.read(name)
        assert b'resources.assets.resS' not in content, name
        environment = UnityPy.load(content)
        for obj in environment.objects:
            if obj.type.name not in ['Texture2D', 'Mesh', 'AudioClip']:
                continue
            tree = obj.read_typetree()
            if tree.get('m_StreamData', {}).get('size'):
                owners.append(dict(member=name, pid=obj.path_id, stream=tree['m_StreamData']))
    assert not owners, owners
    env = UnityPy.load(str(W / 'fan_v020/Media/resources.assets'))
    objects = {o.path_id: o for o in env.objects}
    before_hashes = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
    old = objects[10].read_typetree()
    font = objects[5670].read_typetree()
    assert old['m_TextureFormat'] == 4 and (old['m_Width'], old['m_Height']) == (4096, 4096)
    assert len(font['m_CharacterRects']) == 14613
    raw = bytes(old['image data'])
    assert raw[0::4] == raw[1::4] == raw[2::4]
    stream = bytearray(33554432)
    stream[0::2] = raw[3::4]
    stream[1::2] = raw[0::4]
    assert stream == (W / 'main_v023/Media/resources.assets.resS').read_bytes()
    media = OUT / 'Media'
    media.mkdir(parents=True)
    (media / 'resources.assets.resS').write_bytes(stream)
    tree = deepcopy(old)
    tree.update(m_TextureFormat=9, m_CompleteImageSize=len(stream))
    tree['image data'] = b''
    tree['m_StreamData'] = {'offset': 0, 'size': len(stream), 'path': 'resources.assets.resS'}
    objects[10].save_typetree(tree)
    (media / 'resources.assets').write_bytes(objects[10].assets_file.save())
    loaded = UnityPy.load(str(media / 'resources.assets'))
    actual = {o.path_id: o for o in loaded.objects}
    assert set(actual) == set(objects)
    changed = [pid for pid in sorted(actual) if sha(actual[pid].get_raw_data()) != before_hashes[pid]]
    assert changed == [10], changed
    written = actual[10].read_typetree()
    before = Image.frombytes('RGBA', (4096, 4096), raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    after = raw_rgba(written, bytes(stream))
    assert before.tobytes() == after.tobytes()
    glyph_hashes = {}
    for glyph in font['m_CharacterRects']:
        a = get_glyph(before, glyph)
        b = get_glyph(after, glyph)
        assert a.size == b.size and a.tobytes() == b.tobytes()
        glyph_hashes[str(glyph['index'])] = dict(size=list(b.size), rgba_sha256=sha(b.tobytes()))
    save(OUT / 'glyphs.json', glyph_hashes)
    original = Psarc(W / 'fan_original/original/archive.psarc')
    original_objects = {o.path_id: o for o in UnityPy.load(original.read('Media/resources.assets')).objects}
    original_font = original_objects[5670].read_typetree()
    original_texture = original_objects[10].read_typetree()
    original_codes = {g['index'] for g in original_font['m_CharacterRects']}
    assert len(original_codes) == 8206 and original_codes <= {g['index'] for g in font['m_CharacterRects']}
    assert original_texture['m_CompleteImageSize'] == 8388608
    assert original_texture['m_TextureFormat'] == 1
    assert objects[25].get_raw_data() == original_objects[25].get_raw_data()
    picture = preview(before, after, font)
    psarc = source.rebuild(OUT / 'archive.psarc', {'Media/resources.assets': (media / 'resources.assets').read_bytes(), 'Media/resources.assets.resS': bytes(stream)})
    assert [i['name'] for i in psarc if i['changed']] == ['Media/resources.assets', 'Media/resources.assets.resS']
    report = dict(status='PASS_FAN_FONT_STORAGE_BUILD_PENDING_SEALED_ZIP_CHECK', title_id=TITLE, version='0.2.1', baseline_version='0.2.0', source_package_sha256=PACKAGES['fan_v020']['sha256'], archive_sha256=sha(OUT / 'archive.psarc'), resources_sha256=sha(media / 'resources.assets'), stream_sha256=sha(stream), original_game_texture_bytes=8388608, previous_font_texture_bytes=67108864, font_texture_bytes=33554432, bytes_vs_original_ratio=4, bytes_reduction_vs_previous_percent=50, external_does_not_imply_on_demand_residency=True, resources_bytes_before=(W / 'fan_v020/Media/resources.assets').stat().st_size, resources_bytes_after=(media / 'resources.assets').stat().st_size, objects=len(actual), only_changed_object_ids=[10], all_other_objects_raw_identical=True, glyphs=14613, all_glyph_pixels_uvs_vertices_advances_identical=True, original_8206_mappings_retained=True, font_material_shader_and_all_text_assets_unchanged=True, own_shader_identical_to_original=True, rgba_sha256=sha(after.tobytes()), stream_ownership_audit=owners, psarc_members=psarc, preview=str(picture), native_format='9 -> U8U8_RGGG', runtime_tested=False, game_installed=False, peak_memory_measured=False, save_error_fixed=False)
    save(OUT / 'build_report.json', report)
    save(DOC / 'FAN_v0.2.1_字库构建回读.json', report)
    log(_ptp_config.value('text_data_5aa5cd9c92'))
    stage_runtime = STAGE / 'app' / TITLE
    for rel in RUNTIME:
        src = OUT / 'archive.psarc' if rel == 'archive.psarc' else runtime_dir('fan_v020') / rel
        target = stage_runtime / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, target)
    docs = STAGE / '说明与许可'
    docs.mkdir()
    with zipfile.ZipFile(RELEASES / PACKAGES['fan_v020']['name']) as z:
        for name in ['字体来源.json', '寒蝉全圆体许可.txt', '译库原始许可.txt', '译库来源说明.txt', '原生模块双视图核验.json']:
            source_name = '说明与许可/' + name
            if source_name in z.namelist():
                (docs / name).write_bytes(z.read(source_name))
        source_version = json.loads(z.read('说明与许可/源版本.json'))
    source_version['eboot_reference_only_not_packaged_or_modified']['hash_domain'] = 'PFS-encrypted package bytes; historical reference'
    source_version['pfs_decrypted_eboot_reference_only'] = dict(sha256=sha(W / 'fan_original/original/eboot.bin'), size=(W / 'fan_original/original/eboot.bin').stat().st_size)
    save(docs / '源版本.json', source_version)
    save(docs / '字库构建与无损核验.json', report)
    save(docs / 'FAN原生双通道依据.json', native)
    shutil.copyfile(picture, docs / '字库对照_静态还原.png')
    text = _ptp_config.value('text_data_efd60c2d95')
    (STAGE / '使用说明.txt').write_text(text, 'utf8')
    files = []
    basehash = {i['path'].split('/', 2)[2]: i['sha256'] for i in json.loads((W / 'fan_v020/baseline-manifest.json').read_text('utf8'))['files'] if i['path'].startswith('app/')}
    for path in sorted(STAGE.rglob('*')):
        if not path.is_file():
            continue
        rel = path.relative_to(STAGE).as_posix()
        entry = dict(path=rel, size=path.stat().st_size, sha256=sha(path), runtime_payload=rel.startswith('app/'))
        if entry['runtime_payload']:
            native_rel = rel.split('/', 2)[2]
            entry.update(supported_previous_v020_sha256=basehash[native_rel], supported_original_sha256=source_version['original_files'][native_rel]['sha256'])
        files.append(entry)
    manifest = dict(game='TOKYO ヤマノテ BOYS for V FAN DISC', title_id=TITLE, version='0.2.1', baseline_version='0.2.0', platform='Native PSV / PCSG01049', deployment='manual_app_three_file_overlay', runtime_whitelist=[f'app/{TITLE}/{rel}' for rel in RUNTIME], original_texture_bytes=8388608, font_texture_bytes=33554432, font_bytes_vs_original_ratio=4, runtime_tested=False, game_installed=False, hardware_repatch_verified=False, save_error_fixed=False, peak_memory_measured=False, files=files)
    save(STAGE / 'manifest.json', manifest)
    package = W / NAME
    with zipfile.ZipFile(package, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in sorted(STAGE.rglob('*')):
            if path.is_file():
                z.write(path, path.relative_to(STAGE).as_posix())
    staged = dict(status='STAGED_PENDING_DUAL_SEALED_PACKAGE_CHECK', path=str(package), destination=str(RELEASES / NAME), sha256=sha(package), bytes=package.stat().st_size)
    save(W / 'fan-package-staged.json', staged)
    log('FAN 32MiB候选已暂存，准备与MAIN v0.2.3一起独立回读封包、双作完整字形和各自配套模块；核验后交付FAN新包，MAIN旧包不重打。')
    print(json.dumps(staged, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
