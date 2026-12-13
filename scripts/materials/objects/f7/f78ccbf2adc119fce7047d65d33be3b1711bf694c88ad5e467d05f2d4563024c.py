"""Translate playable native Windows menu resources and package a direct overlay."""
from __future__ import annotations
import _ptp_source_config_2defc25e90 as _ptp_config
from datetime import datetime, timezone, timedelta
import ctypes as C
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
from zipfile import ZIP_DEFLATED, ZipFile
import pefile
WORK = Path(_ptp_config.value('input_3b131fdc81'))
REPORT = Path(_ptp_config.value('input_c975890770'))
GAME = Path(_ptp_config.value('input_f31d377bb6'))
V4_RELEASE = Path(_ptp_config.value('input_295b4f0b41'))
V4_ARCHIVE = V4_RELEASE / 'GrimmDC_PC_简体中文直覆盖补丁_20261207_v4.zip'
SCRIPT = WORK / 'patch-payload' / 'main_script' / 'translated-full-exec.dat'
MEMORY_IMAGE = WORK / 'static-image-progress.bin'
RESOURCE_INVENTORY = REPORT / 'pe-resource-directory.json'
BUILD_STAGE = WORK / 'direct-overlay-v5-build-stage'
RELEASE = Path(_ptp_config.value('input_9e4619ea50'))
ARCHIVE = RELEASE / 'GrimmDC_PC_简体中文直覆盖补丁_20261207_v5.zip'
V4_HASH = '4f4d934d89e37b4c28686b3eb8b2e1ac08438f032aafc2f5b9aefa3501319ef0'
SCRIPT_HASH = '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'
INI_HASH = '3a33c61e5726ea67eaf2c6362fa6eaf7c522e0aefa81f644271f32646bca1631'
ORIGINALS = {'grimmDC.exe': 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25', 'system/exec.dat': '88bece26fc65a5cd56426263e83212a3a89a9e7239b50a4457ed1eb4a36f54eb', 'malie.ini': '144a5cb85a16dcacc9a7f9c9fde3cc965dd14edf74980b5d0f133eafd324cf31'}
MENU_NAMES = ('APP', 'APP2', 'APP3', 'APP4', 'APP_DEBUG')
MENU_TRANSLATIONS = _ptp_config.value('menu_translations_59a625a7f7')

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_sha(path: Path) -> str:
    return sha(path.read_bytes())

def align(value: int, amount: int) -> int:
    return value + amount - 1 & ~(amount - 1)

def parse_items(buf: bytes, pos: int):
    items = []
    while True:
        assert pos + 2 <= len(buf), ('missing menu option', pos, len(buf))
        option, = struct.unpack_from('<H', buf, pos)
        pos += 2
        item_id = None
        if not option & 16:
            assert pos + 2 <= len(buf), ('missing menu id', pos, option)
            item_id, = struct.unpack_from('<H', buf, pos)
            pos += 2
        text_start = pos
        while pos + 2 <= len(buf) and buf[pos:pos + 2] != b'\x00\x00':
            pos += 2
        assert pos + 2 <= len(buf), ('unterminated menu text', text_start, option)
        text = buf[text_start:pos].decode('utf-16-le')
        pos += 2
        children = []
        if option & 16:
            children, pos = parse_items(buf, pos)
        items.append({'option': option, 'id': item_id, 'text': text, 'children': children})
        if option & 128:
            return (items, pos)

def serialize_items(items) -> bytes:
    result = bytearray()
    for item in items:
        option = item['option']
        result.extend(struct.pack('<H', option))
        if not option & 16:
            result.extend(struct.pack('<H', item['id']))
        result.extend(item['text'].encode('utf-16-le'))
        result.extend(b'\x00\x00')
        if option & 16:
            result.extend(serialize_items(item['children']))
    return bytes(result)

def walk(items):
    for item in items:
        if item['text']:
            yield item['text']
        yield from walk(item['children'])

def translated_menu_blobs() -> tuple[dict[str, bytes], dict]:
    memory = MEMORY_IMAGE.read_bytes()
    inventory = json.loads(RESOURCE_INVENTORY.read_text(encoding='utf-8'))
    menu_rows = {row['keys'][1]: row for row in inventory if row['keys'][0] == 4 and row['keys'][1] in MENU_NAMES}
    assert set(menu_rows) == set(MENU_NAMES)
    output = {}
    evidence = {}
    for name in MENU_NAMES:
        row = menu_rows[name]
        rva, size = (row['rva'], row['size'])
        blob = memory[rva:rva + size]
        assert len(blob) == size
        version, offset = struct.unpack_from('<HH', blob, 0)
        assert (version, offset) == (0, 0)
        tree, consumed = parse_items(blob, 4)
        assert consumed == len(blob)
        original_strings = list(dict.fromkeys(walk(tree)))
        missing = [text for text in original_strings if text not in MENU_TRANSLATIONS]
        assert not missing, (name, missing)

        def replace_labels(items):
            for item in items:
                if item['text']:
                    item['text'] = MENU_TRANSLATIONS[item['text']]
                replace_labels(item['children'])
        replace_labels(tree)
        rebuilt = struct.pack('<HH', version, offset) + serialize_items(tree)
        check_tree, check_end = parse_items(rebuilt, 4)
        assert check_end == len(rebuilt)
        assert not [text for text in walk(check_tree) if any(('\u3040' <= ch <= 'ヿ' for ch in text))]
        output[name] = rebuilt
        evidence[name] = {'source_rva': hex(rva), 'source_bytes': size, 'source_sha256': sha(blob), 'translated_bytes': len(rebuilt), 'translated_sha256': sha(rebuilt), 'unique_labels': len(original_strings), 'translations': [{'source': text, 'translation': MENU_TRANSLATIONS[text]} for text in original_strings], 'binary_roundtrip_parser': True}
    return (output, evidence)

def find_resource_leaf(pe: pefile.PE, menu_name: str):
    resource_type, = [entry for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries if entry.id == 4]
    name_entry, = [entry for entry in resource_type.directory.entries if str(entry.name) == menu_name]
    language, = [entry for entry in name_entry.directory.entries if entry.id == 1041]
    return (name_entry, language, language.data.struct)

def build_exe(v4_exe: bytes, script: bytes, menus: dict[str, bytes]):
    assert sha(v4_exe) == V4_HASH
    assert sha(script) == SCRIPT_HASH
    pe = pefile.PE(data=v4_exe, fast_load=False)
    assert pe.get_overlay() is None
    section, = [candidate for candidate in pe.sections if candidate.Name.rstrip(b'\x00') == b'.zhtext']
    exec_type, = [entry for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries if str(entry.name) == 'EXEC']
    exec_name, = [entry for entry in exec_type.directory.entries if str(entry.name) == 'EXEC']
    exec_lang, = [entry for entry in exec_name.directory.entries if entry.id == 0]
    exec_leaf = exec_lang.data.struct
    assert pe.get_data(exec_leaf.OffsetToData, exec_leaf.Size) == script
    old_raw_size = section.SizeOfRawData
    old_virtual_size = section.Misc_VirtualSize
    old_raw_offset = section.PointerToRawData
    assert old_virtual_size == len(script)
    assert old_raw_offset + old_raw_size == len(v4_exe)
    section_data = bytearray(script)
    current_rva = section.VirtualAddress + len(section_data)
    menu_targets = {}
    for name, blob in menus.items():
        aligned = align(len(section_data), 4)
        section_data.extend(bytes(aligned - len(section_data)))
        current_rva = section.VirtualAddress + len(section_data)
        section_data.extend(blob)
        menu_targets[name] = {'rva': current_rva, 'size': len(blob)}
    new_virtual_size = len(section_data)
    file_alignment = pe.OPTIONAL_HEADER.FileAlignment
    section_alignment = pe.OPTIONAL_HEADER.SectionAlignment
    new_raw_size = align(new_virtual_size, file_alignment)
    section_data.extend(bytes(new_raw_size - len(section_data)))
    result = bytearray(v4_exe[:old_raw_offset])
    result.extend(section_data)
    header = section.get_file_offset()
    struct.pack_into('<I', result, header + 8, new_virtual_size)
    struct.pack_into('<I', result, header + 16, new_raw_size)
    for name, target in menu_targets.items():
        _, _, leaf = find_resource_leaf(pe, name)
        struct.pack_into('<II', result, leaf.get_file_offset(), target['rva'], target['size'])
    opt = pe.OPTIONAL_HEADER
    struct.pack_into('<I', result, opt.get_field_absolute_offset('SizeOfInitializedData'), opt.SizeOfInitializedData + (new_raw_size - old_raw_size))
    struct.pack_into('<I', result, opt.get_field_absolute_offset('SizeOfImage'), align(section.VirtualAddress + new_virtual_size, section_alignment))
    struct.pack_into('<I', result, opt.get_field_absolute_offset('CheckSum'), 0)
    checksum = pefile.PE(data=bytes(result), fast_load=True).generate_checksum()
    struct.pack_into('<I', result, opt.get_field_absolute_offset('CheckSum'), checksum)
    return (bytes(result), menu_targets)

def verify_menu_with_windows(blob: bytes) -> list[str]:
    user = C.WinDLL('user32', use_last_error=True)
    load = user.LoadMenuIndirectW
    load.argtypes, load.restype = ([C.c_void_p], C.c_void_p)
    destroy = user.DestroyMenu
    destroy.argtypes, destroy.restype = ([C.c_void_p], C.c_int)
    count = user.GetMenuItemCount
    count.argtypes, count.restype = ([C.c_void_p], C.c_int)
    submenu = user.GetSubMenu
    submenu.argtypes, submenu.restype = ([C.c_void_p, C.c_int], C.c_void_p)
    get_string = user.GetMenuStringW
    get_string.argtypes = [C.c_void_p, C.c_uint, C.c_wchar_p, C.c_int, C.c_uint]
    get_string.restype = C.c_int
    blob = bytes(blob)
    buffer = C.create_string_buffer(blob)
    handle = load(buffer)
    assert handle, (C.get_last_error(), blob[:16].hex())
    labels = []

    def visit(menu):
        for index in range(max(0, count(menu))):
            text = C.create_unicode_buffer(512)
            get_string(menu, index, text, len(text), 1024)
            if text.value:
                labels.append(text.value)
            child = submenu(menu, index)
            if child:
                visit(child)
    try:
        visit(handle)
    finally:
        assert destroy(handle)
    assert labels
    assert not [text for text in labels if any(('\u3040' <= char <= 'ヿ' for char in text))]
    return labels

def verify_exe(exe: bytes, script: bytes, menus: dict[str, bytes], targets: dict) -> dict:
    pe = pefile.PE(data=exe, fast_load=False)
    assert pe.verify_checksum()
    section, = [candidate for candidate in pe.sections if candidate.Name.rstrip(b'\x00') == b'.zhtext']
    assert section.PointerToRawData + section.SizeOfRawData == len(exe)
    exec_type, = [entry for entry in pe.DIRECTORY_ENTRY_RESOURCE.entries if str(entry.name) == 'EXEC']
    exec_name, = [entry for entry in exec_type.directory.entries if str(entry.name) == 'EXEC']
    exec_lang, = [entry for entry in exec_name.directory.entries if entry.id == 0]
    exec_leaf = exec_lang.data.struct
    assert pe.get_data(exec_leaf.OffsetToData, exec_leaf.Size) == script
    result = {}
    for name, blob in menus.items():
        assert targets[name]['size'] == len(blob)
        _, _, leaf = find_resource_leaf(pe, name)
        actual = pe.get_data(leaf.OffsetToData, leaf.Size)
        assert actual == blob and leaf.OffsetToData == targets[name]['rva']
        labels = verify_menu_with_windows(actual)
        result[name] = {'rva': hex(leaf.OffsetToData), 'bytes': leaf.Size, 'sha256': sha(actual), 'windows_loaded_labels': len(labels), 'no_residual_kana_in_visible_labels': True}
    return result

def progress(message: str) -> None:
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}《絶対迷宮グリム DC PC》：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_3f1e4486dd'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def main() -> dict:
    assert not BUILD_STAGE.exists() and (not RELEASE.exists())
    v4_archive = V4_ARCHIVE
    with ZipFile(v4_archive) as bundle:
        assert bundle.testzip() is None
        v4_exe = bundle.read('grimmDC.exe')
        external_script = bundle.read('system/exec.dat')
        ini = bundle.read('malie.ini')
    assert sha(v4_exe) == V4_HASH and sha(external_script) == SCRIPT_HASH and (sha(ini) == INI_HASH)
    script = SCRIPT.read_bytes()
    assert script == external_script
    menus, menu_audit = translated_menu_blobs()
    candidate, targets = build_exe(v4_exe, script, menus)
    menu_readback = verify_exe(candidate, script, menus, targets)
    candidate_hash = sha(candidate)
    files = {'grimmDC.exe': candidate, 'system/exec.dat': external_script, 'malie.ini': ini}
    payload_hashes = {name: sha(data) for name, data in files.items()}
    BUILD_STAGE.mkdir()
    (BUILD_STAGE / 'payload').mkdir()
    for name, data in files.items():
        target = BUILD_STAGE / 'payload' / Path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    font_license = WORK / 'release-stage' / 'payload' / 'fonts' / 'OFL-1.1.txt'
    shutil.copy2(font_license, BUILD_STAGE / '思源黑体授权_OFL-1.1.txt')
    (BUILD_STAGE / '菜单翻译记录.json').write_text(json.dumps({'database_exact_or_normalized_candidates': 0, 'translation_method': 'direct contextual translation; no external translation API', 'resources': menu_audit}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    manifest = {'title': "絶対迷宮グリム ～七つの鍵と楽園の乙女～ Director's Cut版 PC 简体中文直覆盖补丁", 'version': '2026-12-07-v5', 'platform': 'Windows PC', 'deployment': 'manual file overlay; extract to game root and double-click grimmDC.exe', 'runtime_tested': False, 'supported_original_sha256': ORIGINALS, 'files': {name: {'sha256': payload_hashes[name], 'bytes': len(data)} for name, data in files.items()}, 'translated_script': {'resource': 'EXEC/EXEC/0', 'sha256': SCRIPT_HASH, 'messages': 26086, 'vm_strings': 338}, 'translated_playable_native_menus': menu_audit, 'font': {'family': 'GrimmDC Chinese Sans', 'sha256': 'e7a31988768be2c1eabf8b183d123b6b4099a4b71b3a0ee2e8535f0c04d074ad', 'license': 'SIL Open Font License 1.1; embedded with license in the executable'}, 'verification': ['all five playable APP menu resource variants rebuilt and independently loaded by Windows LoadMenuIndirectW', 'no Japanese kana remains in translated menu labels', 'EXE/EXEC and all five menu resource data entries point to exact packaged bytes', 'PE checksum, resource tree and section bounds verified', 'ZIP CRC, exact whitelist and payload SHA-256 verified', 'manual overlay and restore simulated using supported original hashes'], 'known_limits': ['Game not launched; runtime display remains unverified.', 'Developer-only SYSTEM/DEBUGLOG/editor menu resources were left unchanged.']}
    (BUILD_STAGE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = _ptp_config.value('text_data_2fb54cc6bb')
    (BUILD_STAGE / '直覆盖安装说明.txt').write_text(readme, encoding='utf-8-sig')
    (BUILD_STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{payload_hashes[name]}  {name}\n' for name in sorted(payload_hashes))), encoding='ascii')
    archive_stage = BUILD_STAGE / ARCHIVE.name
    with ZipFile(archive_stage, 'x', compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, data in files.items():
            bundle.writestr(name, data)
    with ZipFile(archive_stage) as bundle:
        assert bundle.testzip() is None
        assert set(bundle.namelist()) == set(files) and len(bundle.namelist()) == len(files)
        assert {name: sha(bundle.read(name)) for name in files} == payload_hashes
        packaged = bundle.read('grimmDC.exe')
        assert verify_exe(packaged, script, menus, targets) == menu_readback
    overlay = BUILD_STAGE / 'overlay-check'
    source = Path(_ptp_config.value('input_e65376f9d5'))
    for relative, expected in ORIGINALS.items():
        source_file = source / Path(relative)
        assert sha(source_file.read_bytes()) == expected
        dst = overlay / Path(relative)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, dst)
    for name, data in files.items():
        dst = overlay / Path(name)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    assert {name: sha((overlay / Path(name)).read_bytes()) for name in files} == payload_hashes
    for relative, expected in ORIGINALS.items():
        shutil.copy2(source / Path(relative), overlay / Path(relative))
        assert sha((overlay / Path(relative)).read_bytes()) == expected
    report = {'version': '2026-12-07-v5', 'archive': str(ARCHIVE), 'archive_bytes': archive_stage.stat().st_size, 'archive_sha256': sha(archive_stage.read_bytes()), 'payload_sha256': payload_hashes, 'exe_sha256': candidate_hash, 'menu_resources': menu_readback, 'runtime_tested': False, 'game_launched': False}
    (BUILD_STAGE / 'build-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    RELEASE.mkdir(parents=True)
    for item in BUILD_STAGE.iterdir():
        if item.name in {'payload', 'overlay-check'}:
            continue
        destination = RELEASE / item.name
        shutil.copy2(item, destination)
    final_archive = RELEASE / ARCHIVE.name
    report['archive'] = str(final_archive)
    (RELEASE / 'build-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (RELEASE / 'PACKAGE_SHA256.txt').write_text(f"{report['archive_sha256']}  {final_archive.name}\n", encoding='utf-8')
    (REPORT / 'direct-overlay-v5-final.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    progress(_ptp_config.value('text_data_4af8000715'))
    return report
if __name__ == '__main__':
    print(json.dumps(main(), ensure_ascii=False, indent=2))
