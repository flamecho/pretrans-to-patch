"""Build D: keep C's aligned fonts and enable only the two native sampler hooks."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import hashlib
import json
import struct
import sys
import zipfile
TASK = Path(__file__).resolve().parent
ROOT = TASK.parent
PREVIOUS = ROOT / _ptp_config.value('input_bef2f646f1')
OUTPUT = Path(_ptp_config.value('input_d807550709'))
REPORT = ROOT / '解析报告/Yamiiro_NS_20261205'
TITLE = '010024F024250000'
BUILD = '9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000'
STAGE = TASK / 'diagnostic_D_stage'
DEST = OUTPUT / '[NS-JP]闇色の魔珠_黑屏对照D_C字体加回采样钩子_20261206.zip'
IPS_NAME = f'atmosphere/exefs_patches/Yamiiro_diagD_enableSamplers/{BUILD}.ips'
sys.path[:0] = [str(PREVIOUS), str(PREVIOUS / 'pydeps'), str(ROOT / 'tools'), str(TASK)]
from build_yamiiro_native_ui import apply_ips, make_ips
from build_script_only_diagnostic import file_sha, sha, write_json, load_module, progress, SKILL

def main():
    assert not STAGE.exists() and (not DEST.exists())
    feedback = json.loads((TASK / 'diagnostic_C_user_feedback.json').read_text('utf-8'))
    assert not feedback['title_menu_reached'] and (not feedback['first_scenario_reached'])
    c_record = json.loads((TASK / 'diagnostic_C_release_record.json').read_text('utf-8'))
    c_install = json.loads((TASK / 'eden_diagnostic_C_installation.json').read_text('utf-8'))
    b_install = json.loads((TASK / 'eden_diagnostic_B_installation.json').read_text('utf-8'))
    assert c_record['packaged_font_regions_match_all_source_pixels']
    original = (PREVIOUS / 'main.flat').read_bytes()
    b_ips = (TASK / 'diagnostic_B_stage/atmosphere/exefs_patches/Yamiiro_diagB_nativeOnly' / f'{BUILD}.ips').read_bytes()
    full_ips = next((PREVIOUS / 'native_ready').glob('*.ips')).read_bytes()
    b_state = apply_ips(original, b_ips)
    enabled_state = apply_ips(original, full_ips)
    sampler = json.loads((PREVIOUS / 'native_ready/sampler_proof.json').read_text('utf-8'))
    ranges = []
    for hook in sampler['hooks']:
        ranges.append([hook['site'], hook['site'] + 4])
        ranges.extend([[padding, padding + 12] for padding in hook['padding']])
    allowed = {address for start, end in ranges for address in range(start, end)}
    assert len(allowed) == 80
    assert all((b_state[position] == original[position] for start, end in ranges for position in range(start, end)))
    changed = {position: enabled_state[position:position + 1] for position in range(len(original)) if b_state[position] != enabled_state[position]}
    assert changed and set(changed).issubset(allowed)
    changed_positions = set(changed)
    expected_D = bytearray(b_state)
    for position, value in changed.items():
        expected_D[position:position + 1] = value
    expected_D = bytes(expected_D)
    assert all((expected_D[position] == enabled_state[position] for position in changed))
    assert all((a == b for index, (a, b) in enumerate(zip(expected_D, b_state)) if index not in changed_positions))
    sampler_delta = make_ips(changed)
    assert apply_ips(b_state, sampler_delta) == expected_D
    full_differences = {}
    cursor = 0
    while cursor < len(original):
        if original[cursor] == expected_D[cursor]:
            cursor += 1
            continue
        start = cursor
        while cursor < len(original) and original[cursor] != expected_D[cursor]:
            cursor += 1
        full_differences[start] = expected_D[start:cursor]
    patch = make_ips(full_differences)
    assert apply_ips(original, patch) == expected_D
    assert apply_ips(b_state, patch) == expected_D
    for hook in sampler['hooks']:
        site = hook['site']
        assert enabled_state[site:site + 4] != original[site:site + 4]
    assert all((expected_D[start:end] == enabled_state[start:end] for start, end in ranges))
    assert len(changed) == 68 and len(ranges) == 8
    assert sha(b_ips) == b_install['installed_payloads'][f'新建文件夹/exefs/{BUILD}.ips']
    assert c_install['installed_payloads'][f'新建文件夹/romfs/SCRIPT.PAK'] == b_install['installed_payloads'][f'新建文件夹/romfs/SCRIPT.PAK']
    assert all((c_install['installed_payloads'][f'新建文件夹/romfs/{name}'] == digest for name, digest in b_install['installed_payloads'].items() if name.startswith('romfs/') and (not name.startswith('romfs/font_switch_1920/'))))
    c_manifest = json.loads((TASK / 'diagnostic_C_stage/patch_manifest.json').read_text('utf-8'))
    romfs_prefix = f'atmosphere/contents/{TITLE}/romfs/'
    romfs = [{'path': row['path'][len(romfs_prefix):], 'sha256': row['sha256'], 'size': row['size']} for row in c_manifest['payloads'] if row['path'].startswith(romfs_prefix)]
    assert len(romfs) == 8
    expected_mod = {f"新建文件夹/romfs/{row['path']}": row['sha256'] for row in romfs}
    assert all((c_install['installed_payloads'][name] == digest for name, digest in expected_mod.items()))
    evidence = {'purpose': 'diagnostic_D_only_enable_two_sampler_hooks_with_C_aligned_font_set', 'title_id': TITLE, 'build_id': BUILD, 'source_C_zip_sha256': c_record['sha256'], 'source_C_runtime_font_hashes': {row['path']: row['sha256'] for row in c_manifest['payloads'] if '/font_switch_1920/' in row['path']}, 'source_C_script_sha256': c_install['installed_payloads'][f'新建文件夹/romfs/SCRIPT.PAK'], 'source_C_param_sha256': c_install['installed_payloads'][f'新建文件夹/romfs/PARAM.PAK'], 'only_tested_variable': 'enable two native font-sampling hook calls and six corresponding code-cave blocks', 'sampler_hooks': [row['site'] for row in sampler['hooks']], 'enabled_code_ranges': ranges, 'changed_native_byte_count': len(changed), 'ips_bytes': len(patch), 'ips_sha256': sha(patch), 'all_non_sampler_native_bytes_identical_to_B': True, 'all_C_romfs_files_retained_byte_identically': True, 'native_sampler_cpu_cases_passed': len(sampler['cpu_tests']), 'runtime_tested': False}
    STAGE.mkdir()
    patch_path = STAGE / IPS_NAME
    patch_path.parent.mkdir(parents=True)
    patch_path.write_bytes(patch)
    write_json(STAGE / '静态对照证据.json', evidence)
    readme = _ptp_config.value('text_data_86361f69bf')
    (STAGE / '先读我_对照D安装说明.txt').write_text(readme, encoding='utf-8')
    manifest = {**evidence, 'payloads': [{'path': IPS_NAME, 'size': len(patch), 'sha256': sha(patch)}]}
    write_json(STAGE / 'patch_manifest.json', manifest)
    files = sorted((path for path in STAGE.rglob('*') if path.is_file()))
    sums = ''.join((f'{file_sha(path)}  {path.relative_to(STAGE).as_posix()}\n' for path in files))
    (STAGE / 'SHA256SUMS.txt').write_text(sums, encoding='utf-8')
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((path for path in STAGE.rglob('*') if path.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    generic = load_module('generic_zip_verifier_D', SKILL / 'scripts/verify_patch_zip.py')
    generic_result = generic.verify(str(DEST), 'patch_manifest.json', ['atmosphere/'])
    switch = load_module('switch_zip_verifier_D', SKILL / 'scripts/verify_switch_patch_zip.py')
    switch_result = switch.verify(str(DEST), 'SHA256SUMS.txt', [''])
    with zipfile.ZipFile(DEST) as archive:
        assert archive.read(IPS_NAME) == patch
        assert {name for name in archive.namelist() if name.startswith('atmosphere/')} == {IPS_NAME}
        assert not any((name.lower().endswith(('.xci', '.nsp', '.nca', '.exe', '.dll')) for name in archive.namelist()))
    record = {'path': str(DEST), 'bytes': DEST.stat().st_size, 'sha256': file_sha(DEST), 'ips_bytes': len(patch), 'ips_sha256': sha(patch), 'runtime_tested': False, 'generic_zip_verifier': generic_result, 'switch_zip_verifier': switch_result, 'only_sampler_ranges_changed': True}
    write_json(TASK / 'diagnostic_D_source_proof.json', evidence)
    write_json(TASK / 'diagnostic_D_release_record.json', record)
    with (OUTPUT / (DEST.name + '.sha256.txt')).open('x', encoding='utf-8') as target:
        target.write(f"{record['sha256']}  {DEST.name}\n")
    (REPORT / '黑屏对照D_交付记录_20261206.md').write_text(f"{_ptp_config.value('text_data_fab5c92819')}{DEST}`\n\nSHA-256：`{record['sha256']}{_ptp_config.value('text_data_4ecc3e2301')}{TASK / 'native_texture_stride_proof.json'}`\n\n程序差分与安装证据：`{TASK / 'diagnostic_D_source_proof.json'}`\n", encoding='utf-8')
    with (REPORT / '黑屏修复台账.md').open('a', encoding='utf-8') as target:
        target.write(f"\n- 2026-12-06：用户确认C标题与第一段均打不开；对照D已构建，保留C字库与RomFS，只恢复两个采样调用/六段代码填充区。SHA-256：`{record['sha256']}`，待启动测试。\n")
    progress('用户确认C标题与第一段均打不开；对照D完整ZIP已回读，保留C全部RomFS，仅恢复两个字体采样钩子，开始切换Eden。')
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
