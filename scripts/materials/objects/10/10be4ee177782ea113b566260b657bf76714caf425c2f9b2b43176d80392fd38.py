"""Read back final archives, check the exact native reconstruction, then deliver."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a9df80ea8b as _ptp_config
from collections import Counter, defaultdict
from copy import deepcopy
import gc
import importlib.util
from io import BytesIO
import shutil
from build_revision import *
from probe_revision import verify, catalog_voices
from probe_voice_routing_20261205 import VoiceProbe
from audit_voice_route_revision_20261205 import expected_route
OUT = ROOT / 'outputs'
DELIVERY = Path(_ptp_config.value('input_8acb07ef3b'))
FULL = 'sins_of_KALEIDO_简体中文补丁_v0.3.11_2026-12-06_大气层选项与Log语音修复候选.zip'
UPDATE = 'sins_of_KALEIDO_简体中文补丁_v0.3.11_2026-12-06_覆盖v0.3.10选项与Log语音修复候选.zip'

def filehash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def readme(update):
    scope = '覆盖更新包：必须已完整安装v0.3.10大气层汉化。33份运行文件全部一起覆盖。' if update else '完整大气层汉化包：共90份运行文件，无需先装旧版。'
    return f"《sins of KALEIDO 塔巡りし因果の魔女》v0.3.11（2026-12-06）\n选项卡住与Log语音重播修复候选\n\n{scope}{_ptp_config.value('text_data_15dfc03646')}"

def add_bytes(archive, name, data, files):
    archive.writestr(name, data)
    files.append({'path': name, 'size': len(data), 'sha256': sha(data)})

def add_source(archive, source, name, files, dest=None):
    dest = dest or name
    size, digest = (0, hashlib.sha256())
    with source.open(name) as a, archive.open(dest, 'w', force_zip64=True) as b:
        while (data := a.read(4 * 1024 * 1024)):
            b.write(data)
            digest.update(data)
            size += len(data)
    files.append({'path': dest, 'size': size, 'sha256': digest.hexdigest()})

def generic_verify(path):
    report = []
    for script, manifest, prefixes in [('verify_patch_zip.py', 'patch_manifest.json', []), ('verify_switch_patch_zip.py', 'SHA256SUMS.txt', ['atmosphere/'])]:
        spec = importlib.util.spec_from_file_location(script[:-3], Path(_ptp_config.value('input_f9a298b1c5')) / script)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        report.append(m.verify(path, manifest, prefixes))
    return report

def label_rows(tree):
    return [r['data'] for r in tree['references']['RefIds'] if r['type']['class'] == 'LabelScriptLine']

def final_resources(archive, source, plan):
    groups = defaultdict(list)
    for row in plan:
        groups[row['bundle']].append(row)
    catalog = archive.read(CAT)
    oldcatalog = source.read(CAT)
    assert archive.read(CAT.replace('catalog.bin', 'catalog.hash')) == spookyhash.hash128(catalog).to_bytes(16, 'little').hex().encode('ascii')
    allowed = set()
    results, missing, voice_samples = ([], [], {})
    voices = catalog_voices((WORK / 'original/catalog.bin').read_bytes())
    for name, rows in sorted(groups.items()):
        member = ASSETS + name
        olddata, newdata = (source.read(member), archive.read(member))
        assert newdata == (STAGE / member).read_bytes()
        benv, bmono, before = read_script(olddata)
        aenv, amono, after = read_script(newdata)
        _, _, original = read_script((WORK / 'original/scripts' / name).read_bytes())
        brefs = {r['rid']: r for r in before['references']['RefIds']}
        arefs = {r['rid']: r for r in after['references']['RefIds']}
        assert label_rows(after) == label_rows(original)
        labels = defaultdict(list)
        for r in after['lines']:
            item = arefs[r['rid']]
            if item['type']['class'] == 'LabelScriptLine':
                labels[item['data']['labelText']].append(item['data']['lineIndex'])
        for row in rows:
            value = arefs[row['rid']]['data']['Param']['value'][0]['value']
            key, display = value.split(MARK)
            assert key == row['key'] and display == row['display']
            if not labels[key]:
                assert row['script'] in ('EV03_01', 'EV03_02', 'EV03_03') and key in ('EV03_0752', 'EV03_0803')
                missing.append({'script': row['script'], 'line': row['line'], 'key': key})
            arefs[row['rid']]['data']['Param']['value'][0]['value'] = row['display']
        assert after == before
        before_objects = {(o.assets_file.name, o.path_id): bytes(o.get_raw_data()) for o in benv.objects}
        for o in aenv.objects:
            if (o.assets_file.name, o.path_id) != (amono.assets_file.name, amono.path_id):
                assert bytes(o.get_raw_data()) == before_objects[o.assets_file.name, o.path_id]
        orefs = {r['rid']: r for r in original['references']['RefIds']}
        for rid, r in orefs.items():
            if r['type']['class'] != 'CMsg':
                continue
            original_value = r['data']['Text']['value']
            shipped = brefs[rid]['data']['Text']['value']
            parts = original_value.split(',')
            default = expected_route(parts, False, voices)
            custom = expected_route(parts, True, voices)
            category = (len(parts), parts[0] == '-1', default[1] in voices, custom[1] != default[1], parts[1].startswith('@'))
            voice_samples.setdefault(category, {'original': original_value, 'candidate': shipped, 'script': original['m_Name'], 'rid': rid})
        payload, _ = load_unityfs_payload(STAGE / member)
        crc = zlib.crc32(payload) & 4294967295
        records = find_bundle_records(catalog, name)
        assert len(records) == 1
        for r in records:
            assert r['catalog_crc32'] == crc and r['catalog_bundle_size'] == len(newdata)
            for field in ('crc_field_offset', 'bundle_size_field_offset'):
                allowed.update(range(r[field], r[field] + 4))
        results.append({'bundle': name, 'choices': len(rows), 'sha256': sha(newdata), 'unityfs_crc32': crc})
        if len(results) % 5 == 0:
            progress(f'最终ZIP回读{len(results)}/30个剧本包，原版标签/中文/其他字段与CRC一致。')
        del benv, aenv, before, after, original, brefs, arefs, orefs
        gc.collect()
    assert len(missing) == 6
    assert len(catalog) == len(oldcatalog)
    assert all((i in allowed for i, (a, b) in enumerate(zip(oldcatalog, catalog)) if a != b))
    disables = []
    for script in ('EV03_01', 'EV03_02', 'EV03_03'):
        name = next((r['bundle'] for r in plan if r['script'] == script))
        tree = read_script(archive.read(ASSETS + name))[2]
        refs = {r['rid']: r for r in tree['references']['RefIds']}
        for missing_row in [m for m in missing if m['script'] == script]:
            commands = sorted([r for r in refs.values() if 'playbackSpot' in r['data']], key=lambda r: r['data']['playbackSpot']['lineIndex'])
            line = missing_row['line']
            nearby = [r for r in commands if line < r['data']['playbackSpot']['lineIndex'] < line + 12]
            matches = [r for r in nearby if r['type']['class'] == 'CSelectDisable' and len(r['data']['Param']['value']) == 2 and (r['data']['Param']['value'][1]['value'] == '1')]
            assert matches, (script, missing_row, [(r['type']['class'], r['data'].get('Param')) for r in nearby])
            disables.append({'script': script, 'key': missing_row['key'], 'disabled_index': 1, 'disable_line': matches[0]['data']['playbackSpot']['lineIndex']})
    return ({'status': 'PASS', 'choices': 347, 'bundles': results, 'labels_identical_to_original': True, 'original_disabled_no_label_choices': disables, 'catalog_edits_only_30_crc_size_pairs': True, 'other_typetree_and_object_payloads_unchanged': True}, list(voice_samples.values()))

def voice_regression(raw, original, fixed, metadata, samples, base):
    voices = catalog_voices((WORK / 'original/catalog.bin').read_bytes())
    expected = []
    p = VoiceProbe(raw, original, original, metadata, voices, base)
    for row in samples:
        for custom in (False, True):
            expected.append(p.route(row['original'], custom))
    del p
    gc.collect()
    p = VoiceProbe(raw, original, fixed, metadata, voices, base)
    result = []
    n = 0
    for row in samples:
        parts = row['candidate'].split(',')
        for custom in (False, True):
            actual = p.route(row['candidate'], custom)
            wanted = expected[n]
            for field in ('voice', 'actor', 'voice_actor', 'exist_queries'):
                assert actual[field] == wanted[field], (row, custom, field, actual, wanted)
            display = parts[5 if custom else 4] if len(parts) == 6 else wanted['display']
            assert actual['display'] == display
            result.append({'script': row['script'], 'rid': row['rid'], 'custom_name': custom, 'voice': actual['voice'], 'voice_actor': actual['voice_actor'], 'display_preserved': True})
            n += 1
    del p
    gc.collect()
    return {'status': 'PASS', 'cases': result, 'native_route_matches_original': True, 'runtime_tested': False}

def overlay_restore(source, archive, changes):
    scratch = WORK / 'manual_overlay_test'
    records = []
    for member, path in changes.items():
        before, after = (source.read(member), archive.read(member))
        target = scratch / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(before)
        oldhash = filehash(target)
        shutil.copyfile(path, target)
        assert target.read_bytes() == after
        target.write_bytes(before)
        assert filehash(target) == oldhash
        records.append({'path': member, 'baseline_sha256': oldhash, 'candidate_sha256': sha(after)})
    return {'status': 'PASS', 'files': records, 'live_install_touched': False, 'save_touched': False}

def main():
    assert filehash(BASE) == BASE_SHA
    build = json.loads((STAGE / 'build_report.json').read_text('utf-8'))
    cpu = json.loads((STAGE / 'cpu_report.json').read_text('utf-8'))
    assert cpu['status'] == 'PASS'
    build['status'] = 'RESOURCE_BUILD_AND_PREPACKAGE_CPU_PASS'
    dump(STAGE / 'build_report.json', build)
    plan = json.loads((STAGE / 'choice_plan.json').read_text('utf-8'))
    changes = {p.relative_to(STAGE).as_posix(): p for p in (STAGE / 'atmosphere').rglob('*') if p.is_file()}
    assert len(changes) == 33
    OUT.mkdir(exist_ok=True)
    for name in (FULL, UPDATE):
        assert not (OUT / name).exists() and (not (DELIVERY / name).exists()), name
    defects = _ptp_config.value('defects_692730bee1')
    packages = []
    with zipfile.ZipFile(BASE) as source:
        basemani = json.loads(source.read('patch_manifest.json'))
        runtime = {n for n in source.namelist() if n.startswith('atmosphere/') and (not n.endswith('/'))}
        assert len(runtime) == 90 and changes.keys() < runtime
        for update, name in ((True, UPDATE), (False, FULL)):
            files, payloads = ([], [])
            path = OUT / name
            selected = set(changes) if update else runtime
            with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
                for n, member in enumerate(sorted(selected), 1):
                    if member in changes:
                        add_bytes(archive, member, changes[member].read_bytes(), files)
                    else:
                        add_source(archive, source, member, files)
                    payloads.append(dict(files[-1]))
                    if n % 15 == 0:
                        progress(f"{('更新包' if update else '完整包')}已封装{n}/{len(selected)}份运行文件。")
                if not update:
                    for member in source.namelist():
                        if member.startswith('atmosphere/') or member.endswith('/'):
                            continue
                        add_source(archive, source, member, files, 'docs/history-v0.3.10/' + member)
                add_bytes(archive, 'README_安装说明.txt', readme(update).encode('utf-8-sig'), files)
                add_bytes(archive, 'docs/v0.3.11/缺陷修复台账.json', encoded(defects), files)
                for report in ('build_report.json', 'cpu_report.json', 'choice_plan.json', 'choice_display_hook.S', 'native_patch_disassembly.txt'):
                    add_bytes(archive, 'docs/v0.3.11/' + report, (STAGE / report).read_bytes(), files)
                add_bytes(archive, 'SHA256SUMS.txt', ''.join((f"{p['sha256']}  {p['path']}\n" for p in payloads)).encode('utf-8'), files)
                manifest = {'version': '0.3.11', 'package_kind': 'update_requires_v0.3.10_full' if update else 'complete_atmosphere_overlay', 'title_id': '010090802801A000', 'build_id': 'AEF1FB44A4223FBA3CC364199CE3AA67', 'supported_game': basemani['supported_game'], 'baseline': {'filename': BASE.name, 'sha256': BASE_SHA}, 'runtime_payloads': payloads, 'files': files, 'changed_runtime_files': sorted(changes), 'runtime_tested': False, 'hardware_retest_required': True, 'old_startup_voice_nameplate_and_typography_preserved': True}
                archive.writestr('patch_manifest.json', encoded(manifest))
            checks = generic_verify(path)
            packages.append({'path': str(path), 'filename': name, 'bytes': path.stat().st_size, 'sha256': filehash(path), 'runtime_files': len(payloads), 'update_only': update, 'generic_verifiers': checks})
            progress(f"{('更新包' if update else '完整包')}路径、ZIP CRC与清单逐文件SHA-256通过。")
        with zipfile.ZipFile(OUT / FULL) as archive, zipfile.ZipFile(OUT / UPDATE) as update:
            assert {n for n in update.namelist() if n.startswith('atmosphere/')} == set(changes)
            for member in changes:
                assert archive.read(member) == update.read(member) == changes[member].read_bytes()
            for member in runtime - set(changes):
                assert archive.read(member) == source.read(member)
            resources, samples = final_resources(archive, source, plan)
            overlay = overlay_restore(source, archive, changes)
            metadata = archive.read(META)
            assert metadata == source.read(META)
            raw, original, baseline = load_native()
            fixed = image_tools.apply_patch(original, image_tools.parse_patch(archive.read(IPS)))
            assert sha(fixed) == build['native']['mapped_image_sha256']
            final_cpu = verify(raw, original, baseline, fixed, metadata, plan, bases=(519691042816,))
            voice_cpu = voice_regression(raw, original, fixed, metadata, samples, 519691042816)
    dump(OUT / 'v0.3.11_最终资源核验.json', resources)
    dump(OUT / 'v0.3.11_最终CPU核验.json', {'choice_log_startup': final_cpu, 'original_voice_route_regression': voice_cpu})
    dump(OUT / 'v0.3.11_手动覆盖恢复核验.json', overlay)
    report = {'status': 'STATIC_AND_ISOLATED_CPU_PASS_PENDING_HARDWARE_RETEST', 'version': '0.3.11', 'packages': packages, 'changed_runtime_files': 33, 'full_runtime_files': 90, 'unchanged_runtime_files': 57, 'choice_commands': 347, 'normal_choices': 296, 'sight_choices': 51, 'changed_story_bundles': 30, 'baseline_sha256': BASE_SHA, 'prior_releases_preserved': True, 'runtime_tested': False, 'audio_assets_and_catalog_locations_unchanged': True, 'no_game_or_emulator_launched': True, 'no_live_install_or_saves_modified': True, 'cleanup_performed': False, 'defects': defects, 'checks': {'resources': resources['status'], 'final_cpu': final_cpu['status'], 'voice_route': voice_cpu['status'], 'manual_overlay_and_restore': overlay['status']}}
    for package in packages:
        path = Path(package['path'])
        (OUT / (path.name + '.sha256.txt')).write_text(f"{package['sha256']}  {path.name}\n", encoding='utf-8')
        destination = DELIVERY / path.name
        with path.open('rb') as a, destination.open('xb') as b:
            shutil.copyfileobj(a, b, 8 * 1024 * 1024)
        assert filehash(destination) == package['sha256']
        package['delivery_copy'] = str(destination)
        shutil.copyfile(OUT / (path.name + '.sha256.txt'), DELIVERY / (path.name + '.sha256.txt'))
    assert filehash(BASE) == BASE_SHA
    dump(OUT / 'v0.3.11_发布核验报告.json', report)
    (OUT / 'v0.3.11_安装与复测说明.txt').write_text(readme(True) + '\n\n另附完整包，无需先装旧版。\n', encoding='utf-8-sig')
    shutil.copyfile(OUT / 'v0.3.11_发布核验报告.json', DELIVERY / 'sins_of_KALEIDO_v0.3.11_发布核验报告.json')
    shutil.copyfile(OUT / 'v0.3.11_安装与复测说明.txt', DELIVERY / 'sins_of_KALEIDO_v0.3.11_安装与复测说明.txt')
    progress('v0.3.11更新包与完整包已交付；最终ZIP资源、CPU负对照/回归与隔离覆盖恢复通过，实机语音与推进待复测，runtime_tested:false。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
