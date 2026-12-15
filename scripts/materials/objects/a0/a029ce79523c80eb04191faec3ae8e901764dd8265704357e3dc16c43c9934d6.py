"""Stage and verify the Grimm DC PC native patch package."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import struct
import zipfile
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
REPORT = ROOT / '解析报告/GrimmDC_PC_汉化_20261206'
OUT = Path(_ptp_config.value('input_abc006ca3c'))
GAME = Path(json.loads((REPORT / 'intake.json').read_text(encoding='utf8'))['game_directory'])
FONT_OUT = WORK / 'patch-payload/fonts/GrimmDC-SourceHanSansSC-Regular.otf'
FONT_SOURCE_DIR = ROOT / 'resources/fonts/GrimmDC_PC_candidates_20261206/source-han-sans'
FONT_LICENSE = FONT_SOURCE_DIR / 'LICENSE.txt'
FONT_PROVENANCE = json.loads((REPORT / 'font-candidates-provenance.json').read_text(encoding='utf8'))[0]
EXEC_TRANSLATED = WORK / 'patch-payload/main_script/translated-full-exec.dat'
EXEC_BUILD = json.loads((REPORT / 'translated-full-exec-build.json').read_text(encoding='utf8'))
FONT_AUDIT = json.loads((REPORT / 'full-patch-font-verification.json').read_text(encoding='utf8'))
CELL_AUDIT = json.loads((REPORT / 'actual-font-cell-bounds.json').read_text(encoding='utf8'))
EXPECTED_ORIGINALS = {'grimmDC.exe': 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25', 'system/exec.dat': '88bece26fc65a5cd56426263e83212a3a89a9e7239b50a4457ed1eb4a36f54eb', 'malie.ini': '144a5cb85a16dcacc9a7f9c9fde3cc965dd14edf74980b5d0f133eafd324cf31'}

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def align(value, amount):
    return value + amount - 1 & ~(amount - 1)

def rva_to_file(raw, rva):
    pe = struct.unpack_from('<I', raw, 60)[0]
    sections = struct.unpack_from('<H', raw, pe + 6)[0]
    opt_size = struct.unpack_from('<H', raw, pe + 20)[0]
    section_table = pe + 24 + opt_size
    for i in range(sections):
        off = section_table + i * 40
        vs, va, rs, rp = struct.unpack_from('<4I', raw, off + 8)
        if va <= rva < va + max(vs, rs):
            delta = rva - va
            if delta >= rs:
                raise ValueError(f'RVA {rva:#x} lies in an unbacked section tail')
            return rp + delta
    raise ValueError(f'No section backs RVA {rva:#x}')

def pe_directory_root(raw):
    pe = struct.unpack_from('<I', raw, 60)[0]
    opt = pe + 24
    magic = struct.unpack_from('<H', raw, opt)[0]
    directory_base = opt + (96 if magic == 267 else 112)
    resource_rva, resource_size = struct.unpack_from('<II', raw, directory_base + 16)
    root = rva_to_file(raw, resource_rva)
    return (root, resource_rva, resource_size)

def resource_name(raw, root, encoded):
    if not encoded & 2147483648:
        return (encoded, None)
    rel = encoded & 2147483647
    file_off = root + rel
    size = struct.unpack_from('<H', raw, file_off)[0]
    value = raw[file_off + 2:file_off + 2 + 2 * size].decode('utf-16le')
    return (value, {'relative_offset': rel, 'file_offset': file_off, 'length': size, 'string_file_offset': file_off + 2})

def resource_entries(raw, root, rel):
    directory = root + rel
    named, numeric = struct.unpack_from('<HH', raw, directory + 12)
    entries = []
    for i in range(named + numeric):
        name, value = struct.unpack_from('<II', raw, directory + 16 + 8 * i)
        key, name_info = resource_name(raw, root, name)
        entries.append({'key': key, 'name_info': name_info, 'is_directory': bool(value & 2147483648), 'child_rel': value & 2147483647, 'entry_file_offset': directory + 16 + 8 * i})
    return entries

def find_exec_resource(raw, wanted_name='EXEC'):
    root, rva, size = pe_directory_root(raw)
    matches = []
    for type_row in resource_entries(raw, root, 0):
        if type_row['key'] != 'EXEC' or not type_row['is_directory']:
            continue
        for name_row in resource_entries(raw, root, type_row['child_rel']):
            if name_row['key'] != wanted_name or not name_row['is_directory']:
                continue
            for language_row in resource_entries(raw, root, name_row['child_rel']):
                if language_row['is_directory']:
                    continue
                record_off = root + language_row['child_rel']
                data_rva, data_size, codepage, reserved = struct.unpack_from('<4I', raw, record_off)
                matches.append({'type': 'EXEC', 'name': wanted_name, 'language': language_row['key'], 'data_rva': data_rva, 'size': data_size, 'codepage': codepage, 'resource_name_info': name_row['name_info'], 'resource_directory_rva': rva, 'resource_directory_size': size})
    return matches

def patch_executable(raw):
    found = find_exec_resource(raw, 'EXEC')
    assert len(found) == 1, found
    target = found[0]['resource_name_info']['string_file_offset'] + 3 * 2
    assert raw[target:target + 2] == b'C\x00', (target, raw[target:target + 2])
    patched = bytearray(raw)
    patched[target] = ord('0')
    patched = bytes(patched)
    assert not find_exec_resource(patched, 'EXEC')
    renamed = find_exec_resource(patched, 'EXE0')
    assert len(renamed) == 1 and renamed[0]['data_rva'] == found[0]['data_rva']
    diff = [i for i, (a, b) in enumerate(zip(raw, patched)) if a != b]
    assert diff == [target], diff
    return (patched, {'path': 'grimmDC.exe', 'resource': 'EXEC/EXEC/0', 'replacement_resource': 'EXEC/EXE0/0', 'file_offset': target, 'before': raw[target:target + 2].hex(), 'after': patched[target:target + 2].hex(), 'changed_byte_count': len(diff), 'source_sha256': sha(raw), 'patched_sha256': sha(patched)})

def patched_ini_bytes():
    raw = (GAME / 'malie.ini').read_bytes()
    assert sha(raw) == EXPECTED_ORIGINALS['malie.ini'], sha(raw)
    text = raw.decode('cp932')
    updates = {('SYSTEM', 'TITLE'): "绝对迷宫格林 ～七把钥匙与乐园少女～ Director's Cut版", ('SYSTEM', 'COMPANY'): '花梨娱乐', ('SYSTEM', 'BRAND'): '花梨娱乐', ('SYSTEM', 'SystemFont'): 'GrimmDC Source Han Sans SC', ('CONFIG', 'NAME01'): '亨利艾塔'}
    lines = text.splitlines()
    current = ''
    changed = {}
    for i, line in enumerate(lines):
        section = __import__('re').fullmatch('\\s*\\[([^\\]]+)\\]\\s*', line)
        if section:
            current = section.group(1).strip().upper()
            continue
        if current in {'SYSTEM', 'CONFIG'}:
            match = __import__('re').match('^\\s*([^=;]+?)\\s*=\\s*(.*)$', line)
            if not match:
                continue
            key = match.group(1).strip()
            lookup = (current, key)
            if lookup not in updates:
                continue
            value = updates[lookup]
            old_value = match.group(2)
            if lookup == ('CONFIG', 'NAME01') and old_value not in ('', 'ヘンリエッタ', '亨利艾塔'):
                value = old_value
            lines[i] = f'{key}={value}'
            changed[f'{current}.{key}'] = {'before': old_value, 'after': value, 'kept_user_name': bool(lookup == ('CONFIG', 'NAME01') and old_value not in ('', 'ヘンリエッタ', '亨利艾塔'))}
    assert len(changed) == 5, changed
    return (('\r\n'.join(lines) + '\r\n').encode('utf-16'), changed)

def readme_text():
    return f"# 《絶対迷宮グリム ～七つの鍵と楽園の乙女～ Director's Cut版》PC 简体中文补丁\n\n版本：2026-12-07  \n适用平台：Windows PC  \n源版主程序 SHA-256：`{EXPECTED_ORIGINALS['grimmDC.exe']}{_ptp_config.value('text_data_852d15b367')}{FONT_PROVENANCE['revision']}`。衍生字体文件名为 `GrimmDC-SourceHanSansSC-Regular.otf`，并随附 OFL 1.1 许可。\n"

def main():
    assert not OUT.exists(), f'release destination already exists: {OUT}'
    for rel, expected in EXPECTED_ORIGINALS.items():
        assert sha((GAME / rel).read_bytes()) == expected, rel
    assert sha(EXEC_TRANSLATED.read_bytes()) == EXEC_BUILD['output_sha256']
    assert FONT_AUDIT['cmap_missing'] == [] and FONT_AUDIT['gdi_missing'] == []
    assert CELL_AUDIT['all_ink_within_native_cell'] and CELL_AUDIT['out_of_cell_count'] == 0
    assert FONT_LICENSE.is_file()
    source_exe = (GAME / 'grimmDC.exe').read_bytes()
    patched_exe, exe_edit = patch_executable(source_exe)
    ini_bytes, ini_changes = patched_ini_bytes()
    stage = WORK / 'release-stage'
    if stage.exists():
        raise FileExistsError(stage)
    payload = stage / 'payload'
    (payload / 'system').mkdir(parents=True)
    (payload / 'fonts').mkdir(parents=True)
    (payload / 'grimmDC.exe').write_bytes(patched_exe)
    (payload / 'system/exec.dat').write_bytes(EXEC_TRANSLATED.read_bytes())
    shutil.copy2(FONT_OUT, payload / 'fonts/GrimmDC-SourceHanSansSC-Regular.otf')
    shutil.copy2(FONT_LICENSE, payload / 'fonts/OFL-1.1.txt')
    shutil.copy2(WORK / 'Install_GrimmDC_PC.ps1', stage / 'Install_GrimmDC_PC.ps1')
    shutil.copy2(WORK / 'Restore_GrimmDC_PC.ps1', stage / 'Restore_GrimmDC_PC.ps1')
    readme = readme_text().replace('<GAME_DIRECTORY>', str(GAME).replace("'", "''"))
    (stage / 'README.md').write_text(readme, encoding='utf8')
    (stage / 'payload/malie.ini.patch.json').write_text(json.dumps({'encoding': 'UTF-16LE BOM', 'changed_values': ini_changes}, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    shutil.copy2(REPORT / 'GrimmDC_PC_字体提白对比_v3.png', stage / 'font-preview-approved.png')
    payload_files = [p for p in sorted(stage.rglob('*')) if p.is_file()]
    payload_hashes = {p.relative_to(stage).as_posix(): sha(p.read_bytes()) for p in payload_files}
    manifest = {'files': [{'path': name, 'sha256': digest, 'size': (stage / name).stat().st_size} for name, digest in sorted(payload_hashes.items())], 'game': "[PC-JP]絶対迷宮グリム ～七つの鍵と楽園の乙女～ Director's Cut版", 'platform': 'PC / Windows', 'release_date': '2026-12-07', 'runtime_tested': False, 'game_launched': False, 'font_preview_approved': True, 'original_files': {rel: {'sha256': expected, 'bytes': (GAME / rel).stat().st_size} for rel, expected in EXPECTED_ORIGINALS.items()}, 'executable_resource_edit': exe_edit, 'ini_changes': ini_changes, 'translated_script': {'path': 'payload/system/exec.dat', 'source_embedded_exec_sha256': EXEC_BUILD['source_sha256'], 'sha256': EXEC_BUILD['output_sha256'], 'bytes': EXEC_BUILD['output_bytes'], 'messages': EXEC_BUILD['message_count'], 'vm_translations': EXEC_BUILD['vm_translation_count'], 'max_normal_frame_lines': EXEC_BUILD['layout']['normal_frame']['max_observed_lines'], 'flattened_text_verified': EXEC_BUILD['layout']['flattened_text_verified'], 'controls_and_name_macros_verified': EXEC_BUILD['layout']['controls_and_name_macros_verified']}, 'loader_path_evidence': {'internal_resource': 'EXEC/EXEC/0', 'external_fallback': '.\\system\\exec.dat', 'caller_file_path_literal': '0x57cb20', 'caller_callsite': '0x4781be', 'resource_check': '0x40afd0 -> 0x528770', 'fallback_file_open': '0x40afd0 -> 0x5287a0', 'exe_resource_name_changed': 'EXEC -> EXE0', 'runtime_tested': False}, 'layout': {'normal_frame_px': [593, 85], 'normal_frame_max_lines': 4, 'normal_frame_max_observed_lines': EXEC_BUILD['layout']['normal_frame']['max_observed_lines'], 'normal_frame_max_observed_width_px': EXEC_BUILD['layout']['normal_frame']['max_observed_width'], 'full_screen_frame_px': [837, 509], 'soft_breaks': EXEC_BUILD['layout']['soft_breaks'], 'flattened_text_verified': EXEC_BUILD['layout']['flattened_text_verified']}, 'font': {'path': 'payload/fonts/GrimmDC-SourceHanSansSC-Regular.otf', 'sha256': FONT_AUDIT['sha256'], 'family': FONT_AUDIT['face_selected_by_GDI'], 'weight': FONT_AUDIT['weight'], 'characters_covered': FONT_AUDIT['required_characters'], 'missing_cmap': FONT_AUDIT['cmap_missing'], 'missing_gdi': FONT_AUDIT['gdi_missing'], 'actual_cell_audit_characters': CELL_AUDIT['tested_actual_characters'], 'out_of_cell_count': CELL_AUDIT['out_of_cell_count'], 'source': FONT_PROVENANCE['repository'], 'revision': FONT_PROVENANCE['revision'], 'license': FONT_PROVENANCE['license']}, 'installer_scratch_test': {'default_config_install_and_restore_passed': True, 'custom_ini_name_preserved': True, 'GetPrivateProfileStringW_reads_utf16_chinese_values': True, 'restored_exe_exec_ini_hashes_match_inputs': True, 'game_launched': False}, 'translation_provenance': 'Supplied SQLite rengong fields are recorded as unproofread machine translation candidates; direct contextual corrections are separately logged.', 'package_files_sha256': payload_hashes, 'known_limits': ['Game not launched; no runtime test.', 'External resource fallback is established from static code flow; runtime behavior under the protected launcher remains unverified.', 'Image-embedded text is not translated.']}
    (stage / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    all_files = [p for p in sorted(stage.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS.txt']
    sums = ''.join((f'{sha(p.read_bytes())}  {p.relative_to(stage).as_posix()}\n' for p in all_files))
    (stage / 'SHA256SUMS.txt').write_text(sums, encoding='ascii')
    OUT.mkdir(parents=True, exist_ok=False)
    archive = OUT / 'GrimmDC_PC_简体中文补丁_20261207.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for path in sorted(stage.rglob('*')):
            if path.is_file() and path.name != 'SHA256SUMS.txt':
                zf.write(path, path.relative_to(stage).as_posix())
    with zipfile.ZipFile(archive, 'r') as zf:
        assert zf.testzip() is None
        names = zf.namelist()
        assert len(names) == len(set(names))
        for rel, expected in payload_hashes.items():
            assert sha(zf.read(rel)) == expected, rel
        packaged_manifest = json.loads(zf.read('manifest.json').decode('utf8'))
        assert packaged_manifest['executable_resource_edit']['changed_byte_count'] == 1
        assert packaged_manifest['translated_script']['messages'] == 26086
    zip_hash = sha(archive.read_bytes())
    (OUT / 'SHA256SUMS.txt').write_text(f'{zip_hash}  {archive.name}\n', encoding='ascii')
    result = {'release_directory': str(OUT), 'zip': str(archive), 'zip_bytes': archive.stat().st_size, 'zip_sha256': zip_hash, 'exe_edit': exe_edit, 'translated_exec_sha256': EXEC_BUILD['output_sha256'], 'font_sha256': FONT_AUDIT['sha256'], 'files': len(names), 'runtime_tested': False, 'game_launched': False}
    (REPORT / 'pc-release-build.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
