"""Build a compact delta package for Flower & Snow v0.2.6."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_b40ecd8654')
VERSION_DIRS = ('repair_v0.2.0', 'repair_v0.2.1', 'repair_v0.2.2', 'repair_v0.2.3', 'repair_v0.2.4', 'repair_v0.2.5', 'repair_v0.2.6')
ARCHIVES = ('GAME_01.cpk', 'GAME_02.cpk', 'SYSTEM.cpk')
TITLE_ID = '01001B900C0E2000'
OUTPUT_DEFAULT = WORK / 'repair_v0.2.6' / 'incremental_v0.2.6_interactive_v2.zip'
CPK_MODULE = Path(_ptp_config.value('input_64628034c4'))
sys.path.insert(0, str(CPK_MODULE.parent))
from cpk import CPK

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def sha_file(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def edit_members():
    result = {'GAME_01.cpk': set(), 'GAME_02.cpk': set()}
    for version in VERSION_DIRS:
        edit_root = WORK / version / 'edits'
        if version == 'repair_v0.2.0':
            base_scripts = WORK / version / 'scripts'
            for path in base_scripts.rglob('*'):
                if path.is_file():
                    parts = path.relative_to(base_scripts).parts
                    archive, member = (parts[0] + '.cpk', '/'.join(parts[1:]))
                    assert archive in result, archive
                    result[archive].add(member)
            continue
        for path in edit_root.rglob('*'):
            if not path.is_file():
                continue
            parts = path.relative_to(edit_root).parts
            if parts[0] in result:
                archive, member = (parts[0], '/'.join(parts[1:]))
            elif version in ('repair_v0.2.3', 'repair_v0.2.4'):
                archive, member = ('GAME_02.cpk', '/'.join(parts))
            else:
                continue
            result[archive].add(member)
    result['GAME_02.cpk'].update({'SCRIPT/452', 'SCRIPT/454'})
    return result

def collect_payloads():
    changed = edit_members()
    changed['SYSTEM.cpk'] = {'window/font/advfont1.ffu', 'window/font/msgfont.ffu', 'window/font/sysfont.ffu'}
    original_root = WORK / 'resources' / 'CONTENTS'
    patched_root = WORK / 'repair_v0.2.6' / 'readback'
    payloads = {}
    counts = {}
    for name in ARCHIVES:
        original = CPK(str(original_root / name))
        patched = CPK(str(patched_root / name))
        try:
            original_entries = {entry['name']: entry for entry in original.entries}
            patched_entries = {entry['name']: entry for entry in patched.entries}
            for member in sorted(changed[name]):
                assert member in original_entries and member in patched_entries, (name, member)
                before = original.raw(original_entries[member])
                after = patched.raw(patched_entries[member])
                if before != after:
                    key = f'{name}/{member}'
                    payloads[key] = after
            counts[name] = len([key for key in payloads if key.startswith(name + '/')])
        finally:
            original.f.close()
            patched.f.close()
    assert counts == {'GAME_01.cpk': 187, 'GAME_02.cpk': 124, 'SYSTEM.cpk': 3}, counts
    return (payloads, counts)

def build(output):
    output = Path(output)
    assert not output.exists(), output
    verification = json.loads((WORK / 'repair_v0.2.6' / 'independent_verification.json').read_text(encoding='utf-8'))
    source_proof = json.loads((WORK / 'source_verification.json').read_text(encoding='utf-8'))
    source_sha256 = {name: source_proof['files'][f'CONTENTS/{name}']['sha256'] for name in ARCHIVES}
    output_sha256 = {name: verification['payloads'][f'atmosphere/contents/{TITLE_ID}/romfs/CONTENTS/{name}'] for name in ARCHIVES}
    with zipfile.ZipFile(verification['archive']) as full_patch:
        ips_candidates = [name for name in full_patch.namelist() if name.startswith('atmosphere/exefs_patches/Mouju_zh_026/') and name.endswith('.ips')]
        assert len(ips_candidates) == 1
        ips_path = ips_candidates[0]
        ips_data = full_patch.read(ips_path)
    payloads, counts = collect_payloads()
    manifest = {'title_id': TITLE_ID, 'version': verification['version'], 'base_game': {'region': 'JP', 'version': '1.0.0', 'title_version': 0}, 'source_sha256': source_sha256, 'output_sha256': output_sha256, 'changed_member_counts': counts, 'delta_members': {key: {'bytes': len(value), 'sha256': sha(value)} for key, value in payloads.items()}, 'ips_path': ips_path.removeprefix('atmosphere/'), 'ips_sha256': sha(ips_data), 'runtime_tested': False}
    output.parent.mkdir(parents=True, exist_ok=True)
    installer = ROOT / 'tools' / 'mouju_incremental_apply.py'
    launcher = ROOT / 'tools' / '安装Mouju增量补丁.bat'
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=9, allowZip64=True) as package:
        package.write(installer, 'apply_mouju_incremental.py')
        package.write(launcher, '安装.bat')
        package.write(CPK_MODULE, 'vendor/cpk.py')
        package.writestr('manifest.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        for relative, data in payloads.items():
            package.writestr('delta/' + relative, data)
        package.writestr('atmosphere/' + manifest['ips_path'], ips_data)
        package.write(ROOT / '_shared' / 'fonts' / 'OFL.txt', '霞鹜文楷_OFL.txt')
        package.writestr('Eden语言设置.ini.example', '[System]\nlanguage_index\\use_global=false\nlanguage_index\\default=false\nlanguage_index=0\n')
        package.writestr('安装说明.txt', f"猛獣使いと王子様 ～Flower ＆ Snow～ 简体中文增量补丁 v{verification['version']}\n\n此包只含相对于日文原版的改动数据，不含游戏本体。适用日文 Switch 版 1.0.0，标题 ID {TITLE_ID}{_ptp_config.value('text_data_800c7474c0')}{TITLE_ID}{_ptp_config.value('input_638d67c8cb')}{verification['version']}。\n\n模拟器路径示例：Eden/Yuzu/Suyu 通常为 %APPDATA%\\<模拟器>\\load\\{TITLE_ID}；\nRyujinx 通常为 %APPDATA%\\Ryujinx\\mods\\contents\\{TITLE_ID}{_ptp_config.value('text_data_876d419922')}")
    with zipfile.ZipFile(output) as package:
        assert package.testzip() is None
        for relative, proof in manifest['delta_members'].items():
            data = package.read('delta/' + relative)
            assert len(data) == proof['bytes'] and sha(data) == proof['sha256']
        assert sha(package.read('atmosphere/' + manifest['ips_path'])) == manifest['ips_sha256']
    print(json.dumps({'archive': str(output), 'archive_bytes': output.stat().st_size, 'archive_sha256': sha_file(output), 'raw_delta_bytes': sum((info['bytes'] for info in manifest['delta_members'].values())), 'changed_members': counts, 'source_sha256': source_sha256, 'output_sha256': output_sha256}, ensure_ascii=False, indent=2))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUTPUT_DEFAULT)
    args = parser.parse_args()
    build(args.output)
if __name__ == '__main__':
    main()
