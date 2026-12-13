from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path, PurePosixPath
ROOT = Path(_ptp_config.value('input_03acda1c4c'))
sys.path.insert(0, str(ROOT / '_tmp_digit_py' / 'Lib' / 'site-packages'))
from fontTools.ttLib import TTFont
GAME_DIR = Path(_ptp_config.value('input_09634be7fc'))
PACKAGE_DIR = Path(_ptp_config.value('input_09577ae69e'))
OLD_PACKAGE = PACKAGE_DIR / '[PC-JP]蒼天の彼方_原生简体中文补丁_v0.2.2.zip'
NEW_PACKAGE = PACKAGE_DIR / '[PC-JP]蒼天の彼方_原生简体中文补丁_v0.2.3.zip'
STAGING = ROOT / _ptp_config.value('input_48cb6dbf6c')
REPORT_DIR = ROOT / '解析报告'
REPORT_JSON = REPORT_DIR / '[PC-JP]蒼天の彼方_原生PC补丁验收_v0.2.3.json'
REPORT_MD = REPORT_DIR / '[PC-JP]蒼天の彼方_原生PC补丁验收_v0.2.3.md'
SOURCE_EXE = GAME_DIR / 'souten.exe.unpatched.bak'
SOURCE_EXE_SHA256 = 'cdb137ca46ae234f6c9c5db2fe2a49be395da90b63faf64da2528049b782a1c4'
PREVIOUS_EXE_SHA256 = '72bd9107eba64ed6f9398786f681b7b29efa9d1594eb17c9cea8d35d027ef2de'
FONT_FAMILY = 'Souten JP'
OLD_FONT_FAMILY = 'Souten CJK'
FONT_FILENAME = 'SoutenJP.ttf'
FONT_PATH = Path('fonts') / FONT_FILENAME
OLD_FONT_PATH = Path('fonts') / 'SoutenCJK.ttf'
SHIFT_JIS_CODEPAGE_BIT = 1 << 17
EXPECTED_PATCH_SLOTS = 10

def sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()

def sha256_file(path: Path) -> str:
    return sha256(path.read_bytes())

def parse_ips(payload: bytes) -> list[tuple[int, bytes]]:
    if not payload.startswith(b'PATCH'):
        raise ValueError('Invalid IPS header')
    cursor = 5
    records = []
    while True:
        if payload[cursor:cursor + 3] == b'EOF':
            cursor += 3
            break
        if cursor + 5 > len(payload):
            raise ValueError('Truncated IPS record')
        offset = int.from_bytes(payload[cursor:cursor + 3], 'big')
        size = int.from_bytes(payload[cursor + 3:cursor + 5], 'big')
        cursor += 5
        if not size or cursor + size > len(payload):
            raise ValueError('Invalid IPS record length')
        records.append((offset, payload[cursor:cursor + size]))
        cursor += size
    if cursor != len(payload) or len(records) != EXPECTED_PATCH_SLOTS:
        raise ValueError('Unexpected IPS trailer or record count')
    return records

def encode_ips(records: list[tuple[int, bytes]]) -> bytes:
    payload = bytearray(b'PATCH')
    for offset, data in records:
        if not 0 <= offset < 1 << 24 or not 0 < len(data) < 1 << 16:
            raise ValueError('IPS record is out of range')
        payload.extend(offset.to_bytes(3, 'big'))
        payload.extend(len(data).to_bytes(2, 'big'))
        payload.extend(data)
    payload.extend(b'EOF')
    return bytes(payload)

def apply_ips(original: bytes, records: list[tuple[int, bytes]]) -> bytes:
    patched = bytearray(original)
    for offset, data in records:
        if offset + len(data) > len(patched):
            raise ValueError('IPS record exceeds the executable')
        patched[offset:offset + len(data)] = data
    return bytes(patched)

def safe_extract_package() -> None:
    if STAGING.exists() or NEW_PACKAGE.exists() or REPORT_JSON.exists() or REPORT_MD.exists():
        raise FileExistsError('A v0.2.3 output already exists; inspect it before rebuilding')
    with zipfile.ZipFile(OLD_PACKAGE) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Seed package contains duplicate member names')
        for name in names:
            member = PurePosixPath(name)
            if member.is_absolute() or '..' in member.parts or '\\' in name:
                raise ValueError(f'Unsafe seed package path: {name!r}')
        bad_member = archive.testzip()
        if bad_member is not None:
            raise ValueError(f'Seed package CRC failure: {bad_member}')
        archive.extractall(STAGING)

def rewrite_font(staging: Path, manifest: dict) -> tuple[Path, int]:
    old_path = staging / OLD_FONT_PATH
    new_path = staging / FONT_PATH
    if not old_path.is_file() or new_path.exists():
        raise FileNotFoundError('Expected v0.2.2 font is missing or v0.2.3 font already exists')
    font = TTFont(old_path, lazy=False)
    if 'OS/2' not in font:
        raise ValueError('Derived font is missing its OS/2 table')
    original_cmap = font.getBestCmap()
    font['OS/2'].ulCodePageRange1 |= SHIFT_JIS_CODEPAGE_BIT
    name_table = font['name']
    names = {1: FONT_FAMILY, 4: FONT_FAMILY, 6: 'SoutenJP', 16: FONT_FAMILY}
    existing_records = list(name_table.names)
    for record in existing_records:
        if record.nameID in names:
            name_table.setName(names[record.nameID], record.nameID, record.platformID, record.platEncID, record.langID)
    for name_id, value in names.items():
        name_table.setName(value, name_id, 3, 1, 1033)
        name_table.setName(value, name_id, 1, 0, 0)
    if 17 in {record.nameID for record in name_table.names}:
        name_table.setName('Regular', 17, 3, 1, 1033)
        name_table.setName('Regular', 17, 1, 0, 0)
    font.flavor = None
    font.recalcTimestamp = False
    font.save(new_path)
    font.close()
    check = TTFont(new_path, lazy=False)
    if not check['OS/2'].ulCodePageRange1 & SHIFT_JIS_CODEPAGE_BIT:
        raise ValueError('Generated font does not advertise Japanese Shift-JIS support')
    if check['name'].getDebugName(1) != FONT_FAMILY:
        raise ValueError('Generated font has the wrong family name')
    if check.getBestCmap() != original_cmap:
        raise ValueError('Generated font changed glyph mappings while updating metadata')
    pua_start, pua_end = (int(value[2:], 16) for value in manifest['pua_range'])
    pua_count = sum((pua_start <= codepoint <= pua_end for codepoint in original_cmap))
    if pua_count != manifest['pua_character_count']:
        raise ValueError('Generated font does not preserve the manifest PUA alias range')
    check.close()
    resolved_staging = staging.resolve()
    resolved_old_path = old_path.resolve()
    if resolved_old_path.parent != resolved_staging / 'fonts':
        raise ValueError('Refusing to remove a font outside the isolated package stage')
    old_path.unlink()
    return (new_path, new_path.stat().st_size)

def update_installer(path: Path, font_hash: str, patched_exe_hash: str) -> None:
    text = path.read_text(encoding='utf-8-sig')
    replacements = {'fonts\\SoutenCJK.ttf': 'fonts\\SoutenJP.ttf', "$fontFamily = 'Souten CJK'": "$fontFamily = 'Souten JP'", "$expectedPatchedHash = '" + PREVIOUS_EXE_SHA256 + "'": "$expectedPatchedHash = '" + patched_exe_hash + "'", "$expectedFontHash = '23106246f633047c9b57beb63568bba54e6407a5694ffd89c66f618d58858d0f'": "$expectedFontHash = '" + font_hash + "'", "'SoutenCJK_' + $expectedFontHash": "'SoutenJP_' + $expectedFontHash", '[DllImport("gdi32.dll", CharSet = CharSet.Unicode)] public static extern IntPtr CreateFontW(int h, int w, int e, int o, int weight, uint italic, uint underline, uint strikeout, uint charset, uint outPrecision, uint clipPrecision, uint quality, uint pitchAndFamily, string face);': '[DllImport("gdi32.dll", EntryPoint = "CreateFontA", CharSet = CharSet.Ansi, SetLastError = true)] public static extern IntPtr CreateFontA(int h, int w, int e, int o, int weight, uint italic, uint underline, uint strikeout, uint charset, uint outPrecision, uint clipPrecision, uint quality, uint pitchAndFamily, string face);', '[SoutenFontBroadcast]::CreateFontW(-24, 0, 0, 0, 400, 0, 0, 0, 1, 0, 0, 0, 0, $fontFamily)': '[SoutenFontBroadcast]::CreateFontA(-24, 0, 0, 0, 700, 0, 0, 0, 128, 0, 0, 0, 1, $fontFamily)', 'GDI did not resolve CreateFontW to the required private family.': 'GDI did not resolve the game Shift-JIS font request to the required private family.', 'if ($currentExeHash -eq $expectedSourceHash) {': 'if ($currentExeHash -eq $expectedSourceHash -or $currentExeHash -eq $expectedPreviousPatchedHash) {', '    } else {\n        Copy-Item -LiteralPath $exePath -Destination $backupPath\n    }': "    } elseif ($currentExeHash -eq $expectedSourceHash) {\n        Copy-Item -LiteralPath $exePath -Destination $backupPath\n    } else {\n        throw 'The prior patched executable has no verified original backup.'\n    }"}
    for old, new in replacements.items():
        if old not in text:
            raise ValueError(f'Installer template did not contain expected text: {old[:80]!r}')
        text = text.replace(old, new, 1)
    source_hash_line = "$expectedSourceHash = '" + SOURCE_EXE_SHA256 + "'\n"
    if source_hash_line not in text:
        raise ValueError('Installer does not identify the supported original executable')
    text = text.replace(source_hash_line, source_hash_line + "$expectedPreviousPatchedHash = '" + PREVIOUS_EXE_SHA256 + "'\n", 1)
    path.write_text(text, encoding='utf-8-sig', newline='\r\n')

def update_package(staging: Path) -> dict:
    manifest_path = staging / 'patch_manifest.json'
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if manifest.get('patch_version') != '0.2.2':
        raise ValueError('Seed package is not the validated v0.2.2 build')
    if manifest.get('runtime_tested') is not False:
        raise ValueError('Unexpected seed runtime test status')
    font_path, font_bytes = rewrite_font(staging, manifest)
    old_ips = parse_ips((staging / 'souten_font_names.ips').read_bytes())
    new_records = []
    old_family_bytes = OLD_FONT_FAMILY.encode('ascii') + b'\x00'
    new_family_bytes = FONT_FAMILY.encode('ascii') + b'\x00'
    for offset, data in old_ips:
        if not data.startswith(old_family_bytes):
            raise ValueError(f'Unexpected v0.2.2 font name at IPS offset 0x{offset:X}')
        new_records.append((offset, new_family_bytes.ljust(len(data), b'\x00')))
    new_ips = encode_ips(new_records)
    (staging / 'souten_font_names.ips').write_bytes(new_ips)
    source_exe = SOURCE_EXE.read_bytes()
    if sha256(source_exe) != SOURCE_EXE_SHA256:
        raise ValueError('Original executable backup does not match the supported build')
    patched_exe_hash = sha256(apply_ips(source_exe, new_records))
    installer_path = staging / 'install_souten_direct_font_patch.ps1'
    font_hash = sha256_file(font_path)
    update_installer(installer_path, font_hash, patched_exe_hash)
    readme_path = next(staging.glob('README_*.txt'))
    readme = readme_path.read_text(encoding='utf-8-sig')
    if 'v0.2.2' not in readme or OLD_FONT_FAMILY not in readme or 'SoutenCJK.ttf' not in readme:
        raise ValueError('Seed README does not match the expected v0.2.2 package')
    readme = readme.replace('v0.2.2', 'v0.2.3')
    readme = readme.replace(OLD_FONT_FAMILY, FONT_FAMILY)
    readme = readme.replace('SoutenCJK.ttf', FONT_FILENAME)
    readme += '\nGDI 日文字集验证：字库声明 Shift-JIS 代码页，确保 SHIFTJIS_CHARSET (128) 选择本字库而非 MS Gothic。\n'
    readme_path.write_text(readme, encoding='utf-8-sig', newline='\r\n')
    manifest['patch_version'] = '0.2.3'
    manifest['font_family_in_game'] = FONT_FAMILY
    manifest['gdi_charset_support'] = {'charset': 'SHIFTJIS_CHARSET', 'charset_value': 128, 'os2_code_page_range1_bit': 17}
    manifest['font_file'] = FONT_PATH.as_posix()
    manifest['font_bytes'] = font_bytes
    manifest['patched_executable_sha256'] = patched_exe_hash
    manifest['direct_font_name_patch_policy'] = f'replace {EXPECTED_PATCH_SLOTS} fixed souten.exe font-family slots with {FONT_FAMILY}; no runtime hook'
    manifest['font_runtime_selection_probe'] = {'api': 'CreateFontA', 'charset_value': 128, 'before_fix_selected_face': 'MS Gothic', 'after_fix_selected_face': FONT_FAMILY, 'test_scope': 'external GDI probe; game runtime remains untested'}
    hashes = manifest['patched_file_hashes']
    hashes.pop(OLD_FONT_PATH.as_posix())
    hashes[FONT_PATH.as_posix()] = font_hash
    hashes['souten_font_names.ips'] = sha256_file(staging / 'souten_font_names.ips')
    hashes['install_souten_direct_font_patch.ps1'] = sha256_file(installer_path)
    hashes[readme_path.relative_to(staging).as_posix()] = sha256_file(readme_path)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return manifest

def verify_and_package(staging: Path, manifest: dict) -> str:
    expected_files = set(manifest['patched_file_hashes'])
    actual_files = {path.relative_to(staging).as_posix() for path in staging.rglob('*') if path.is_file() and path.name != 'patch_manifest.json'}
    if expected_files != actual_files:
        raise ValueError(f'Package payload mismatch: missing={expected_files - actual_files}, extra={actual_files - expected_files}')
    for relative, expected_hash in manifest['patched_file_hashes'].items():
        if sha256_file(staging / relative) != expected_hash:
            raise ValueError(f'Payload hash mismatch: {relative}')
    with zipfile.ZipFile(NEW_PACKAGE, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as package:
        for path in sorted(staging.rglob('*')):
            if path.is_file():
                package.write(path, path.relative_to(staging).as_posix())
    with zipfile.ZipFile(NEW_PACKAGE) as package:
        if package.testzip() is not None:
            raise ValueError('Generated package CRC validation failed')
        names = package.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Generated package contains duplicate names')
        packaged_manifest = json.loads(package.read('patch_manifest.json').decode('utf-8'))
        for relative, expected_hash in packaged_manifest['patched_file_hashes'].items():
            if sha256(package.read(relative)) != expected_hash:
                raise ValueError(f'Packaged payload hash mismatch: {relative}')
        if any((name.lower().endswith(('.exe', '.dll')) for name in names)):
            raise ValueError('Patch package unexpectedly contains an executable or DLL')
    return sha256_file(NEW_PACKAGE)

def write_reports(manifest: dict, package_hash: str) -> None:
    REPORT_JSON.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    REPORT_MD.write_text('\n'.join(['# [PC-JP] 蒼天の彼方 原生 PC 补丁 v0.2.3 字体选择修复', '', f'- 成品 ZIP：`{NEW_PACKAGE}`', f'- ZIP SHA-256：`{package_hash}`', f"- EXE 字体名补丁 SHA-256：`{manifest['patched_executable_sha256']}`", f"- 字库：`{FONT_FILENAME}`，家族名 `{FONT_FAMILY}`，源自 GitHub {manifest['font_source_family']} Regular", '- 根因：游戏调用 `CreateFontA` 时指定 `SHIFTJIS_CHARSET`（128）；旧字库缺少 OS/2 日文代码页声明，GDI 实际选为 `MS Gothic`。', '- 修复：派生字库设置 OS/2 `ulCodePageRange1` bit 17，并用新的私有家族名避免旧字体缓存冲突。', '- 验证：复现旧家族回退 `MS Gothic`；修复后同参数 GDI 探针选中 `Souten JP`；PUA 映射和包内载荷 SHA-256/CRC 回读通过。', '- `runtime_tested: false`；未启动游戏，最终游戏画面仍待用户实测。']) + '\n', encoding='utf-8')

def main() -> None:
    safe_extract_package()
    manifest = update_package(STAGING)
    package_hash = verify_and_package(STAGING, manifest)
    write_reports(manifest, package_hash)
    print(json.dumps({'package': str(NEW_PACKAGE), 'sha256': package_hash, 'font': str(STAGING / FONT_PATH)}, ensure_ascii=False))
if __name__ == '__main__':
    main()
