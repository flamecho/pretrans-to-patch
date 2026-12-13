"""Prepare diagnostic B: keep A's working RomFS and change only native UI IPS."""
import _ptp_source_config_943f422ec3 as _ptp_config
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile
TASK = Path(__file__).resolve().parent
ROOT = TASK.parent
PREVIOUS = ROOT / _ptp_config.value('input_87bd818985')
OUTPUT = Path(_ptp_config.value('input_8ef722ba9b'))
TITLE = '010024F024250000'
BUILD = '9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000'
DEST = OUTPUT / '[NS-JP]闇色の魔珠_黑屏对照B_沿用A字体脚本仅新程序_20261206.zip'
STAGE = TASK / 'diagnostic_B_stage'
IPS_NAME = f'atmosphere/exefs_patches/Yamiiro_diagB_nativeOnly/{BUILD}.ips'
A_ROOT = TASK / 'diagnostic_A_readback'
A_ROMFS = A_ROOT / f'atmosphere/contents/{TITLE}/romfs'
EXPECTED_IPS_SHA = 'baa96c0fed303ab2e540ad52e7ed432db2802ab53492f4481c46b566a1bc9e1e'
sys.path[:0] = [str(PREVIOUS), str(PREVIOUS / 'pydeps'), str(ROOT / 'tools'), str(TASK)]
from a64_refs import refs
from build_yamiiro_native_ui import apply_ips, make_ips
from build_script_only_diagnostic import file_sha, load_module, progress, write_json, SKILL
from verify_release import apply_classic_ips

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    assert not DEST.exists() and (not STAGE.exists())
    feedback = json.loads((TASK / 'diagnostic_A_user_feedback.json').read_text('utf-8'))
    assert feedback['title_menu_reached'] and feedback['first_scenario_reached']
    original = (PREVIOUS / 'main.flat').read_bytes()
    full_ips = next((PREVIOUS / 'native_ready').glob('*.ips')).read_bytes()
    full = apply_classic_ips(original, full_ips)
    restored = bytearray(full)
    sampler = json.loads((PREVIOUS / 'native_ready/sampler_proof.json').read_text('utf-8'))
    disabled_ranges = []
    for hook in sampler['hooks']:
        for start, length in [(hook['site'], 4)] + [(site, 12) for site in hook['padding']]:
            restored[start:start + length] = original[start:start + length]
            disabled_ranges.append([start, start + length])
    patched = bytes(restored)
    differences = {}
    cursor = 0
    while cursor < len(original):
        if original[cursor] == patched[cursor]:
            cursor += 1
            continue
        start = cursor
        while cursor < len(original) and original[cursor] != patched[cursor]:
            cursor += 1
        differences[start] = patched[start:cursor]
    ips = make_ips(differences)
    assert apply_ips(original, ips) == patched
    assert apply_classic_ips(original, ips) == patched
    assert sha(ips) == EXPECTED_IPS_SHA
    allowed = {at for start, end in disabled_ranges for at in range(start, end)}
    assert all((left == right or at in allowed for at, (left, right) in enumerate(zip(full, patched))))
    for start, end in disabled_ranges:
        assert patched[start:end] == original[start:end]
    native_proof = json.loads((PREVIOUS / 'native_ready/proof.json').read_text('utf-8'))
    text_size = struct.unpack_from('<I', (PREVIOUS / 'main').read_bytes(), 24)[0]
    decoded = refs(patched, text_size)
    for row in native_proof['supplements']:
        encoding = row.get('encoding', 'utf-8')
        data = row['translation'].encode(encoding)
        at = row['offset']
        assert patched[at:at + len(data)] == data
    for row in native_proof['pointer_edits']:
        if row['kind'] == 'derived_end_pointer':
            word = struct.unpack_from('<I', patched, row['address'])[0]
            assert word >> 10 & 4095 == row['new_length']
        else:
            assert decoded[row['address']] == row['new_end']
    assert patched[3318240:3318244].decode('utf-16le') == '莉卡'
    assert patched[3321978:3321986].decode('utf-16le') == '斯塔尼斯'
    assert struct.unpack_from('<I', patched, 2512840)[0] == 2432704776
    required_romfs = [{'path': path.relative_to(A_ROMFS).as_posix(), 'size': path.stat().st_size, 'sha256': file_sha(path)} for path in sorted(A_ROMFS.rglob('*')) if path.is_file()]
    assert len(required_romfs) == 8
    a_install = json.loads((TASK / 'eden_diagnostic_A_installation.json').read_text('utf-8'))
    for row in required_romfs:
        assert a_install['installed_payloads'][f"新建文件夹/romfs/{row['path']}"] == row['sha256']
    proof = {'purpose': 'diagnostic_B_keep_A_romfs_replace_native_only', 'title_id': TITLE, 'build_id': BUILD, 'source_A_zip_sha256': feedback['package_sha256'], 'only_changed_installed_file': f'exefs/{BUILD}.ips', 'required_romfs': required_romfs, 'ips_bytes': len(ips), 'ips_sha256': sha(ips), 'new_native_supplements': len(native_proof['supplements']), 'new_native_pointer_edits': len(native_proof['pointer_edits']), 'disabled_sampler_ranges': disabled_ranges, 'all_other_native_bytes_match_v1_1_1': True, 'native_strings_and_pointer_targets_verified': True, 'runtime_tested': False, 'font_coverage_complete': False}
    STAGE.mkdir()
    ips_path = STAGE / IPS_NAME
    ips_path.parent.mkdir(parents=True)
    ips_path.write_bytes(ips)
    write_json(STAGE / '静态对照证据.json', proof)
    readme = _ptp_config.value('text_data_a669189fe0')
    (STAGE / '先读我_对照B安装说明.txt').write_text(readme, encoding='utf-8')
    manifest = {**proof, 'payloads': [{'path': IPS_NAME, 'size': len(ips), 'sha256': sha(ips)}]}
    write_json(STAGE / 'patch_manifest.json', manifest)
    files = sorted((path for path in STAGE.rglob('*') if path.is_file()))
    sums = ''.join((f'{file_sha(path)}  {path.relative_to(STAGE).as_posix()}\n' for path in files))
    (STAGE / 'SHA256SUMS.txt').write_text(sums, encoding='utf-8')
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((path for path in STAGE.rglob('*') if path.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    generic = load_module('generic_patch_zip_check_B', SKILL / 'scripts/verify_patch_zip.py')
    generic_result = generic.verify(str(DEST), 'patch_manifest.json', ['atmosphere/'])
    switch = load_module('switch_patch_zip_check_B', SKILL / 'scripts/verify_switch_patch_zip.py')
    switch_result = switch.verify(str(DEST), 'SHA256SUMS.txt', [''])
    with zipfile.ZipFile(DEST) as archive:
        assert archive.read(IPS_NAME) == ips
        assert [name for name in archive.namelist() if name.startswith('atmosphere/')] == [IPS_NAME]
        assert not any((name.lower().endswith(('.xci', '.nsp', '.nca', '.exe', '.dll')) for name in archive.namelist()))
    record = {'path': str(DEST), 'bytes': DEST.stat().st_size, 'sha256': file_sha(DEST), 'ips_path': str(ips_path), 'ips_sha256': sha(ips), 'runtime_tested': False, 'generic_zip_verifier': generic_result, 'switch_zip_verifier': switch_result}
    write_json(TASK / 'diagnostic_B_source_proof.json', proof)
    write_json(TASK / 'diagnostic_B_release_record.json', record)
    with (OUTPUT / (DEST.name + '.sha256.txt')).open('x', encoding='utf-8') as target:
        target.write(f"{record['sha256']}  {DEST.name}\n")
    with (ROOT / '解析报告/Yamiiro_NS_20261205/黑屏修复台账.md').open('a', encoding='utf-8') as target:
        target.write(f"{_ptp_config.value('text_data_16b29704ab')}{DEST}`；SHA-256：`{record['sha256']}`。\n")
    progress('用户已确认A的标题及首段都能进入；B已准备，保留相同8个RomFS，仅改变IPS；206条原生补译、31项指针及禁用采样范围均通过静态核验。')
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
