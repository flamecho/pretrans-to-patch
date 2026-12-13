"""Publish the statically verified direct overwrite patch without live deployment."""
import _ptp_source_config_2defc25e90 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib
import json
import shutil
from zipfile import ZipFile, ZIP_DEFLATED
import pefile
from build_resource_backup_v6 import STAGE as CANDIDATE, V5_ZIP, V5_HASH, SCRIPT_HASH, LEAVES
from build_menu_overlay_v5 import ORIGINALS, INI_HASH
from intake_grimmdc import GAME as ORIGINAL_GAME, progress
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
CPU = WORK / 'cpu-resource-backup-v6'
BUILD = WORK / 'direct-overlay-v6-build-stage'
RELEASE = Path(_ptp_config.value('input_b177a4211c')) / '絶対迷宮グリム_DC_PC_简体中文直覆盖补丁_20261207_v6'
ZIP_NAME = 'GrimmDC_PC_简体中文直覆盖补丁_20261207_v6.zip'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.write('\n')

def main():
    assert not BUILD.exists() and (not RELEASE.exists()), 'Never overwrite a prior candidate/release'
    with ZipFile(V5_ZIP) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {'grimmDC.exe', 'system/exec.dat', 'malie.ini'}
        files = {name: archive.read(name) for name in archive.namelist()}
    v5_exe = files['grimmDC.exe']
    assert sha(v5_exe) == V5_HASH
    assert sha(files['system/exec.dat']) == SCRIPT_HASH
    assert sha(files['malie.ini']) == INI_HASH
    candidate = (CANDIDATE / 'grimmDC.exe').read_bytes()
    report = json.loads((CANDIDATE / 'candidate-report.json').read_text(encoding='utf-8'))
    depack = json.loads((CPU / 'native-depacker.json').read_text(encoding='utf-8'))
    consumer = json.loads((CPU / 'native-consumer-verification.json').read_text(encoding='utf-8'))
    replay = json.loads((CPU / 'replay.json').read_text(encoding='utf-8'))
    expected = sha(candidate)
    assert report['candidate_sha256'] == depack['candidate_sha256'] == consumer['candidate_sha256'] == expected
    assert depack['expected_byte_exact'] and consumer['byte_exact_translated_stream']
    assert not consumer['failures']
    assert replay['last_pc'] == '0x53bbf4'
    assert [event['stage'] for event in replay['resource_events']] == ['before_native_restore', 'after_native_restore', 'native_entry']
    pe, old = (pefile.PE(data=candidate), pefile.PE(data=v5_exe))
    assert pe.verify_checksum() and len(candidate) == len(v5_exe)
    assert len(pe.sections) == len(old.sections)
    preserved = {}
    for new_section, old_section in zip(pe.sections, old.sections):
        assert new_section.Name == old_section.Name
        if new_section.Name.rstrip(b'\x00') in (b'.fntdata', b'.fntcode', b'.zhtext'):
            assert new_section.get_data() == old_section.get_data()
            preserved[new_section.Name.rstrip(b'\x00').decode('ascii')] = sha(new_section.get_data())
    assert set(preserved) == {'.fntdata', '.fntcode', '.zhtext'}
    files['grimmDC.exe'] = candidate
    hashes = {name: sha(data) for name, data in files.items()}
    BUILD.mkdir()
    payload = BUILD / 'payload'
    for name, data in files.items():
        target = payload / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    scratch = BUILD / 'overlay-restore-check'
    for name, original_hash in ORIGINALS.items():
        original_data = (ORIGINAL_GAME / name).read_bytes()
        assert sha(original_data) == original_hash
        target = scratch / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(original_data)
    for name in files:
        shutil.copy2(payload / name, scratch / name)
    assert {name: sha((scratch / name).read_bytes()) for name in files} == hashes
    for name, original_hash in ORIGINALS.items():
        shutil.copy2(ORIGINAL_GAME / name, scratch / name)
        assert sha((scratch / name).read_bytes()) == original_hash
    zip_path = BUILD / ZIP_NAME
    with ZipFile(zip_path, 'x', compression=ZIP_DEFLATED, compresslevel=9) as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    with ZipFile(zip_path) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(files) and len(archive.namelist()) == len(files)
        for name, data in files.items():
            assert archive.read(name) == data
        packaged = pefile.PE(data=archive.read('grimmDC.exe'))
        assert packaged.verify_checksum()
        kind, = [entry for entry in packaged.DIRECTORY_ENTRY_RESOURCE.entries if str(entry.name) == 'EXEC']
        item, = [entry for entry in kind.directory.entries if str(entry.name) == 'EXEC']
        language, = item.directory.entries
        leaf = language.data.struct
        assert packaged.get_data(leaf.OffsetToData, leaf.Size) == files['system/exec.dat']
    archive_hash = sha(zip_path.read_bytes())
    manifest = {'title': "絶対迷宮グリム Director's Cut版 Windows PC 简体中文直覆盖补丁", 'version': '2026-12-07-v6', 'runtime_tested': False, 'baseline_version': 'v5 (runtime-invalid; retained as historical evidence)', 'archive': ZIP_NAME, 'archive_sha256': archive_hash, 'files': {name: {'sha256': hashes[name], 'bytes': len(data)} for name, data in files.items()}, 'supported_original_sha256': ORIGINALS, 'deployment': 'Close game; back up three destination files; extract ZIP to game root; double-click grimmDC.exe.', 'change': 'Repair six RVA/size pairs in the packed internal resource backup; retain native restoration code.', 'preserved': {'translations': SCRIPT_HASH, 'script_message_count': 26086, 'auxiliary_script_translations': 338, 'sections_sha256': preserved, 'font': 'Approved Source Han Sans SC Regular 400, embedded, original metrics, gamma 0.65', 'soft_wraps_dynamic_names_control_codes_and_page_boundaries_unchanged': True}, 'verification': {'native_depacker_exact': True, 'native_backup_restore_exact': True, 'native_entry_reached_in_isolated_cpu_model': True, 'native_resource_consumer_returns_translated_script': True, 'five_chinese_menu_templates_verified_after_restore': True, 'isolated_copy_and_manual_restore': True, 'zip_crc_hash_whitelist': True}, 'limitations': ['No game was launched or operated. Runtime graphics and gameplay require user confirmation.', 'Image-contained text is excluded; developer-only SYSTEM/DEBUGLOG menus remain unchanged.']}
    RELEASE.mkdir(parents=True)
    shutil.copy2(zip_path, RELEASE / ZIP_NAME)
    assert sha((RELEASE / ZIP_NAME).read_bytes()) == archive_hash
    write_json(RELEASE / 'manifest.json', manifest)
    (RELEASE / 'SHA256SUMS.txt').write_text(''.join((f'{hashes[name]}  {name}\n' for name in sorted(hashes))), encoding='ascii')
    (RELEASE / 'PACKAGE_SHA256.txt').write_text(f'{archive_hash}  {ZIP_NAME}\n', encoding='utf-8')
    (RELEASE / '直覆盖安装说明.txt').write_text(_ptp_config.value('text_data_8eef77f6dc'), encoding='utf-8-sig')
    shutil.copy2(WORK / 'release-stage/payload/fonts/OFL-1.1.txt', RELEASE / '思源黑体授权_OFL-1.1.txt')
    evidence_dir = RELEASE / '验证记录'
    evidence_dir.mkdir()
    for source in (CANDIDATE / 'candidate-report.json', CPU / 'native-depacker.json', CPU / 'native-consumer-verification.json', CPU / 'replay.json'):
        shutil.copy2(source, evidence_dir / source.name)
    result = {'version': '2026-12-07-v6', 'archive': str(RELEASE / ZIP_NAME), 'archive_bytes': zip_path.stat().st_size, 'archive_sha256': archive_hash, 'payload_sha256': hashes, 'runtime_tested': False, 'deployed_to_live_copy': False, 'game_launched': False, 'originals_and_previous_releases_preserved': True}
    write_json(RELEASE / 'build-report.json', result)
    write_json(REPORT / 'direct-overlay-v6-final.json', result)
    progress(_ptp_config.value('text_data_f4ef061b39'))
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
