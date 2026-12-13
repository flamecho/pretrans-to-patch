"""Build a complete single-variable diagnostic from the accepted v1.0.0 ZIP."""
import _ptp_source_config_943f422ec3 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import sys
import zipfile
TASK = Path(__file__).resolve().parent
ROOT = TASK.parent
PREVIOUS = ROOT / _ptp_config.value('input_a5dc31b510')
OUTPUT = Path(_ptp_config.value('input_e01ad4f6d0'))
REPORT = ROOT / '解析报告/Yamiiro_NS_20261205'
SKILL = Path(_ptp_config.value('input_c38534fb92'))
TITLE = '010024F024250000'
BUILD = '9064D95DF5CFAA6F5D38C1C09BF6E369A57DF74D000000000000000000000000'
BASELINE_SHA = 'd44cef8f09a1b1c21e6ff1b0bfdf405bc93bc03f44ebcc94a3945c4194d7e9d4'
SCRIPT_SHA = 'f19f4f8c6f706e68a782c28df66c9bbe000b0a0cd17e8c5b6b5bebe4b681882d'
ROMFS_PREFIX = f'atmosphere/contents/{TITLE}/romfs/'
IPS_NAME = f'atmosphere/exefs_patches/Yamiiro_diagA_scriptOnly/{BUILD}.ips'
STAGE = TASK / 'diagnostic_A_stage'
READBACK = TASK / 'diagnostic_A_readback'
DEST = OUTPUT / '[NS-JP]闇色の魔珠_黑屏对照A_旧字体旧程序仅新脚本_20261206.zip'
SIZES = (16, 24, 37, 38, 40, 42, 44, 46, 48, 49, 50, 52, 56)
sys.path[:0] = [str(PREVIOUS), str(PREVIOUS / 'pydeps'), str(ROOT / 'tools')]
from audit_yamiiro import pak
import yamiiro_cz_font as cz
from verify_release import apply_classic_ips, verify_scripts

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    entry = f'\n- {stamp} NS《闇色の魔珠》：{text}\n'
    for path in (TASK / '进度.md', Path(_ptp_config.value('input_5e5afc325c'))):
        with path.open('a', encoding='utf-8') as target:
            target.write(entry)
    print(text, flush=True)

def inspect_old_fonts(romfs):
    font_dir = romfs / 'font_switch_1920'
    info_raw = (font_dir / 'FONT__INFO.PAK').read_bytes()
    layout = pak(info_raw)
    infos = {}
    required = set((PREVIOUS / 'final_required_chars.txt').read_text('utf-8'))
    rows = []
    for name, (position, length) in zip(layout['names'], layout['entries']):
        nominal, cell, count, shape, draw, indexes, metrics = cz.read_info(info_raw[position:position + length])
        assert nominal in SIZES and cell == nominal + 1
        missing = sorted((char for char in required if ord(char) >= 65536 or (not indexes[ord(char)] and (not char.isspace()))))
        infos[nominal] = {'cell': cell, 'glyphs': count, 'missing': ''.join(missing)}
    assert len(infos) == 13
    for path in sorted(font_dir.glob('FONT_*.PAK')):
        if path.name == 'FONT__INFO.PAK':
            continue
        raw = path.read_bytes()
        directory = pak(raw)
        assert len(directory['entries']) == 13
        for index, (name, (position, length)) in enumerate(zip(directory['names'], directory['entries'])):
            data = raw[position:position + length]
            assert data[:4] == b'CZ2\x00' and data[12] == 8
            width, height = struct.unpack_from('<HH', data, 8)
            assert width % 64 == 0 and height % 2 == 0
            table = struct.unpack_from('<I', data, 4)[0] + 1024
            count = struct.unpack_from('<I', data, table)[0]
            blocks = list(struct.iter_unpack('<II', data[table + 4:table + 4 + count * 8]))
            assert 0 < count <= 256 and len(blocks) == count
            assert sum((decoded for _, decoded in blocks)) == width * height
            assert table + 4 + count * 8 + sum((packed for packed, _ in blocks)) == len(data)
            rows.append({'pak': path.name, 'member': name, 'width': width, 'height': height, 'chunks': count, 'size': SIZES[index]})
    assert len(rows) == 65
    return {'atlas_count': 65, 'max_chunks': max((row['chunks'] for row in rows)), 'all_widths_multiple_of_64': True, 'all_heights_even': True, 'old_fonts_byte_identical_to_user_working_release': True, 'unchanged_old_font_coverage_limitations': infos, 'atlases': rows}

def main():
    assert not DEST.exists() and (not STAGE.exists()) and (not READBACK.exists())
    baseline, = OUTPUT.glob('*闇色の魔珠_v1.0.0_*.zip')
    assert file_sha(baseline) == BASELINE_SHA
    source_script = PREVIOUS / 'repair_black_screen_20261205/final_zip_readback_v1_1_1_notice_fix' / ROMFS_PREFIX / 'SCRIPT.PAK'
    assert file_sha(source_script) == SCRIPT_SHA
    assert source_script.read_bytes() == (PREVIOUS / 'scripts_ready/SCRIPT.PAK').read_bytes()
    progress('已核对用户可启动的v1.0.0原ZIP哈希；制作完整对照A，仅替换SCRIPT.PAK，保留旧6字体、PARAM和旧IPS。')
    STAGE.mkdir()
    inputs = {}
    payloads = []
    license_entries = []
    with zipfile.ZipFile(baseline) as archive:
        ips_names = [name for name in archive.namelist() if name.lower().endswith('.ips')]
        assert len(ips_names) == 1
        for item in archive.infolist():
            if item.is_dir():
                continue
            name = item.filename
            if name.startswith(ROMFS_PREFIX):
                destination_name = name
            elif name == ips_names[0]:
                assert Path(name).name == BUILD + '.ips'
                destination_name = IPS_NAME
            else:
                destination_name = '旧版字体许可/' + Path(name).name
                license_entries.append(destination_name)
            data = archive.read(name)
            inputs[destination_name] = {'source_member': name, 'size': len(data), 'sha256': sha(data)}
            destination = STAGE / destination_name
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination_name == ROMFS_PREFIX + 'SCRIPT.PAK':
                shutil.copyfile(source_script, destination)
            else:
                destination.write_bytes(data)
            if destination_name.startswith('atmosphere/'):
                payloads.append({'path': destination_name, 'size': destination.stat().st_size, 'sha256': file_sha(destination), 'source': 'v1.1.1_script' if destination_name.endswith('/SCRIPT.PAK') else 'v1.0.0_zip'})
    assert len(payloads) == 9
    changed = [row['path'] for row in payloads if row['sha256'] != inputs[row['path']]['sha256']]
    assert changed == [ROMFS_PREFIX + 'SCRIPT.PAK']
    original = (PREVIOUS / 'main.flat').read_bytes()
    known_ips = next((PREVIOUS / 'baseline/atmosphere/exefs_patches').rglob('*.ips')).read_bytes()
    ips = (STAGE / IPS_NAME).read_bytes()
    assert ips == known_ips
    native = apply_classic_ips(original, ips)
    sampler = json.loads((PREVIOUS / 'native_ready/sampler_proof.json').read_text('utf-8'))
    for hook in sampler['hooks']:
        site = hook['site']
        assert native[site:site + 4] == original[site:site + 4]
        for site in hook['padding']:
            assert native[site:site + 12] == original[site:site + 12]
    font_proof = inspect_old_fonts(STAGE / ROMFS_PREFIX)
    _, script_proof = verify_scripts(STAGE / ROMFS_PREFIX)
    proof = {'single_changed_runtime_file': changed[0], 'eight_other_runtime_files_identical_to_v1_0_0': True, 'old_ips_sha256': sha(ips), 'old_ips_patched_main_sha256': sha(native), 'two_sampler_hooks_and_six_padding_blocks_original': True, 'fonts': font_proof, 'script': script_proof, 'runtime_tested': False}
    write_json(TASK / 'diagnostic_A_source_proof.json', proof)
    readme = _ptp_config.value('text_data_4ca0404193')
    (STAGE / '先读我_对照A安装与结果说明.txt').write_text(readme, encoding='utf-8')
    (STAGE / '旧版字体许可/来源说明.txt').write_text(f'许可文件逐字节转存自用户确认可启动的v1.0.0补丁ZIP；本次未生产或替换新字体。\n原ZIP SHA-256：{BASELINE_SHA}\n', encoding='utf-8')
    write_json(STAGE / '静态对照证据.json', proof)
    manifest = {'game': '闇色の魔珠', 'purpose': 'diagnostic_A_old_fonts_old_ips_new_script_only', 'status': 'static_verified_runtime_pending', 'runtime_tested': False, 'title_id': TITLE, 'build_id': BUILD, 'baseline_zip': str(baseline), 'baseline_zip_sha256': BASELINE_SHA, 'new_script_sha256': SCRIPT_SHA, 'single_changed_runtime_file': changed[0], 'payloads': payloads, 'baseline_inputs': inputs, 'license_members': license_entries, 'font_coverage_complete': False, 'known_limitations': ['诊断包仍使用旧字体及其缺字', '未运行游戏，启动结果待用户测试']}
    write_json(STAGE / 'patch_manifest.json', manifest)
    files = sorted((path for path in STAGE.rglob('*') if path.is_file()))
    sums = ''.join((f'{file_sha(path)}  {path.relative_to(STAGE).as_posix()}\n' for path in files))
    (STAGE / 'SHA256SUMS.txt').write_text(sums, encoding='utf-8')
    progress('对照A源文件验证完成：9个运行时文件中仅SCRIPT.PAK变化，65张旧图集和旧IPS保持一致；开始打包并独立回读。')
    with zipfile.ZipFile(DEST, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted((path for path in STAGE.rglob('*') if path.is_file())):
            archive.write(path, path.relative_to(STAGE).as_posix())
    generic = load_module('generic_patch_zip_check', SKILL / 'scripts/verify_patch_zip.py')
    generic_result = generic.verify(str(DEST), 'patch_manifest.json', ['atmosphere/'])
    switch = load_module('switch_patch_zip_check', SKILL / 'scripts/verify_switch_patch_zip.py')
    switch_result = switch.verify(str(DEST), 'SHA256SUMS.txt', [''])
    READBACK.mkdir()
    with zipfile.ZipFile(DEST) as archive:
        assert not any((name.lower().endswith(('.xci', '.nsp', '.nca', '.exe', '.dll')) for name in archive.namelist()))
        for row in payloads:
            name = row['path']
            data = archive.read(name)
            assert sha(data) == row['sha256'] and len(data) == row['size']
            if name != changed[0]:
                assert sha(data) == inputs[name]['sha256']
            else:
                assert sha(data) == SCRIPT_SHA
            destination = READBACK / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(data)
    _, readback_script = verify_scripts(READBACK / ROMFS_PREFIX)
    assert readback_script == script_proof
    assert file_sha(baseline) == BASELINE_SHA
    record = {'path': str(DEST), 'bytes': DEST.stat().st_size, 'sha256': file_sha(DEST), 'runtime_tested': False, 'status': 'diagnostic_only_awaiting_user_boot_test', 'single_changed_runtime_file': changed[0], 'runtime_files': 9, 'generic_zip_verifier': generic_result, 'switch_zip_verifier': switch_result, 'script_readback': readback_script, 'baseline_preserved': True}
    write_json(TASK / 'diagnostic_A_release_record.json', record)
    checksum = OUTPUT / (DEST.name + '.sha256.txt')
    with checksum.open('x', encoding='utf-8') as target:
        target.write(f"{record['sha256']}  {DEST.name}\n")
    report_path = REPORT / '黑屏对照A_交付记录_20261206.md'
    with report_path.open('x', encoding='utf-8') as target:
        target.write(f"{_ptp_config.value('text_data_ab9adb937c')}{DEST}`\n\n大小：{record['bytes']:,} 字节\n\nSHA-256：`{record['sha256']}{_ptp_config.value('text_data_3df2d3e6c9')}{TASK / 'diagnostic_A_source_proof.json'}`\n\nZIP核验记录：`{TASK / 'diagnostic_A_release_record.json'}`\n")
    with (REPORT / '黑屏修复台账.md').open('a', encoding='utf-8') as target:
        target.write(f"\n- 2026-12-06：已生成完整单变量对照A，9文件中仅替换新SCRIPT.PAK，其余与用户可启动v1.0.0逐字节一致；尚待运行反馈。成品`{DEST}`，SHA-256`{record['sha256']}`。\n")
    progress(f"完整对照A已生成并完成最终ZIP独立回读；SHA-256={record['sha256']}。待用户启动测试，黑屏问题仍未宣告解决。")
    print(json.dumps(record, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
