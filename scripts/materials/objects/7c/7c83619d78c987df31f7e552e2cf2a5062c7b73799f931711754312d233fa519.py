from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import json
import sys
import zipfile
from pathlib import Path
SKILL_SCRIPTS = Path(_ptp_config.value('input_6ae92092ba'))
sys.path.insert(0, str(SKILL_SCRIPTS))
import verify_switch_patch_zip
WORK = Path(_ptp_config.value('input_2b92f0f0be'))
OUTPUT_DIR = Path(_ptp_config.value('input_145b0d907f'))
SOURCE_ZIP = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.0_简体中文补丁_霞鹜文楷_20261122.zip'
OUTPUT_ZIP = OUTPUT_DIR / '[NS-JP]Sullyland Nursery Rhyme_v1.0.1_简体中文补丁_霞鹜文楷_20261204.zip'
OUTPUT_CPK = WORK / 'build' / 'SYSTEM.cpk'
FONTS_DIR = Path(_ptp_config.value('input_662aef0409'))
PATCH_ROOT = 'atmosphere/contents/01005E5023A0A000/'
SYSTEM_MEMBER = PATCH_ROOT + 'romfs/CONTENTS/SYSTEM.cpk'
STORY_MEMBER = PATCH_ROOT + 'romfs/CONTENTS/STORY.cpk'
NEW_LICENSES = {'licenses/Source_Han_Sans_OFL-1.1.txt': FONTS_DIR / 'Source-Han-Sans-2.005R' / 'LICENSE.txt', 'licenses/ChillRoundF_OFL-1.1.txt': FONTS_DIR / 'CandidateFonts' / 'ChillRoundF_v3.200' / 'LICENSE.txt', 'licenses/LXGW_975HeiSC_OFL-1.1.txt': FONTS_DIR / 'CandidateFonts' / 'LXGW975HeiSC_26.06.20' / 'OFL.txt'}

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def build_sources_doc(font_audit: dict, coverage: dict) -> bytes:
    lines = _ptp_config.value('lines_854e6725ef')
    for filename, item in font_audit['fonts'].items():
        lines.append(f"- {filename}: {item['required_han_masks']} 个汉字字形；最终映射 {item['output_codepoints']} 个码位；SHA-256 {item['output_sha256']}")
    lines.extend(['', '审计范围计数：', *[f"- {scope}: {data['occurrences']} 处文字、{data['unique_characters']} 个不同字符" for scope, data in coverage['scope_counts'].items()], '', '译文包附带该字体软件的授权文本；未将 OTF/TTF 源字体文件打包。', '原汉化文本授权文件 LICENSE 保持原样。', ''])
    return '\n'.join(lines).encode('utf-8')

def build_readme() -> bytes:
    text = _ptp_config.value('text_data_710bd15d54')
    return text.encode('utf-8')

def extract_verify_cpk(system_data: bytes, expected: dict[str, Path]) -> dict:
    from _lib.cri_cpk_reader import CPK
    readback_path = WORK / 'build' / 'readback_SYSTEM.cpk'
    readback_path.write_bytes(system_data)
    outdir = WORK / 'build' / 'readback_SYSTEM'
    cpk = CPK(str(readback_path))
    try:
        selected = {row['name']: row for row in cpk.entries if row['name'] in expected}
        if set(selected) != set(expected):
            raise AssertionError(f'Missing modified CPK members: {set(expected) - set(selected)}')
        checks = {}
        for name, path in expected.items():
            data = cpk.raw(selected[name])
            if data != path.read_bytes():
                raise AssertionError(f'Packaged CPK member mismatch: {name}')
            checks[name] = {'bytes': len(data), 'sha256': sha256_bytes(data)}
        extracted_count = cpk.extract(str(outdir), lambda name: name in expected)
    finally:
        cpk.f.close()
    if extracted_count != len(expected):
        raise AssertionError(f'Expected {len(expected)} extracted files, got {extracted_count}')
    return {'checked_members': checks, 'extracted_members': extracted_count, 'cpk_path': str(readback_path)}

def main() -> None:
    if OUTPUT_ZIP.exists():
        raise FileExistsError(f'Refusing to overwrite release: {OUTPUT_ZIP}')
    if not SOURCE_ZIP.is_file() or not OUTPUT_CPK.is_file():
        raise FileNotFoundError('Source patch ZIP or rebuilt SYSTEM.cpk is missing')
    font_audit = json.loads((WORK / 'font_build_audit.json').read_text(encoding='utf-8'))
    coverage = json.loads((WORK / 'font_coverage_audit.json').read_text(encoding='utf-8'))
    layout_repairs = json.loads((WORK / 'ui_layout_repairs.json').read_text(encoding='utf-8'))
    if any((item['missing_from_current_ffu_map'] for item in coverage['fonts'].values())):
        raise AssertionError('A visible character is absent from a final font mapping')
    if len(layout_repairs) != 5:
        raise AssertionError(f'Expected 5 UI repairs, got {len(layout_repairs)}')
    for name, path in NEW_LICENSES.items():
        if not path.is_file():
            raise FileNotFoundError(path)
    payload_members: dict[str, bytes] = {}
    with zipfile.ZipFile(SOURCE_ZIP, 'r') as source:
        if source.testzip() is not None:
            raise AssertionError('Source ZIP CRC check failed')
        infos = source.infolist()
        names = [info.filename for info in infos]
        if len(names) != len(set(names)):
            raise AssertionError('Source patch has duplicate ZIP member names')
        source_payloads = {name: source.read(name) for name in names if not name.endswith('/')}
        story = source_payloads[STORY_MEMBER]
        ips_members = [name for name in names if name.endswith('.ips')]
        if len(ips_members) != 1:
            raise AssertionError(f'Expected one IPS member, found {len(ips_members)}')
        if len(source_payloads[SYSTEM_MEMBER]) != OUTPUT_CPK.stat().st_size:
            pass
        expected_cpk_members = {'WINDOW/FONT/advfont.ffu': WORK / 'build' / 'patched_system' / 'WINDOW' / 'FONT' / 'advfont.ffu', 'WINDOW/FONT/advfont2.ffu': WORK / 'build' / 'patched_system' / 'WINDOW' / 'FONT' / 'advfont2.ffu', 'WINDOW/FONT/sysfont.ffu': WORK / 'build' / 'patched_system' / 'WINDOW' / 'FONT' / 'sysfont.ffu', 'DATABASE/strSystem.gstr': WORK / 'unpacked' / 'patched_system' / 'DATABASE' / 'strSystem.gstr', 'DATABASE/strOption.gstr': WORK / 'unpacked' / 'patched_system' / 'DATABASE' / 'strOption.gstr'}
        cpk_readback = extract_verify_cpk(OUTPUT_CPK.read_bytes(), expected_cpk_members)
        payload_members.update({name: source_payloads[name] for name in names if not name.endswith('/') and name != SYSTEM_MEMBER})
        payload_members[SYSTEM_MEMBER] = OUTPUT_CPK.read_bytes()
        sums = ''.join((f'{sha256_bytes(data)}  {name}\n' for name, data in sorted(payload_members.items()) if name.startswith('atmosphere/'))).encode('utf-8')
        payload_members['SHA256SUMS.txt'] = sums
        payload_members['README_简体中文.txt'] = build_readme()
        payload_members['FONT_SOURCES_AND_LICENSES.txt'] = build_sources_doc(font_audit, coverage)
        payload_members['FONT_BUILD_AUDIT.json'] = json.dumps({'fonts': font_audit['fonts'], 'coverage': coverage['fonts'], 'coverage_scopes': coverage['scope_counts'], 'layout_repairs': layout_repairs, 'system_cpk_readback': cpk_readback, 'runtime_tested': False}, ensure_ascii=False, indent=2).encode('utf-8')
        for member, path in NEW_LICENSES.items():
            payload_members[member] = path.read_bytes()
        with zipfile.ZipFile(OUTPUT_ZIP, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as target:
            for info in infos:
                if info.filename.endswith('/'):
                    target.writestr(info, b'')
                else:
                    data = payload_members.pop(info.filename)
                    target.writestr(info, data)
            for name, data in sorted(payload_members.items()):
                target.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(OUTPUT_ZIP, 'r') as final:
        if final.testzip() is not None:
            raise AssertionError('Final ZIP CRC check failed')
        if len(final.namelist()) != len(set(final.namelist())):
            raise AssertionError('Final ZIP has duplicate members')
        if final.read(STORY_MEMBER) != story:
            raise AssertionError('STORY.cpk changed')
        for name in ips_members + ['LICENSE', '霞鹜文楷_OFL.txt']:
            if name in source_payloads and final.read(name) != source_payloads[name]:
                raise AssertionError(f'Unchanged source payload differs: {name}')
    result = verify_switch_patch_zip.verify(OUTPUT_ZIP, 'SHA256SUMS.txt', ['atmosphere/'])
    result.update({'output': str(OUTPUT_ZIP), 'bytes': OUTPUT_ZIP.stat().st_size, 'sha256': sha256_file(OUTPUT_ZIP), 'system_cpk_sha256': sha256_file(OUTPUT_CPK), 'story_cpk_sha256': sha256_bytes(story), 'cpk_readback': cpk_readback, 'runtime_tested': False})
    report_path = WORK / 'release_package_audit.json'
    report_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
