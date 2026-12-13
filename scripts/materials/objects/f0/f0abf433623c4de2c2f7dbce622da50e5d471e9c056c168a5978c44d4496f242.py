"""Build a direct-copy Grimm DC patch with the translated script embedded in the EXE."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2defc25e90 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
from zipfile import ZIP_DEFLATED, ZipFile
import pefile
WORK = Path(_ptp_config.value('input_5f956ba353'))
REPORT = Path(_ptp_config.value('input_2828c15fce'))
SOURCE = Path(_ptp_config.value('input_6ba540850b'))
GAME = Path(_ptp_config.value('input_fd91598344'))
PROBE_EXE = WORK / 'script-overlay-v4-probe' / 'grimmDC.exe'
V3_EXE = WORK / 'embedded-font-overlay-v3-stage' / 'grimmDC.exe'
SCRIPT = WORK / 'patch-payload' / 'main_script' / 'translated-full-exec.dat'
V3_VERIFICATION = WORK / 'embedded-font-overlay-v3-stage' / 'exe-verification.json'
FONT_BUILD = WORK / 'embedded-font-overlay-v3-stage' / 'font-build.json'
FONT_FILE = WORK / 'embedded-font-overlay-v3-stage' / 'GrimmDC-Chinese-Sans-Regular.otf'
FONT_LICENSE = WORK / 'release-stage' / 'payload' / 'fonts' / 'OFL-1.1.txt'
BUILD_STAGE = WORK / 'direct-overlay-v4-build-stage'
RELEASE = Path(_ptp_config.value('input_16cb8200b7')) / '絶対迷宮グリム_DC_PC_简体中文直覆盖补丁_20261207_v4'
ARCHIVE = RELEASE / 'GrimmDC_PC_简体中文直覆盖补丁_20261207_v4.zip'
V3_HASH = '14f296deb0581e181b1cebe0ad985480b7e53ab3e3a67b4bf2f83b1b1a34ff0b'
V4_HASH = '4f4d934d89e37b4c28686b3eb8b2e1ac08438f032aafc2f5b9aefa3501319ef0'
SCRIPT_HASH = '51d137a8e0929b6828abf05c757ba07f8ef85f577c0c30327d9213d3b5dbe356'
ORIGINALS = {'grimmDC.exe': 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25', 'system/exec.dat': '88bece26fc65a5cd56426263e83212a3a89a9e7239b50a4457ed1eb4a36f54eb', 'malie.ini': '144a5cb85a16dcacc9a7f9c9fde3cc965dd14edf74980b5d0f133eafd324cf31'}
EXPECTED_CURRENT = {'grimmDC.exe': V3_HASH, 'system/exec.dat': SCRIPT_HASH, 'malie.ini': '3a33c61e5726ea67eaf2c6362fa6eaf7c522e0aefa81f644271f32646bca1631'}

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def file_sha(path: Path) -> str:
    return sha(path.read_bytes())

def progress(message: str) -> None:
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    line = f'\n- {stamp}《絶対迷宮グリム DC PC》：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_d404cb300f'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(line)

def resource_leaf(pe: pefile.PE, wanted_name: str='EXEC'):
    resource_type, = [item for item in pe.DIRECTORY_ENTRY_RESOURCE.entries if str(item.name) == 'EXEC']
    resource_name, = [item for item in resource_type.directory.entries if str(item.name) == wanted_name]
    language, = [item for item in resource_name.directory.entries if item.id == 0]
    return (resource_type, resource_name, language, language.data.struct)

def verify_executable(candidate: bytes, source_exe: bytes, script: bytes) -> dict:
    assert sha(source_exe) == V3_HASH
    assert sha(candidate) == V4_HASH
    assert sha(script) == SCRIPT_HASH
    pe = pefile.PE(data=candidate, fast_load=False)
    source_pe = pefile.PE(data=source_exe, fast_load=False)
    assert pe.FILE_HEADER.Machine == 332 and pe.OPTIONAL_HEADER.Magic == 267
    assert pe.verify_checksum()
    assert len(pe.sections) == len(source_pe.sections) + 1
    assert pe.sections[-1].Name.rstrip(b'\x00') == b'.zhtext'
    assert pe.sections[-1].Misc_VirtualSize == len(script)
    assert pe.sections[-1].get_data()[:len(script)] == script
    _, _, language, leaf = resource_leaf(pe)
    embedded = pe.get_data(leaf.OffsetToData, leaf.Size)
    assert language.id == 0
    assert leaf.Size == len(script) and sha(embedded) == SCRIPT_HASH
    assert embedded == script
    before = pefile.PE(data=source_exe, fast_load=False)
    old_type, old_name, old_language, old_leaf = resource_leaf(before, 'EXE0')
    assert str(old_type.name) == 'EXEC' and str(old_name.name) == 'EXE0'
    assert old_leaf.Size == 10082392
    assert old_language.id == 0
    for original_section, new_section in zip(source_pe.sections, pe.sections):
        if original_section.Name.rstrip(b'\x00 ') == b'.rsrc':
            continue
        assert original_section.Name == new_section.Name
        assert original_section.get_data() == new_section.get_data()
    font_section, = [section for section in pe.sections if section.Name.rstrip(b'\x00') == b'.fntdata']
    font_bytes = FONT_FILE.read_bytes()
    font_build = json.loads(FONT_BUILD.read_text(encoding='utf-8'))
    assert sha(font_bytes) == font_build['font_sha256']
    font_data = font_section.get_data()[:font_section.Misc_VirtualSize]
    license_hash = file_sha(FONT_LICENSE)
    license_offset = len(font_bytes) + 1
    assert font_data[:len(font_bytes)] == font_bytes
    assert font_data[len(font_bytes):license_offset] == b'\x00'
    assert sha(font_data[license_offset:]) == license_hash
    return {'sha256': sha(candidate), 'bytes': len(candidate), 'embedded_resource': {'type': 'EXEC', 'name': 'EXEC', 'language': language.id, 'rva': hex(leaf.OffsetToData), 'bytes': leaf.Size, 'sha256': sha(embedded), 'exact_match': embedded == script}, 'added_section': {'name': '.zhtext', 'rva': hex(pe.sections[-1].VirtualAddress), 'virtual_size': pe.sections[-1].Misc_VirtualSize, 'raw_size': pe.sections[-1].SizeOfRawData}, 'embedded_font_sha256': sha(font_bytes), 'embedded_font_license_sha256': license_hash, 'checksum_valid': True, 'old_code_and_data_sections_unchanged': True}

def verify_script_content(script: bytes) -> dict:
    sys.path.insert(0, _ptp_config.value('input_d0c70ed07f'))
    import mysteria_pc_text as malie
    parsed = malie.parse_exec(script)
    assert len(parsed['indices']) == 26086
    offset, size = parsed['indices'][0]
    raw = parsed['strings'][offset:offset + size].decode('utf-16-le')
    body, control_stats = malie.decode(raw, '亨利艾塔')
    expected = '太阳微笑，月亮安眠。那是一个宛如童话般的世界'
    assert body == expected, (body, expected)
    assert raw.startswith('\x07\x08v_aa00001\x00')
    assert raw.endswith('\x07\t\x07\x06')
    assert control_stats == {8: 1, 9: 1, 6: 1}
    vm_report = json.loads((REPORT / 'translated-full-exec-build.json').read_text(encoding='utf-8'))
    assert vm_report['output_sha256'] == SCRIPT_HASH
    assert vm_report['message_count'] == 26086
    assert vm_report['vm_translation_count'] == 338
    return {'message_count': len(parsed['indices']), 'vm_translation_count': vm_report['vm_translation_count'], 'first_visible_body': body, 'name_voice_and_page_controls_preserved': True, 'flattened_text_verified': vm_report['layout']['flattened_text_verified'], 'soft_breaks': vm_report['layout']['soft_breaks']}

def write_package() -> dict:
    assert not BUILD_STAGE.exists(), BUILD_STAGE
    assert not RELEASE.exists(), RELEASE
    for relative, expected in ORIGINALS.items():
        assert file_sha(SOURCE / Path(relative)) == expected, relative
    for relative, expected in EXPECTED_CURRENT.items():
        assert file_sha(GAME / Path(relative)) == expected, relative
    candidate = PROBE_EXE.read_bytes()
    script = SCRIPT.read_bytes()
    executable_audit = verify_executable(candidate, V3_EXE.read_bytes(), script)
    script_audit = verify_script_content(script)
    payload = {'grimmDC.exe': candidate, 'system/exec.dat': (GAME / 'system' / 'exec.dat').read_bytes(), 'malie.ini': (GAME / 'malie.ini').read_bytes()}
    assert sha(payload['system/exec.dat']) == SCRIPT_HASH
    payload_hashes = {name: sha(data) for name, data in payload.items()}
    BUILD_STAGE.mkdir()
    payload_dir = BUILD_STAGE / 'payload'
    payload_dir.mkdir()
    for name, data in payload.items():
        target = payload_dir / Path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    manifest = {'title': "絶対迷宮グリム ～七つの鍵と楽園の乙女～ Director's Cut版 PC 简体中文直覆盖补丁", 'version': '2026-12-07-v4', 'platform': 'Windows PC', 'deployment': 'manual file overlay; extract to the game root and double-click grimmDC.exe', 'runtime_tested': False, 'game_launched': False, 'supported_original_sha256': ORIGINALS, 'files': {name: {'sha256': payload_hashes[name], 'bytes': len(data)} for name, data in payload.items()}, 'script_embedding': {'method': "replace the EXE's active EXEC/EXEC resource with the translated script in a new PE section", 'translated_script_sha256': SCRIPT_HASH, 'script_audit': script_audit, 'resource_audit': executable_audit['embedded_resource']}, 'font': {'family': 'GrimmDC Chinese Sans', 'sha256': executable_audit['embedded_font_sha256'], 'license': 'SIL Open Font License 1.1; license text embedded in the EXE and included beside the ZIP'}, 'verification': ['PE checksum and resource directory readback', 'embedded EXEC/EXEC bytes equal the translated 26,086-message script', 'first screenshot message is Chinese with the original voice/name/page controls retained', 'pre-existing executable code/data sections and embedded font bytes verified unchanged', 'ZIP CRC, exact paths and every payload SHA-256 verified', 'overlay and restore simulated against the supported original file hashes'], 'known_limits': ["The Japanese window menu labels shown in the user's screenshot are native executable/UI strings and are not translated by this v4 script-resource correction.", 'The game was not launched; actual runtime behavior remains unverified.']}
    (BUILD_STAGE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    readme = _ptp_config.value('text_data_bc71369341')
    (BUILD_STAGE / '直覆盖安装说明.txt').write_text(readme, encoding='utf-8-sig')
    shutil.copy2(FONT_LICENSE, BUILD_STAGE / '思源黑体授权_OFL-1.1.txt')
    (BUILD_STAGE / 'SHA256SUMS.txt').write_text(''.join((f'{payload_hashes[name]}  {name}\n' for name in sorted(payload_hashes))), encoding='ascii')
    archive_stage = BUILD_STAGE / ARCHIVE.name
    with ZipFile(archive_stage, 'x', compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, data in payload.items():
            bundle.writestr(name, data)
    with ZipFile(archive_stage, 'r') as bundle:
        names = bundle.namelist()
        assert len(names) == len(set(names)) == len(payload)
        assert set(names) == set(payload)
        assert bundle.testzip() is None
        assert {name: sha(bundle.read(name)) for name in names} == payload_hashes
        archived_exe = bundle.read('grimmDC.exe')
        archived_pe = pefile.PE(data=archived_exe, fast_load=False)
        _, _, _, archived_leaf = resource_leaf(archived_pe)
        archived_script = archived_pe.get_data(archived_leaf.OffsetToData, archived_leaf.Size)
        assert sha(archived_script) == SCRIPT_HASH and archived_script == script
    overlay_stage = BUILD_STAGE / 'overlay-check'
    for relative in ORIGINALS:
        source_file = SOURCE / Path(relative)
        target = overlay_stage / Path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file, target)
    for name, data in payload.items():
        target = overlay_stage / Path(name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    assert {name: file_sha(overlay_stage / Path(name)) for name in payload} == payload_hashes
    for relative, expected in ORIGINALS.items():
        shutil.copy2(SOURCE / Path(relative), overlay_stage / Path(relative))
        assert file_sha(overlay_stage / Path(relative)) == expected
    assert {name: file_sha(SOURCE / Path(name)) for name in ORIGINALS} == ORIGINALS
    executable_audit['translated_script'] = script_audit
    report = {'version': '2026-12-07-v4', 'archive': str(ARCHIVE), 'archive_bytes': archive_stage.stat().st_size, 'archive_sha256': file_sha(archive_stage), 'payload_sha256': payload_hashes, 'executable_audit': executable_audit, 'runtime_tested': False, 'game_launched': False}
    (BUILD_STAGE / 'build-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    RELEASE.mkdir(parents=True)
    for item in BUILD_STAGE.iterdir():
        if item.name in {'payload', 'overlay-check'}:
            continue
        destination = RELEASE / item.name
        if item.is_dir():
            shutil.copytree(item, destination)
        else:
            shutil.copy2(item, destination)
    (RELEASE / 'PACKAGE_SHA256.txt').write_text(f"{report['archive_sha256']}  {ARCHIVE.name}\n", encoding='utf-8')
    final = RELEASE / ARCHIVE.name
    assert file_sha(final) == report['archive_sha256']
    report['archive'] = str(final)
    (RELEASE / 'build-report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (REPORT / 'direct-overlay-v4-final.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    progress(_ptp_config.value('text_data_a929e61687'))
    return report
if __name__ == '__main__':
    print(json.dumps(write_package(), ensure_ascii=False, indent=2))
