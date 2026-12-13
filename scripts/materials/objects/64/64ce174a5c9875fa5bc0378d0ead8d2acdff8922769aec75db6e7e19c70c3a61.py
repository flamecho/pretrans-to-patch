from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile
import UnityPy
from repair_kamigami_tmp_font import member_ending
ROOT = Path(__file__).resolve().parents[1]
TITLE_ID = '01006530151F0000'
PATCH_VERSION = '0.2.11'
SOURCE_PACKAGE = Path(_ptp_config.value('input_eaa1d179d6'))
OUTPUT_PACKAGE = Path(_ptp_config.value('input_e0b4fee926'))
SOURCE_NSP = Path(_ptp_config.value('input_4ed31f70d6'))
ROMFS_ROOT = f'atmosphere/contents/{TITLE_ID}/romfs/'
DATA_PATH = 'Data/data.unity3d'
SCENE_PATHS = ('Data/StreamingAssets/scene/scene', 'Data/StreamingAssets/scene/scene_fd')
UI_PATH = 'Data/StreamingAssets/ui/uiobj00'
METADATA_PATH = 'Data/Managed/Metadata/global-metadata.dat'
SYSTEM_PROMPT_TRANSLATIONS = _ptp_config.value('system_prompt_translations_9c56e5bf7c')
UI_TEXT_TRANSLATIONS = _ptp_config.value('ui_text_translations_023fdb921e')

def extract_metadata(nsp_path: Path) -> bytes:
    if not nsp_path.is_file():
        raise FileNotFoundError(nsp_path)
    sys.path.insert(0, str(ROOT / 'dist' / 'pretrans-extractor-v1.6.0' / 'scripts'))
    import nsp_nca_romfs
    nsp, program, header, romfs = nsp_nca_romfs.open_romfs(str(nsp_path), nsp_nca_romfs.load_keys(str(ROOT / 'tools' / _ptp_config.value('credentials_404be299ef'))))
    try:
        matches = [(offset, size) for kind, path, offset, size in romfs.entries() if kind == 'file' and path.endswith('/global-metadata.dat')]
        if len(matches) != 1:
            raise ValueError(f'expected one global-metadata.dat in source RomFS, found {len(matches)}')
        offset, size = matches[0]
        return romfs.file_bytes(offset, size)
    finally:
        nsp.f.close()

def parse_metadata(metadata: bytes) -> tuple[list[str], int, int]:
    sanity, version, table_offset, table_bytes, data_offset, data_bytes = struct.unpack_from('<6I', metadata)
    if sanity != 4205910959 or version != 24 or table_bytes % 8:
        raise ValueError('unsupported IL2CPP metadata string literal table')
    if table_offset + table_bytes > len(metadata) or data_offset + data_bytes > len(metadata):
        raise ValueError('IL2CPP metadata string literal section is out of bounds')
    strings = []
    for entry_offset in range(table_offset, table_offset + table_bytes, 8):
        byte_length, string_offset = struct.unpack_from('<II', metadata, entry_offset)
        start = data_offset + string_offset
        end = start + byte_length
        if end > data_offset + data_bytes:
            raise ValueError(f'IL2CPP string literal exceeds data section at {entry_offset:#x}')
        strings.append(metadata[start:end].decode('utf-8'))
    return (strings, table_offset, data_offset)

def patch_metadata(metadata: bytes) -> tuple[bytes, dict[str, int]]:
    strings, table_offset, _ = parse_metadata(metadata)
    counts: dict[str, int] = {}
    new_metadata = bytearray(metadata)
    string_data = bytearray()
    for index, source in enumerate(strings):
        target = SYSTEM_PROMPT_TRANSLATIONS.get(source, source)
        if target != source:
            counts[source] = counts.get(source, 0) + 1
        encoded = target.encode('utf-8')
        string_offset = len(string_data)
        string_data.extend(encoded)
        struct.pack_into('<II', new_metadata, table_offset + index * 8, len(encoded), string_offset)
    if set(counts) != set(SYSTEM_PROMPT_TRANSLATIONS):
        missing = set(SYSTEM_PROMPT_TRANSLATIONS) - set(counts)
        raise AssertionError(f'system prompt literals were not all found: {sorted(missing)!r}')
    data_offset = len(new_metadata) + 3 & ~3
    new_metadata.extend(bytes(data_offset - len(new_metadata)))
    new_metadata.extend(string_data)
    struct.pack_into('<II', new_metadata, 16, data_offset, len(string_data))
    verified_strings, _, verified_data_offset = parse_metadata(bytes(new_metadata))
    for source, target in SYSTEM_PROMPT_TRANSLATIONS.items():
        if source in verified_strings or target not in verified_strings:
            raise AssertionError(f'IL2CPP string literal verification failed for {source!r}')
    if verified_data_offset != data_offset or len(verified_strings) != len(strings):
        raise AssertionError('IL2CPP metadata string literal table shape changed')
    return (bytes(new_metadata), counts)

def patch_ui_bundle(payload: bytes) -> tuple[bytes, int]:
    environment = UnityPy.load(payload)
    expected = {}
    translated = 0
    for obj in environment.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        value = tree.get('text')
        if value in UI_TEXT_TRANSLATIONS:
            tree['text'] = UI_TEXT_TRANSLATIONS[value]
            translated += 1
            obj.save_typetree(tree)
        expected[obj.assets_file.name, obj.path_id] = tree
    bundle = next(iter(environment.files.values())).save(packer='original')
    checked = UnityPy.load(bundle)
    actual = {(obj.assets_file.name, obj.path_id): obj.read_typetree() for obj in checked.objects if obj.type.name == 'MonoBehaviour' and (obj.assets_file.name, obj.path_id) in expected}
    if actual != expected:
        raise AssertionError('system UI bundle round-trip mismatch')
    if not translated:
        raise AssertionError('save/load menu description was not found')
    return (bundle, translated)

def main() -> None:
    with zipfile.ZipFile(SOURCE_PACKAGE) as source:
        corrupt = source.testzip()
        if corrupt:
            raise ValueError(f'source patch ZIP CRC failure: {corrupt}')
        names = source.namelist()
        report_member = member_ending(names, '.json')
        readme_member = member_ending(names, '安装说明.txt')
        sums_member = member_ending(names, 'SHA256SUMS.txt')
        report = json.loads(source.read(report_member))
        if report.get('version') != '0.2.10':
            raise ValueError(f"expected source patch v0.2.10, found {report.get('version')!r}")
        for resource_path, info in report['payloads'].items():
            member = ROMFS_ROOT + resource_path
            if hashlib.sha256(source.read(member)).hexdigest() != info['sha256']:
                raise ValueError(f'source payload SHA mismatch: {resource_path}')
        metadata, metadata_counts = patch_metadata(extract_metadata(SOURCE_NSP))
        ui_member = ROMFS_ROOT + UI_PATH
        ui_bundle, ui_count = patch_ui_bundle(source.read(ui_member))
        replacements = {ui_member: ui_bundle, ROMFS_ROOT + METADATA_PATH: metadata}
        for resource_path, payload in ((UI_PATH, ui_bundle), (METADATA_PATH, metadata)):
            report['payloads'][resource_path] = {'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
        report['version'] = PATCH_VERSION
        report['scope'] += '; 补译存档/读档、快速存读档、加载进度、退出确认及其他系统确认提示'
        report['counts']['system_ui_prompt_literals_translated'] = sum(metadata_counts.values())
        report['counts']['system_ui_prompt_variants_translated'] = len(metadata_counts)
        report['counts']['system_ui_menu_descriptions_translated'] = ui_count
        report['source']['system_ui_metadata_source'] = '原始 NSP RomFS Data/Managed/Metadata/global-metadata.dat'
        report['runtime_tested'] = False
        readme_lines = source.read(readme_member).decode('utf-8').splitlines()
        readme_lines[0] = f'《神々の悪戯 Unite Edition》简体中文剧情菜单测试补丁 v{PATCH_VERSION}'
        description_index = next((index for index, line in enumerate(readme_lines) if line.startswith('本版基于 ')), None)
        if description_index is None:
            raise ValueError('source patch README has no description')
        readme_lines[description_index] = f'本版基于 v0.2.10 补译 {sum(metadata_counts.values())} 条 IL2CPP 系统提示文本与 {ui_count} 处存档/读档菜单说明，包括存读档确认、快速存读档、设置重置、返回标题和进度提示；正文大小及字形保持不变。'
        replacements[report_member] = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
        replacements[readme_member] = ('\n'.join(readme_lines) + '\n').encode('utf-8')
        replacements[sums_member] = ''.join((f"{info['sha256']}  {ROMFS_ROOT}{resource_path}\n" for resource_path, info in report['payloads'].items())).encode('utf-8')
        existing_names = set(names)
        metadata_member = ROMFS_ROOT + METADATA_PATH
        if metadata_member in existing_names:
            raise ValueError(f'system metadata patch already exists in source package: {metadata_member}')
        OUTPUT_PACKAGE.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(OUTPUT_PACKAGE, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as output:
            for info in source.infolist():
                payload = replacements.get(info.filename)
                if payload is None:
                    payload = source.read(info.filename)
                output.writestr(info, payload, compress_type=info.compress_type, compresslevel=6)
            output.writestr(metadata_member, metadata, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    with zipfile.ZipFile(OUTPUT_PACKAGE) as output:
        if output.testzip():
            raise AssertionError('final patch ZIP CRC failure')
        final_report = json.loads(output.read(report_member))
        for resource_path, info in final_report['payloads'].items():
            member = ROMFS_ROOT + resource_path
            if hashlib.sha256(output.read(member)).hexdigest() != info['sha256']:
                raise AssertionError(f'final patch payload SHA mismatch: {resource_path}')
    print(json.dumps({'output': str(OUTPUT_PACKAGE), 'bytes': OUTPUT_PACKAGE.stat().st_size, 'sha256': hashlib.sha256(OUTPUT_PACKAGE.read_bytes()).hexdigest(), 'system_ui_prompt_literals_translated': sum(metadata_counts.values()), 'system_ui_prompt_variants_translated': len(metadata_counts), 'system_ui_menu_descriptions_translated': ui_count, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
