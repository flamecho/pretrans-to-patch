"""Read sealed packages independently; publish both A builds after all pass."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from dual_common import *
import shutil
import zipfile
from PIL import Image
import UnityPy
ROOT = W / 'alpha8'
OUT = ROOT / 'full_native8_A_verified'

def load(path):
    env = UnityPy.load(str(path))
    return (env, {o.path_id: o for o in env.objects})

def sample(atlas, g):
    u = g['uv']
    w, h = atlas.size
    l = round(u['x'] * w)
    t = round((1 - u['y']) * h)
    r = round((u['x'] + u['width']) * w)
    b = round((1 - u['y'] - u['height']) * h)
    assert 0 <= l < r <= w and 0 <= t < b <= h
    return atlas.crop((l, t, r, b)).transpose(Image.Transpose.ROTATE_90 if g['flipped'] else Image.Transpose.FLIP_TOP_BOTTOM)

def alpha(path, objects):
    tree = objects[10].read_typetree()
    s = tree['m_StreamData']
    data = bytes(tree['image data'])
    if s['size']:
        data = path.with_name(s['path']).read_bytes()[s['offset']:s['offset'] + s['size']]
    assert tree['m_TextureFormat'] == 1 and len(data) == tree['m_Width'] * tree['m_Height']
    return Image.frombytes('L', (tree['m_Width'], tree['m_Height']), data).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

def check_overlay(row, readback, manifest):
    title = row['title_id']
    label = row['label']
    key = row['baseline']
    original = Path(_ptp_config.value('input_95007225d6')) if label == 'main' else W / 'fan_original/original'
    sources = [('original', original, True), ('accepted_baseline', runtime_dir(key), False)]
    if label == 'main':
        sources.append(('main_v023', runtime_dir('main_v023'), False))
    entries = {i['path'].split('/', 2)[2]: i for i in manifest['files'] if i.get('runtime_payload')}
    proofs = []
    for name, source, initial in sources:
        base = OUT / 'overlay_checks' / label / name
        assert not base.exists()
        before = {rel: sha(source / rel) for rel in RUNTIME}
        for rel in RUNTIME:
            for group in ['game', 'backup']:
                dst = base / group / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source / rel, dst)
            entry = entries[rel]
            if initial:
                assert before[rel] == entry['supported_original_sha256']
            elif name == 'main_v023':
                assert before[rel] == entry['supported_v023_sha256']
            else:
                assert before[rel] == entry['supported_prior_sha256']
        targets = RUNTIME if initial else ['archive.psarc']
        for rel in targets:
            shutil.copyfile(readback / rel, base / 'game' / rel)
        after = {rel: sha(base / 'game' / rel) for rel in RUNTIME}
        assert after == {rel: entries[rel]['sha256'] for rel in RUNTIME}
        for rel in targets:
            shutil.copyfile(base / 'backup' / rel, base / 'game' / rel)
        restored = {rel: sha(base / 'game' / rel) for rel in RUNTIME}
        assert restored == before
        assert set((p.relative_to(base / 'game').as_posix() for p in (base / 'game').rglob('*') if p.is_file())) == set(RUNTIME)
        proofs.append(dict(scenario=name, targets=targets, backup_sha256=before, restore_exact=True))
    return proofs

def verify_one(row):
    label = row['label']
    fontid = row['font_id']
    key = row['baseline']
    title = row['title_id']
    package = Path(row['package'])
    assert sha(package) == row['sha256'] and package.stat().st_size == row['bytes']
    zipproof = get_zip_verifier().verify(package, 'manifest.json', [])
    readback = OUT / 'sealed_readback' / label
    assert not readback.exists()
    readback.mkdir(parents=True)
    with zipfile.ZipFile(package) as z:
        manifest = json.loads(z.read('manifest.json'))
        assert manifest['title_id'] == title and manifest['original_shadow_A'] is True
        assert sorted((n for n in z.namelist() if n.startswith('app/'))) == sorted((f'app/{title}/{r}' for r in RUNTIME))
        for rel in RUNTIME:
            data = z.read(f'app/{title}/{rel}')
            target = readback / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if rel != 'archive.psarc':
                assert data == (runtime_dir(key) / rel).read_bytes()
    content, compressed = independent_psarc(readback / 'archive.psarc')
    old_content, old_compressed = independent_psarc(runtime_dir(key) / 'archive.psarc')
    assert list(content) == list(old_content)
    changed = [name for name in content if content[name] != old_content[name]]
    assert changed == ['Media/resources.assets', 'Media/resources.assets.resS']
    original_path = Path(_ptp_config.value('input_3829f574ce')) if label == 'main' else W / 'fan_original/original/archive.psarc'
    original_archive = Psarc(original_path)
    for name in content:
        if name not in changed:
            assert compressed[name] == old_compressed[name]
            assert content[name] == original_archive.read(name)
    for name in ['resources.assets', 'resources.assets.resS']:
        (readback / 'Media' / name).write_bytes(content['Media/' + name])
    _, actual = load(readback / 'Media/resources.assets')
    _, baseline = load(W / key / 'Media/resources.assets')
    _, original = load(ROOT / (label + '_original') / 'Media/resources.assets')
    assert set(actual) == set(baseline) == set(original)
    differences = [pid for pid in sorted(actual) if actual[pid].get_raw_data() != baseline[pid].get_raw_data()]
    assert differences == [9, 10, fontid]
    assert actual[10].get_raw_data() == original[10].get_raw_data()
    assert actual[9].get_raw_data() == original[9].get_raw_data()
    texture = actual[10].read_typetree()
    assert (texture['m_TextureFormat'], texture['m_Width'], texture['m_Height'], texture['m_MipCount'], texture['m_CompleteImageSize']) == (1, 2048, 4096, 1, 8388608)
    assert not texture['image data']
    assert texture['m_StreamData'] == {'offset': 0, 'size': 8388608, 'path': 'resources.assets.resS'}
    assert len(content['Media/resources.assets.resS']) == 8388608
    assert [e.path for e in actual[fontid].assets_file.externals] == [e.path for e in baseline[fontid].assets_file.externals]
    font = actual[fontid].read_typetree()
    original_font = original[fontid].read_typetree()
    assert {k: v for k, v in font.items() if k != 'm_CharacterRects'} == {k: v for k, v in original_font.items() if k != 'm_CharacterRects'}
    assert actual[9].read_typetree()['m_Shader'] == {'m_FileID': 1, 'm_PathID': 10101}
    records = {g['index']: g for g in font['m_CharacterRects']}
    oldrecords = {g['index']: g for g in baseline[fontid].read_typetree()['m_CharacterRects']}
    origrecords = {g['index']: g for g in original_font['m_CharacterRects']}
    assert len(records) == 14613 and set(records) == set(oldrecords) and (len(origrecords) == 8206) and (set(origrecords) <= set(records))
    assert all((records[cp]['advance'] == g['advance'] for cp, g in origrecords.items()))
    assert all((records[cp]['advance'] <= oldrecords[cp]['advance'] for cp in records))
    _, prefill = load(ROOT / 'preoutline/Media/resources.assets')
    prefont = prefill[4384].read_typetree()
    prerecords = {g['index']: g for g in prefont['m_CharacterRects']}
    preatlas = alpha(ROOT / 'preoutline/Media/resources.assets', prefill)
    atlas = alpha(readback / 'Media/resources.assets', actual)
    plan = json.loads((ROOT / 'alpha8-full-plan.json').read_text('utf8'))
    bycp = {r['cp']: r for r in plan['entries']}
    blank_before = blank_after = 0
    for cp, g in records.items():
        mask = sample(preatlas, prerecords[cp])
        cleaned = Image.frombytes('L', mask.size, bytes((v if v > 4 else 0 for v in mask.tobytes())))
        bounds = cleaned.getbbox()
        if mask.getbbox() is None:
            blank_before += 1
        if bounds is None:
            assert mask.getbbox() is None
            expected = Image.new('L', (3, 3))
            blank_after += 1
        else:
            interior = cleaned.crop(bounds)
            expected = Image.new('L', (interior.width + 2, interior.height + 2))
            expected.paste(interior, (1, 1))
            assert abs(g['vert']['x'] - (prerecords[cp]['vert']['x'] + bounds[0] - 1)) < 1e-05
            assert abs(g['vert']['y'] - (prerecords[cp]['vert']['y'] - bounds[1] + 1)) < 1e-05
        got = sample(atlas, g)
        assert got.size == expected.size and got.tobytes() == expected.tobytes(), cp
        assert list(got.size) == bycp[cp]['size'] and sha(got.tobytes()) == bycp[cp]['cleaned_alpha_sha256']
        assert got.crop((0, 0, got.width, 1)).getbbox() is None
        assert got.crop((0, got.height - 1, got.width, got.height)).getbbox() is None
        assert got.crop((0, 0, 1, got.height)).getbbox() is None
        assert got.crop((got.width - 1, 0, got.width, got.height)).getbbox() is None
    assert blank_before == blank_after == 21
    spans = [[] for _ in range(4096)]
    for g in records.values():
        u = g['uv']
        x = round(u['x'] * 2048)
        y = round((1 - u['y']) * 4096)
        w = round(u['width'] * 2048)
        h = round(-u['height'] * 4096)
        assert 0 <= x < x + w <= 2048 and 0 <= y < y + h <= 4096
        for yy in range(y, y + h):
            spans[yy].append((x, x + w))
    for line in spans:
        line.sort()
        assert all((a[1] <= b[0] for a, b in zip(line, line[1:])))
    assert content['Media/resources.assets.resS'][::-1] != content['Media/resources.assets.resS']
    overlays = check_overlay(row, readback, manifest)
    proof = dict(status='PASS_SEALED_ALPHA8_ORIGINAL_8MIB_A_AND_ALL_GLYPHS', label=label, title_id=title, version=row['version'], zip_sha256=row['sha256'], zip_bytes=row['bytes'], zip_manifest_crc=zipproof, independent_psarc_reader=True, changed_psarc_members=changed, other_four_members_and_compressed_blocks_unchanged=True, texture_format='Alpha8 / 1', texture_dimensions=[2048, 4096], font_texture_bytes=8388608, same_raw_texture_budget_as_original=True, texture_object_byte_identical_to_original=True, material_object_byte_identical_to_original=True, font_non_mapping_metadata_identical_to_original=True, own_original_font_shader_reference=[1, 10101], object_count=len(actual), changed_object_ids=differences, untouched_object_count=len(actual) - 3, unchanged_textasset_count=sum((o.type.name == 'TextAsset' for o in actual.values())), glyphs_verified=14613, native_8206_codepoints_and_advances_exact=True, all_previous_codepoints_retained=True, higher_than_4_alpha_samples_and_glyph_origins_verified=True, transparent_one_pixel_guards_verified=True, newly_empty_glyphs=0, existing_empty_glyphs=21, no_rectangle_overlap=True, new_advances_never_exceed_accepted_baseline=True, shadow_A_original=True, shadow_B_not_written=True, paired_dll_and_native_self_byte_identical_to_accepted_baseline=True, overlay_backup_restore_checks=overlays, runtime_tested=False, game_installed=False, gpu_verified=False, peak_memory_measured=False, save_error_fixed=False)
    save(DOC / (label + '_Alpha8_A_最终ZIP独立核验.json'), proof)
    log(f'{label.upper()}最终封包独立回读通过：原版8MiB/材质对象、14613字形、8206原步长、护边/无重叠、全文及配对模块、隔离覆盖恢复均通过；尚未发布/安装。')
    return proof

def main():
    rows = json.loads((OUT / 'staged-releases.json').read_text('utf8'))
    assert len(rows) == 2
    assert all((not Path(r['destination']).exists() for r in rows))
    log('双作A版候选已完成，正在对密封ZIP执行独立PSARC/原版载体/全部字形与安装恢复检查；阴影仍为A，B无修改。')
    proofs = [verify_one(row) for row in rows]
    for key, record in PACKAGES.items():
        assert sha(RELEASES / record['name']) == record['sha256']
    for row, proof in zip(rows, proofs):
        source = Path(row['package'])
        destination = Path(row['destination'])
        with source.open('rb') as src, destination.open('xb') as dst:
            shutil.copyfileobj(src, dst, 8 << 20)
        assert sha(destination) == row['sha256']
        get_zip_verifier().verify(destination, 'manifest.json', [])
        proof['path'] = str(destination)
        save(DOC / (row['label'] + '_Alpha8_A_最终ZIP独立核验.json'), proof)
        save(destination.with_suffix('.静态核验.json'), proof)
        destination.with_suffix('.sha256.txt').write_text(row['sha256'] + '  ' + destination.name + '\n', 'utf8')
    result = dict(status='DELIVERED_BOTH_A_ORIGINAL_8MIB_ALPHA8_PENDING_USER_RUNTIME_TEST', choice='A', releases=proofs, existing_release_hashes_preserved=True, automatic_installation=False, cleanup_performed=False, game_or_emulator_launched=False, runtime_tested=False)
    save(DOC / '双作Alpha8_A_交付记录.json', result)
    note = ['# MAIN / FAN 原版8 MiB Alpha8 · A阴影交付', '', '用户最终选择A。B只保留颜色模拟预览，没有修改任何DLL/AOT阴影参数。', '两作均恢复2048×4096、Alpha8、外置8 MiB；Texture10/Material9与各自原版逐字节相同，Font非映射字段和8206原字符advance恢复原值。', '全部14613字符保留。只将≤4/255的极淡覆盖率置零后重排并加1px透明护边，保留已选23px字形栅格和更深的全部像素；没有新增空白字形。', '必要变化仍包括中文字符映射、字形图像和对应UV/几何；不能称整套字库与日文原版完全相同。此前+2字距撤回，常规全角恢复22，保留既有译文/换行。', '最终ZIP、全字符、原生载体、其他对象/全文与配对模块均独立回读。新装和既有版本单archive更新/恢复在隔离目录验证。', '**未安装、未运行游戏、未测实际峰值；PSV实机存档C2-2000-2是否改善尚未证明。**', '旧包、原游戏、字体/许可、译库及备份保留。本轮无清理。', '']
    for row, proof in zip(rows, proofs):
        note.extend([f"## {row['label'].upper()} / {row['title_id']} / v{row['version']}", f"补丁：`{row['destination']}`", f"SHA-256：`{row['sha256']}`", f"字节数：{row['bytes']:,}", ''])
    (DOC / '双作Alpha8_A_交付说明.md').write_text('\n\n'.join(note), 'utf8')
    sources = DOC / '本轮Alpha8源码'
    sources.mkdir(exist_ok=True)
    for name in ['dual_common.py', 'prepare_alpha8_plan.py', 'build_alpha8_releases.py', 'verify_publish_alpha8.py', 'measure_alpha8_masks.py', 'alpha8_intake.py']:
        shutil.copyfile(W / name, sources / name)
    log('两部A版8MiB Alpha8补丁已交付PSV目录，最终包再次回读通过；没有安装、运行或清理。等待用户入游戏复测字体与存档，B仍仅为预览。')
    print(json.dumps(dict(status=result['status'], releases=[{k: p[k] for k in ['label', 'path', 'version', 'zip_sha256', 'zip_bytes']} for p in proofs], runtime_tested=False), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
