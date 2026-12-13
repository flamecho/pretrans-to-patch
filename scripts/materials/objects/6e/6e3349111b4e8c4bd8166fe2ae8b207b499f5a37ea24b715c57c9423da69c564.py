"""Build E from bootable B, replacing only shared FONT__INFO.PAK."""
import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import hashlib
import json
import sys
import zipfile
TASK = Path(__file__).resolve().parent
ROOT = TASK.parent
PREVIOUS = ROOT / _ptp_config.value('input_088a53ad50')
OUTPUT = Path(_ptp_config.value('input_690dea49c1'))
REPORT = ROOT / '解析报告/Yamiiro_NS_20261205'
TITLE = '010024F024250000'
BUILD = '9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000'
PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
B_ROMFS = TASK / 'diagnostic_A_readback/atmosphere/contents/010024F024250000/romfs'
C_ROMFS = TASK / 'diagnostic_C_stage/atmosphere/contents/010024F024250000/romfs'
B_IPS = TASK / 'diagnostic_B_stage/atmosphere/exefs_patches/Yamiiro_diagB_nativeOnly' / f'{BUILD}.ips'
STAGE = TASK / 'diagnostic_E_stage_verified'
DEST = OUTPUT / '[NS-JP]闇色の魔珠_黑屏对照E_仅新字库信息旧字体_20261206.zip'
IPS_MEMBER = f'atmosphere/exefs_patches/Yamiiro_diagE_newInfoOnly/{BUILD}.ips'
sys.path[:0] = [str(PREVIOUS), str(PREVIOUS / 'pydeps'), str(ROOT / 'tools'), str(TASK)]
import yamiiro_cz_font as cz
from audit_yamiiro import pak
from build_yamiiro_native_ui import apply_ips
from build_script_only_diagnostic import file_sha, sha, write_json, load_module, progress, SKILL
from verify_release import verify_scripts

def member(data, name):
    directory = pak(data)
    start, length = directory['entries'][directory['names'].index(name)]
    return data[start:start + length]

def main():
    assert not STAGE.exists() and (not DEST.exists())
    for source in (B_ROMFS, C_ROMFS, B_IPS):
        assert source.exists()
    b_feedback = json.loads((TASK / 'diagnostic_B_user_feedback.json').read_text('utf-8'))
    assert b_feedback['title_menu_reached'] and b_feedback['first_scenario_reached']
    c_feedback = json.loads((TASK / 'diagnostic_C_user_feedback.json').read_text('utf-8'))
    d_feedback = json.loads((TASK / 'diagnostic_D_user_feedback.json').read_text('utf-8'))
    assert not c_feedback['title_menu_reached'] and (not d_feedback['title_menu_reached'])
    expected = {f'{PREFIX}{path.relative_to(B_ROMFS).as_posix()}': file_sha(path) for path in sorted(B_ROMFS.rglob('*')) if path.is_file()}
    assert len(expected) == 8
    stage_romfs = STAGE / PREFIX
    stage_romfs.mkdir(parents=True)
    for source in sorted((path for path in B_ROMFS.rglob('*') if path.is_file())):
        target = STAGE / PREFIX / source.relative_to(B_ROMFS)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
    info_name = 'font_switch_1920/FONT__INFO.PAK'
    new_info = C_ROMFS / info_name
    shutil_source = new_info.read_bytes()
    target_info = STAGE / PREFIX / info_name
    target_info.write_bytes(shutil_source)
    b_info_hash = file_sha(B_ROMFS / info_name)
    new_info_hash = file_sha(target_info)
    old_atlas_hashes = {}
    for face in ('GOTHIC1', 'GOTHIC2', 'GOTHIC3', 'MINCHO', 'MODERN'):
        filename = f'FONT_{face}.PAK'
        old_data = (B_ROMFS / 'font_switch_1920' / filename).read_bytes()
        c_data = (C_ROMFS / 'font_switch_1920' / filename).read_bytes()
        old_dir = pak(old_data)
        c_dir = pak(c_data)
        assert old_dir['names'] == c_dir['names'] and len(old_dir['entries']) == 13
        old_atlas_hashes[filename] = sha(old_data)
    changed_b = [name for name, digest in expected.items() if sha((STAGE / name).read_bytes()) != digest]
    assert changed_b == [PREFIX + info_name]
    new_info_data = target_info.read_bytes()
    new_dir = pak(new_info_data)
    assert len(new_dir['entries']) == 13 and len(new_dir['names']) == 13
    info_rows = []
    for name, (start, length) in zip(new_dir['names'], new_dir['entries']):
        value = new_info_data[start:start + length]
        size, cell, count, shape, draw, lookup, metrics = cz.read_info(value)
        assert shape == 8 and count < 32768 and (len(draw) == 3 * count)
        assert len(metrics) == 131072 and max(lookup) < count
        assert 0 < cell < 256 and 0 < size < 128
        info_rows.append({'name': name, 'size': size, 'cell': cell, 'glyph_count': count, 'index_max': max(lookup), 'empty_lookup_count': sum((index == 0 for index in lookup))})
    assert len({row['size'] for row in info_rows}) == 13
    assert len(set((row['name'] for row in info_rows))) == 13
    script = stage_romfs / 'SCRIPT.PAK'
    rows, script_proof = verify_scripts(stage_romfs)
    assert file_sha(script) == expected[PREFIX + 'SCRIPT.PAK']
    ips = B_IPS.read_bytes()
    patched = apply_ips((PREVIOUS / 'main.flat').read_bytes(), ips)
    sampler = json.loads((PREVIOUS / 'native_ready/sampler_proof.json').read_text('utf-8'))
    original = (PREVIOUS / 'main.flat').read_bytes()
    for hook in sampler['hooks']:
        assert patched[hook['site']:hook['site'] + 4] == original[hook['site']:hook['site'] + 4]
        for at in hook['padding']:
            assert patched[at:at + 12] == original[at:at + 12]
    assert sha(ips) == json.loads((TASK / 'diagnostic_B_release_record.json').read_text('utf-8'))['ips_sha256']
    evidence = {'purpose': 'diagnostic_E_only_new_FONT_INFO_on_user_confirmed_bootable_B', 'runtime_tested': False, 'user_bootable_baseline_B_sha256': b_feedback['zip_sha256'], 'user_failed_diagnostics_C_D_sha256': [c_feedback['zip_sha256'], d_feedback['zip_sha256']], 'only_changed_romfs_file_relative_to_B': PREFIX + info_name, 'old_font_info_sha256': b_info_hash, 'new_font_info_sha256': new_info_hash, 'old_atlas_sha256': old_atlas_hashes, 'ips_sha256': sha(ips), 'ips_matches_B_no_sampler_patch': True, 'sampler_hooks_remain_disabled': True, 'text_control_flow_and_script_unchanged': script_proof, 'font_info_entries': info_rows, 'intentional_mismatch': 'new glyph lookup/cell metadata with original five atlas payloads; visual output is diagnostic and may be incomplete', 'native_font_info_readback': True}
    (STAGE / IPS_MEMBER).parent.mkdir(parents=True)
    (STAGE / IPS_MEMBER).write_bytes(ips)
    readme = _ptp_config.value('text_data_4e143ef5b5')
    (STAGE / '先读我_对照E安装说明.txt').write_text(readme, encoding='utf-8')
    payloads = [{'path': path.relative_to(STAGE).as_posix(), 'size': path.stat().st_size, 'sha256': file_sha(path)} for path in sorted((STAGE / 'atmosphere').rglob('*')) if path.is_file()]
    assert len(payloads) == 9
    manifest = {'game': '闇色の魔珠', 'title_id': TITLE, 'build_id': BUILD, 'purpose': evidence['purpose'], 'runtime_tested': False, 'status': 'diagnostic_only_font_info_atlas_mismatch', 'payloads': payloads}
    write_json(STAGE / 'patch_manifest.json', manifest)
    all_files = sorted((path for path in STAGE.rglob('*') if path.is_file()))
    (STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{file_sha(path)}  {path.relative_to(STAGE).as_posix()}\n' for path in all_files)), encoding='utf-8')
    write_json(TASK / 'diagnostic_E_source_proof.json', evidence)
    progress('对照E源文件通过：相对于用户确认可启动B，仅FONT__INFO.PAK变化；旧五套字图和B的IPS保留。正在打包与完整回读。')
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((path for path in STAGE.rglob('*') if path.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    generic = load_module('generic_zip_verifier_E', SKILL / 'scripts/verify_patch_zip.py')
    generic_result = generic.verify(str(DEST), 'patch_manifest.json', ['atmosphere/'])
    switch = load_module('switch_zip_verifier_E', SKILL / 'scripts/verify_switch_patch_zip.py')
    switch_result = switch.verify(str(DEST), 'SHA256SUMS.txt', [''])
    with zipfile.ZipFile(DEST) as archive:
        for name, digest in expected.items():
            data = archive.read(name)
            wanted = new_info_hash if name == PREFIX + info_name else digest
            assert sha(data) == wanted
        assert archive.read(IPS_MEMBER) == ips
    record = {'path': str(DEST), 'bytes': DEST.stat().st_size, 'sha256': file_sha(DEST), 'runtime_tested': False, 'changed_runtime_files': [PREFIX + info_name], 'generic_zip_verifier': generic_result, 'switch_zip_verifier': switch_result}
    write_json(TASK / 'diagnostic_E_release_record.json', record)
    with (OUTPUT / (DEST.name + '.sha256.txt')).open('x', encoding='utf-8') as target:
        target.write(f"{record['sha256']}  {DEST.name}\n")
    (REPORT / '黑屏对照E_交付记录_20261206.md').write_text(f"{_ptp_config.value('text_data_8a672351b0')}{DEST}`\n\nSHA-256：`{record['sha256']}{_ptp_config.value('text_data_dbc84d9ab8')}{TASK / 'diagnostic_E_source_proof.json'}`\n", encoding='utf-8')
    with (REPORT / '黑屏修复台账.md').open('a', encoding='utf-8') as target:
        target.write(f"\n- 2026-12-06：C、D均未启动；对照E已构建并独立回读，以B为底仅替换FONT__INFO.PAK，待用户测试。SHA-256：`{record['sha256']}`。\n")
    progress(f"完整对照E ZIP核验通过：9个运行文件中仅FONT__INFO.PAK改变。SHA-256={record['sha256']}。")
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
