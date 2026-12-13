"""Build the Clepsydra patch with a process-private MS Gothic font alias."""
from __future__ import annotations
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path, PurePosixPath
FONT_FILENAME = 'kure_ms_gothic.ttf'
LICENSE_FILENAME = 'licenses/LXGW-WenKai-OFL.txt'
README_FILENAME = 'README_简体中文.txt'
CHECKSUMS_FILENAME = 'SHA256SUMS.txt'
RENAMED_NAME_IDS = {1, 2, 3, 4, 5, 6, 8, 9, 16, 17, 21, 22}

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-package', type=Path, required=True)
    parser.add_argument('--source-font', type=Path, required=True)
    parser.add_argument('--font-license', type=Path, required=True)
    parser.add_argument('--hook', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--fonttools-path', type=Path, required=True)
    return parser.parse_args()

def rename_font(source: Path, output: Path, fonttools_path: Path, required_codepoints: set[int]) -> dict[str, object]:
    import sys
    sys.path.insert(0, str(fonttools_path))
    from fontTools.ttLib import TTFont
    font = TTFont(source)
    cmap = set().union(*(set(table.cmap) for table in font['cmap'].tables))
    missing = sorted(required_codepoints - cmap)
    if missing:
        raise ValueError(f"Source font lacks translated glyphs: {[f'U+{value:04X}' for value in missing[:20]]}")
    names = font['name']
    names.names = [record for record in names.names if record.nameID not in RENAMED_NAME_IDS]
    localized = _ptp_config.value('localized_acd7951fbf')
    for language_id, records in localized.items():
        for name_id, value in records.items():
            names.setName(value, name_id, 3, 1, language_id)
    output.parent.mkdir(parents=True, exist_ok=True)
    font.save(output)
    font.close()
    check = TTFont(output, lazy=True)
    check_names = {(record.nameID, record.langID, record.toUnicode()) for record in check['name'].names if record.nameID in (1, 3, 4, 6, 16, 21)}
    check.close()
    for language_id, family in ((1033, 'MS Gothic'), (1041, 'ＭＳ ゴシック'), (2052, 'ＭＳ ゴシック')):
        if (1, language_id, family) not in check_names or (16, language_id, family) not in check_names:
            raise ValueError(f'Font family alias did not round-trip for language {language_id:04X}')
    if any(('LXGW WenKai' in value or '霞鹜文楷' in value for _, _, value in check_names)):
        raise ValueError('Old family name remains in a renamed family or unique-name record')
    return {'family_names': ['MS Gothic', 'ＭＳ ゴシック'], 'glyph_count': len(cmap), 'required_translated_codepoints': len(required_codepoints), 'source_sha256': sha256_file(source), 'sha256': sha256_file(output), 'size': output.stat().st_size}

def read_translation_codepoints(members: dict[str, bytes]) -> set[int]:
    codepoints: set[int] = set()
    for line in members['clepsydra_zh_map.txt'].decode('ascii').splitlines():
        fields = line.split()
        if len(fields) == 2:
            codepoints.add(int(fields[1], 16))
    for line in members['clepsydra_zh_names.txt'].decode('ascii').splitlines():
        fields = line.split()
        if len(fields) == 2:
            codepoints.update((int(value, 16) for value in fields[1].split(',')))
    return codepoints

def build_readme(font_info: dict[str, object], version: str) -> str:
    return f"クレプシドラ～光と影の十字架～（硬盘版）简体中文原生覆盖补丁 v{version}{_ptp_config.value('text_data_3038fbc5e4')}{font_info['sha256']}{_ptp_config.value('text_data_d92f8897c8')}"

def build(arguments: argparse.Namespace) -> dict[str, object]:
    for path in (arguments.base_package, arguments.source_font, arguments.font_license, arguments.hook):
        if not path.is_file():
            raise FileNotFoundError(path)
    if arguments.output.exists():
        raise FileExistsError(f'Refusing to overwrite existing package: {arguments.output}')
    stage = arguments.output.with_suffix('.stage')
    if stage.exists():
        raise FileExistsError(f'Refusing to overwrite existing staging directory: {stage}')
    with zipfile.ZipFile(arguments.base_package) as archive:
        if archive.testzip() is not None:
            raise ValueError('Base package ZIP CRC check failed')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Base package contains duplicate member paths')
        if any((PurePosixPath(name).is_absolute() or '..' in PurePosixPath(name).parts for name in names)):
            raise ValueError('Base package contains an unsafe member path')
        members = {name: archive.read(name) for name in names}
    manifest = json.loads(members['manifest.json'].decode('utf-8-sig'))
    if sha256_bytes(members['scenario']) != manifest['translated_scenario_sha256']:
        raise ValueError('Base package scenario does not match its manifest')
    if sha256_bytes(members['version.dll']) != manifest['hook_sha256']:
        raise ValueError('Base package hook does not match its manifest')
    required_codepoints = read_translation_codepoints(members)
    stage.mkdir(parents=True)
    for name, data in members.items():
        if name in {'manifest.json', README_FILENAME, CHECKSUMS_FILENAME, 'version.dll'}:
            continue
        destination = stage.joinpath(*PurePosixPath(name).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
    shutil.copyfile(arguments.hook, stage / 'version.dll')
    font_info = rename_font(arguments.source_font, stage / FONT_FILENAME, arguments.fonttools_path, required_codepoints)
    license_path = stage / LICENSE_FILENAME
    license_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(arguments.font_license, license_path)
    version = '0.1.5'
    manifest['version'] = version
    manifest['hook_sha256'] = sha256_file(stage / 'version.dll')
    manifest['font_policy'] = {'method': "rename the private TTF family to the game's configured MS Gothic name and register it with AddFontResourceExW(FR_PRIVATE) before CreateFontIndirectA", 'game_font_family': 'ＭＳ ゴシック', 'replacement_font_file': FONT_FILENAME, 'replacement_font_sha256': font_info['sha256'], 'replacement_font_source_sha256': font_info['source_sha256'], 'replacement_font_source': 'LXGW WenKai Regular', 'font_license': LICENSE_FILENAME, 'preserves_game_font_for_supported_glyphs': False, 'hardcoded_font_family': True, 'private_process_only': True, 'system_font_files_modified': False, 'runtime_tested': False}
    manifest['runtime_tested'] = False
    (stage / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    (stage / README_FILENAME).write_text(build_readme(font_info, version), encoding='utf-8-sig', newline='\r\n')
    payloads = sorted((path for path in stage.rglob('*') if path.is_file()))
    checksums = ''.join((f'{sha256_file(path)}  {path.relative_to(stage).as_posix()}\n' for path in payloads))
    (stage / CHECKSUMS_FILENAME).write_text(checksums, encoding='utf-8', newline='\n')
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(arguments.output, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for path in sorted((item for item in stage.rglob('*') if item.is_file())):
            archive.write(path, arcname=path.relative_to(stage).as_posix())
    with zipfile.ZipFile(arguments.output) as archive:
        if archive.testzip() is not None:
            raise ValueError('Final package ZIP CRC check failed')
        final_names = archive.namelist()
        if len(final_names) != len(set(final_names)):
            raise ValueError('Final package contains duplicate member paths')
        allowed = {'clepsydra_zh_map.txt', 'clepsydra_zh_names.txt', 'manifest.json', README_FILENAME, 'scenario', CHECKSUMS_FILENAME, 'version.dll', FONT_FILENAME, LICENSE_FILENAME}
        if set(final_names) != allowed:
            raise ValueError(f'Unexpected final package members: {sorted(set(final_names) ^ allowed)}')
        if archive.read('scenario') != members['scenario']:
            raise ValueError('Scenario payload changed while packaging font repair')
        final_manifest = json.loads(archive.read('manifest.json').decode('utf-8-sig'))
        if sha256_bytes(archive.read('version.dll')) != final_manifest['hook_sha256']:
            raise ValueError('Final hook hash does not match the manifest')
        if sha256_bytes(archive.read(FONT_FILENAME)) != final_manifest['font_policy']['replacement_font_sha256']:
            raise ValueError('Final font hash does not match the manifest')
    return {'output': str(arguments.output), 'size': arguments.output.stat().st_size, 'sha256': sha256_file(arguments.output), 'members': final_names, 'font': font_info, 'manifest': manifest}
if __name__ == '__main__':
    print(json.dumps(build(parse_args()), ensure_ascii=False, indent=2))
