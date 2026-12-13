"""Build user-selected A: original Alpha8 carrier/material/shadow, both titles."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_fdbd0264e7 as _ptp_config
from dual_common import *
from copy import deepcopy
from collections import Counter
import shutil
import zipfile
from PIL import Image, ImageDraw, ImageFont
import UnityPy
ROOT = W / 'alpha8'
OUT = ROOT / 'full_native8_A_verified'
TITLES = {'main': dict(baseline='main_v022', font_id=4384, title_id='PCSG01048', version='0.2.4', prior='0.2.2/0.2.3', name='TOKYO_YAMANOTE_BOYS_MAIN_PSV_v0.2.4_Alpha8原版8MiB_A阴影_待实机复测_20261207.zip'), 'fan': dict(baseline='fan_v020', font_id=5670, title_id='PCSG01049', version='0.2.1', prior='0.2.0', name='TOKYO_YAMANOTE_BOYS_FAN_PSV_v0.2.1_Alpha8原版8MiB_A阴影_待实机复测_20261207.zip')}

def load_objects(path):
    env = UnityPy.load(str(path))
    return (env, {o.path_id: o for o in env.objects})

def pixels(atlas, record):
    u = record['uv']
    w, h = atlas.size
    box = (round(u['x'] * w), round((1 - u['y']) * h), round((u['x'] + u['width']) * w), round((1 - u['y'] - u['height']) * h))
    return atlas.crop(box).transpose(Image.Transpose.ROTATE_90 if record['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)

def alpha_at(path, objects):
    t = objects[10].read_typetree()
    s = t['m_StreamData']
    data = bytes(t['image data'])
    if s['size']:
        data = path.with_name(s['path']).read_bytes()[s['offset']:s['offset'] + s['size']]
    assert t['m_TextureFormat'] == 1 and len(data) == t['m_Width'] * t['m_Height']
    return Image.frombytes('L', (t['m_Width'], t['m_Height']), data).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def main():
    assert not OUT.exists(), 'Inspect uncertain partial full bake before retry.'
    plan = json.loads((ROOT / 'alpha8-full-plan.json').read_text('utf8'))
    assert plan['status'].startswith('PASS') and plan['glyphs'] == 14613 and (plan['bytes'] == 8388608)
    OUT.mkdir()
    save(DOC / '本轮最终用户选择.json', dict(choice='A', meaning='Original native shadow, not B', both_titles=True, texture_format='Alpha8 / 1', texture_bytes=8388608, restore_original_8206_advances=True, do_not_change_shadow_constants=True, game_installed=False, runtime_tested=False))
    log(_ptp_config.value('text_data_53c7d2b0db'))
    pre_path = ROOT / 'preoutline/Media/resources.assets'
    _, pre = load_objects(pre_path)
    prefont = pre[4384].read_typetree()
    source_records = {g['index']: g for g in prefont['m_CharacterRects']}
    source_atlas = alpha_at(pre_path, pre)
    atlas = Image.new('L', (2048, 4096))
    glyph_proofs = {}
    total_mass = removed_mass = removed_pixels = 0
    for entry in plan['entries']:
        old = source_records[entry['cp']]
        mask = pixels(source_atlas, old)
        assert sha(mask.tobytes()) == entry['source_alpha_sha256']
        cleaned = mask.point([0 if x <= 4 else x for x in range(256)])
        histogram = mask.histogram()
        total_mass += sum((i * n for i, n in enumerate(histogram)))
        removed_mass += sum((i * histogram[i] for i in range(1, 5)))
        removed_pixels += sum(histogram[1:5])
        if entry['empty']:
            assert mask.getbbox() is None
            packed = Image.new('L', (3, 3))
        else:
            assert list(cleaned.getbbox()) == entry['bounds']
            interior = cleaned.crop(tuple(entry['bounds']))
            packed = Image.new('L', (interior.width + 2, interior.height + 2))
            packed.paste(interior, (1, 1))
            assert entry['vert']['x'] - old['vert']['x'] == entry['bounds'][0] - 1
            assert entry['vert']['y'] - old['vert']['y'] == 1 - entry['bounds'][1]
        assert list(packed.size) == entry['size'] and sha(packed.tobytes()) == entry['cleaned_alpha_sha256']
        x, y, width, height = entry['rect']
        assert packed.size == (width, height)
        atlas.paste(packed.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        glyph_proofs[str(entry['cp'])] = dict(size=list(packed.size), alpha_sha256=sha(packed.tobytes()), glyph=entry['glyph'])
    stream = atlas.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
    assert len(stream) == 8388608
    (OUT / 'font-alpha8.resS').write_bytes(stream)
    save(OUT / 'glyph-proof.json', glyph_proofs)
    staged = []
    full_records = [entry['glyph'] for entry in plan['entries']]
    for label, settings in TITLES.items():
        key = settings['baseline']
        fontid = settings['font_id']
        title = settings['title_id']
        out = OUT / label
        media = out / 'Media'
        media.mkdir(parents=True)
        source_path = W / key / 'Media/resources.assets'
        _, objects = load_objects(source_path)
        before = {pid: sha(o.get_raw_data()) for pid, o in objects.items()}
        _, original = load_objects(ROOT / (label + '_original') / 'Media/resources.assets')
        original_font = original[fontid].read_typetree()
        font = deepcopy(original_font)
        font['m_CharacterRects'] = deepcopy(full_records)
        objects[fontid].save_typetree(font)
        objects[10].set_raw_data(original[10].get_raw_data())
        objects[9].set_raw_data(original[9].get_raw_data())
        (media / 'resources.assets.resS').write_bytes(stream)
        (media / 'resources.assets').write_bytes(objects[fontid].assets_file.save())
        _, written = load_objects(media / 'resources.assets')
        assert set(written) == set(objects)
        changed = [pid for pid in sorted(written) if sha(written[pid].get_raw_data()) != before[pid]]
        assert changed == [9, 10, fontid], changed
        assert written[10].get_raw_data() == original[10].get_raw_data()
        assert written[9].get_raw_data() == original[9].get_raw_data()
        actual_font = written[fontid].read_typetree()
        assert actual_font == font
        assert {k: v for k, v in actual_font.items() if k != 'm_CharacterRects'} == {k: v for k, v in original_font.items() if k != 'm_CharacterRects'}
        decoded = alpha_at(media / 'resources.assets', written)
        for g in actual_font['m_CharacterRects']:
            got = pixels(decoded, g)
            expected = glyph_proofs[str(g['index'])]
            assert list(got.size) == expected['size'] and sha(got.tobytes()) == expected['alpha_sha256']
        old_records = {g['index']: g for g in actual_font['m_CharacterRects']}
        baselinefont = next((o for o in UnityPy.load(str(source_path)).objects if o.path_id == fontid)).read_typetree()
        baseline_records = {g['index']: g for g in baselinefont['m_CharacterRects']}
        assert set(baseline_records) == {int(cp) for cp in glyph_proofs}
        assert all((g['advance'] <= baseline_records[g['index']]['advance'] for g in full_records))
        native_original = {g['index']: g for g in original_font['m_CharacterRects']}
        assert all((old_records[cp]['advance'] == g['advance'] for cp, g in native_original.items()))
        sample_path = ROOT / 'native8_samples' / label / 'Media/resources.assets'
        _, sample = load_objects(sample_path)
        sample_atlas = alpha_at(sample_path, sample)
        for g in sample[fontid].read_typetree()['m_CharacterRects']:
            assert old_records[g['index']] == g
            assert pixels(sample_atlas, g).tobytes() == pixels(decoded, g).tobytes()
        source_archive = Psarc(runtime_dir(key) / 'archive.psarc')
        members = source_archive.rebuild(out / 'archive.psarc', {'Media/resources.assets': (media / 'resources.assets').read_bytes(), 'Media/resources.assets.resS': stream})
        counts = Counter((o.type.name for o in written.values()))
        report = dict(status='PASS_FULL_ORIGINAL_8MIB_ALPHA8_A_FONT_BUILD', title_id=title, version=settings['version'], baseline=key, archive_sha256=sha(out / 'archive.psarc'), resources_sha256=sha(media / 'resources.assets'), stream_sha256=sha(stream), texture_bytes=8388608, original_texture_bytes=8388608, previous_rgba_texture_bytes=67108864, reduction_vs_rgba_percent=87.5, width=2048, height=4096, format=1, mip_count=1, external_path='resources.assets.resS', texture_object_raw_byte_identical_to_original=True, material_object_raw_byte_identical_to_original=True, all_non_mapping_font_metadata_identical_to_original=True, own_original_external_font_shader_used=True, native_shadow_choice='A / original values', shadow_constants_changed=False, paired_dll_and_aot_changed=False, glyphs=14613, original_8206_mappings_and_advances_retained=True, all_codepoints_retained=True, newly_empty_glyphs=[], raster_size_retained=23, original_native_font_size=22, original_line_spacing=44, original_pixel_scale=original_font['m_PixelScale'], bitmap_alpha_changes='Only coverage <=4/255 set to zero; all higher-alpha samples preserved, cropped with origin correction and 1px transparent guards.', max_removed_opacity=4 / 255, removed_fringe_pixels=removed_pixels, removed_coverage_mass_percent=100 * removed_mass / total_mass, new_advances_never_exceed_previous_patch=True, original_native_8206_advances_exact=True, changed_object_ids=changed, all_other_object_raw_bytes_unchanged=True, unchanged_textasset_count=counts['TextAsset'], resources_bytes_before=source_path.stat().st_size, resources_bytes_after=(media / 'resources.assets').stat().st_size, sample_glyphs_identical_to_written_preview=True, psarc_members=members, runtime_tested=False, game_installed=False, peak_memory_measured=False, save_error_fixed=False)
        save(out / 'build-report.json', report)
        save(DOC / (label + '_Alpha8_A_完整构建回读.json'), report)
        stage = out / 'release'
        runtime = stage / 'app' / title
        for rel in RUNTIME:
            src = out / 'archive.psarc' if rel == 'archive.psarc' else runtime_dir(key) / rel
            dest = runtime / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        docs = stage / '说明与许可'
        docs.mkdir()
        baseline_zip = RELEASES / PACKAGES[key]['name']
        with zipfile.ZipFile(baseline_zip) as z:
            names = ['字体来源.json', '寒蝉全圆体许可.txt', '译库来源说明.txt', '译库原始许可.txt']
            for name in names:
                source = '说明与许可/' + name
                if source in z.namelist():
                    (docs / name).write_bytes(z.read(source))
        original_files = {rel: dict(sha256=sha((Path(_ptp_config.value('input_088f2f2099')) if label == 'main' else W / 'fan_original/original') / rel)) for rel in RUNTIME}
        save(docs / '本版字库静态核验.json', report)
        shutil.copyfile(DOC / 'Alpha8_原版8MiB方案_实际字库三方对照.png', docs / '原版A方案_实际资源预览.png')
        readme = f"TOKYO ヤマノテ BOYS for V {('MAIN' if label == 'main' else 'FAN')} DISC 简体中文补丁\n版本 {settings['version']} / 原版8 MiB Alpha8 / A原版阴影 / {title}{_ptp_config.value('text_data_2065feb53f')}{title}中的下列白名单；不要复制说明或manifest进游戏：\n  archive.psarc\n  Media/Managed/Assembly-CSharp.dll\n  Media/Modules/MonoAssembliesPSP2.suprx\n已装匹配的本作 {settings['prior']}{_ptp_config.value('text_data_e12a8e472f')}"
        (stage / '使用说明.txt').write_text(readme, 'utf8')
        base_entries = {i['path']: i for i in json.loads((W / key / 'baseline-manifest.json').read_text('utf8'))['files']}
        files = []
        for path in sorted(stage.rglob('*')):
            if not path.is_file():
                continue
            rel = path.relative_to(stage).as_posix()
            item = dict(path=rel, size=path.stat().st_size, sha256=sha(path), runtime_payload=rel.startswith('app/'))
            if item['runtime_payload']:
                native_rel = rel.split('/', 2)[2]
                item.update(supported_original_sha256=original_files[native_rel]['sha256'], supported_prior_sha256=base_entries[rel]['sha256'])
                if label == 'main':
                    i023 = next((i for i in json.loads((W / 'main_v023/baseline-manifest.json').read_text('utf8'))['files'] if i['path'] == rel))
                    item['supported_v023_sha256'] = i023['sha256']
            files.append(item)
        manifest = dict(game=f'TOKYO ヤマノテ BOYS for V {label.upper()} DISC', title_id=title, version=settings['version'], platform='Native PSV', deployment='manual_app_three_file_overlay', baseline=key, runtime_whitelist=[f'app/{title}/{r}' for r in RUNTIME], native_font_texture_bytes=8388608, font_texture_format=1, font_dimensions=[2048, 4096], original_texture_and_material_objects_raw_identical=True, original_shadow_A=True, native_code_changed=False, glyphs=14613, runtime_tested=False, game_installed=False, save_error_fixed=False, files=files)
        save(stage / 'manifest.json', manifest)
        package = out / settings['name']
        with zipfile.ZipFile(package, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for path in sorted(stage.rglob('*')):
                if path.is_file():
                    z.write(path, path.relative_to(stage).as_posix())
        staged.append(dict(label=label, **settings, package=str(package), destination=str(RELEASES / settings['name']), sha256=sha(package), bytes=package.stat().st_size))
        log(f'{label.upper()} Alpha8 A全量构建完成：原版8MiB，14613字形，Texture/Material原始字节一致，全文和配套模块未改；候选ZIP暂存，准备两包独立回读。')
    save(OUT / 'staged-releases.json', staged)
    print(json.dumps(staged, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
