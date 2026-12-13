"""Package/finalize the approved font-only revision without changing v0.1.4."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_664804aeb3 as _ptp_config
import argparse
import json
import shutil
import zipfile
from pathlib import Path
from finalize_bootfix_v011 import write_once_or_equal
from project_io import REPORT, WORK, progress, save_json, sha, update_state
from release_bootfix_v011 import read_json
ROOT = WORK / 'analysis/fontweight_v015'
STAGE = WORK / 'build/fontweight_v015/stage'
FILENAME = 'Koyoi_Kiryu_Chikage_Yukinojo_NS_简体中文补丁_v0.1.5_20261207.zip'

def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf-8')

def package():
    baseline = read_json(WORK / 'analysis/nameentry_v014/release_final.json')
    assert sha(Path(baseline['path']).read_bytes()) == baseline['sha256']
    verification = read_json(ROOT / 'stage_verification.json')
    build = read_json(ROOT / 'build_audit.json')
    scope = read_json(ROOT / 'exact_scope.json')
    font = read_json(ROOT / 'font_audit.json')
    approval = read_json(ROOT / 'approval.json')
    assert verification['passed'] and verification['resources'] == 32
    assert verification['font_revision_verification']['updated_han_glyphs'] == 7531
    assert verification['approved_sample_glyphs_equal'] == font['approved_sample_count'] == 51
    assert scope['unchanged_resources'] == 31 and approval['selected'] == 'B'
    assert scope['baseline_sha256'] == baseline['sha256']
    destination = Path(read_json(WORK / 'intake/project.json')['output_root']) / FILENAME
    partial = destination.with_suffix('.zip.partial')
    assert not destination.exists() and (not partial.exists())
    replaced = {'安装说明.txt', '发布清单.json', '静态核验.json', 'SHA256SUMS.txt'}
    with zipfile.ZipFile(baseline['path']) as old:
        assert old.testzip() is None
        payload = {name: old.read(name) for name in old.namelist() if not name.startswith('atmosphere/') and name not in replaced}
        manifest = json.loads(old.read('发布清单.json'))
        assert manifest['version'] == '0.1.4'
        title = manifest['name'].removesuffix(' 简体中文补丁')
        marker = title + '\nNintendo Switch 简体中文补丁 v0.1.4'
        notes = old.read('安装说明.txt').decode('utf-8-sig')
        assert notes.count(marker) == 1
        basic_notes = marker.replace('v0.1.4', 'v0.1.5') + notes.split(marker, 1)[1]
        old_line = '沿用用户确认的A方案：思源宋体SC Bold700，50px栅格、共同基线47、1.5px浅色细边。'
        new_line = '沿用思源宋体SC Bold700，应用本次确认的B横画加粗：50px栅格、基线47、1.5px浅边；横画约增厚1.25px。'
        assert basic_notes.count(old_line) == 1
        basic_notes = basic_notes.replace(old_line, new_line)
        old_line = '原字体样本40字符逐项确认解码像素及度量相等。18个超宽字形只在水平方向57→56像素适配原字格，未裁字。'
        new_line = '本次B小样51字符与完整字库逐项确认像素/度量一致；18个原有57→56像素水平适配保留，未裁字。'
        assert basic_notes.count(old_line) == 1
        basic_notes = basic_notes.replace(old_line, new_line)
        changed = []
        for row in build['resources']:
            data = (STAGE / row['path']).read_bytes()
            assert len(data) == row['bytes'] and sha(data) == row['sha256']
            prior = old.read(row['path'])
            if data != prior:
                changed.append(row['path'])
                assert sha(prior) == scope['changed_resources'][0]['before_sha256']
                assert sha(data) == scope['changed_resources'][0]['after_sha256']
            payload[row['path']] = data
        assert changed == [scope['changed_resources'][0]['path']]
    intro = _ptp_config.value('text_data_cb7ff77f53')
    manifest['font'].update(sha256=font['sha256'], approved_sample_pixels_metrics_equal=51, approved_appearance='B: horizontal strokes approximately +1.25px before downsampling', weight_revision=build['font_revision'], all_native_metrics_and_mappings_unchanged=True, updated_han_glyphs=7531, retained_non_han_glyphs=757)
    manifest.update(version='0.1.5', resources=build['resources'], font_only_revision=scope, runtime_status='awaiting_user_B_font_and_nameentry_retest', runtime_tested=False)
    payload['安装说明.txt'] = (intro + basic_notes).encode('utf-8-sig')
    for name, obj in (('发布清单.json', manifest), ('静态核验.json', verification), ('字体横画修订_v0.1.5.json', scope), ('完整字库核验_v0.1.5.json', font), ('字库B方案确认.json', approval)):
        payload[name] = json_bytes(obj)
    payload['SHA256SUMS.txt'] = ''.join((f'{sha(data)}  {name}\n' for name, data in sorted(payload.items()))).encode('utf-8')
    with zipfile.ZipFile(partial, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(partial) as archive:
        assert archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist())) == len(payload)
        assert set(archive.namelist()) == payload.keys()
        for name, data in payload.items():
            assert archive.read(name) == data
    partial.rename(destination)
    record = {'version': '0.1.5', 'path': str(destination), 'bytes': destination.stat().st_size, 'sha256': sha(destination.read_bytes()), 'zip_members': len(payload), 'runtime_resources': 32, 'baseline_path': baseline['path'], 'baseline_sha256': baseline['sha256'], 'font_sha256': font['sha256'], 'approved_font_option': 'B', 'font_preview_approved': True, 'readback_pending': True, 'static_verified': False, 'runtime_tested': False, 'accepted_by_user': False}
    save_json(ROOT / 'release_candidate.json', record)
    update_state(stage='font_B_v015_packaged_pending_readback', release_candidate=record, pending=['Final v0.1.5 ZIP readback', 'Eden replacement', 'User font/name-entry retest'])
    progress(f'v0.1.5 B字库正式候选ZIP已生成：{len(payload)}成员、32资源；仅字体纹理变化，接下来独立核验正式压缩包。')
    print(json.dumps(record, ensure_ascii=False, indent=2))

def finalize():
    release = read_json(ROOT / 'release_candidate.json')
    verification = read_json(ROOT / 'release_readback.json')
    visual = read_json(ROOT / 'release_visual.json')
    assert verification['passed'] and verification['all_zip_members_hash_verified']
    assert verification['zip'] == visual['zip'] == release['path']
    assert visual['font_sha256'] == release['font_sha256']
    assert verification['font_revision_verification']['approved_sample_glyphs_equal'] == 51
    path = Path(release['path'])
    assert sha(path.read_bytes()) == release['sha256']
    assert sha(Path(release['baseline_path']).read_bytes()) == release['baseline_sha256']
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read('发布清单.json'))
        assert manifest['version'] == '0.1.5'
        assert manifest['resources'] == read_json(ROOT / 'build_audit.json')['resources']
        assert len(archive.namelist()) == release['zip_members']
        notes = archive.read('安装说明.txt')
    checksum = path.with_suffix('.zip.sha256')
    instructions = path.with_name(path.stem + '_安装说明.txt')
    write_once_or_equal(checksum, f"{release['sha256']}  {path.name}\n".encode('utf-8'))
    write_once_or_equal(instructions, notes)
    release.update(readback_pending=False, static_verified=True, instructions=str(instructions), checksum_file=str(checksum), runtime_status='awaiting_user_B_font_and_nameentry_retest')
    for target in (ROOT / 'release_final.json', WORK / 'analysis/release_final.json', REPORT / '正式发布_v0.1.5.json', REPORT / '正式发布.json'):
        save_json(target, release)
    evidence = REPORT / '横画加粗_v0.1.5证据'
    evidence.mkdir(exist_ok=True)
    for name in ('approval.json', 'font_audit.json', 'raster_preflight.json', 'build_audit.json', 'exact_scope.json', 'font_contract.json', 'stage_verification.json', 'release_readback.json', 'release_visual.json'):
        shutil.copy2(ROOT / name, evidence / name)
        assert (ROOT / name).read_bytes() == (evidence / name).read_bytes()
    source_target = evidence / 'sources'
    source_target.mkdir(exist_ok=True)
    for name in ('build_horizontal_weight_v015.py', 'horizontal_weight_contract.py', 'stage_horizontal_weight_v015.py', 'verify_native_patch.py', 'preview_horizontal_weight.py', 'release_horizontal_weight_v015.py', 'render_horizontal_weight_v015.py', 'install_horizontal_weight_v015.py'):
        shutil.copy2(WORK / 'sources' / name, source_target / name)
        assert (WORK / 'sources' / name).read_bytes() == (source_target / name).read_bytes()
    report = f"# v0.1.5 B方案横画加粗\n\n日期：2026-12-07。用户已确认实际BFFNT小样中的B档；这是字体外观方案确认，尚非完整游戏运行验收。\n\n- ZIP：`{path}`\n- 大小：{release['bytes']:,}字节；SHA-256：`{release['sha256']}{_ptp_config.value('text_data_21a94f79ee')}"
    (REPORT / '发布报告_v0.1.5_20261207.md').write_text(report, encoding='utf-8')
    update_state(stage='font_B_v015_verified_pending_install', release=release, release_candidate=release, static_verified=True, runtime_tested=False, pending=['Eden replacement', 'User font/name-entry runtime retest'])
    progress(f"v0.1.5正式ZIP及B小样一致性回读通过：SHA256 {release['sha256']}，51样本相等、无缺字无裁切；准备更新Eden，待用户实际运行复测。")
    print(json.dumps(release, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--finalize', action='store_true')
    args = parser.parse_args()
    finalize() if args.finalize else package()
