"""Isolated, read-only source intake for Hoshioji's Punishments volume."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from datetime import datetime, timedelta, timezone
from pathlib import Path, PurePosixPath
import hashlib
import json
import struct
import sys
import zipfile
ROOT = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_5514e6ee98'))
GAME = Path(_ptp_config.value('input_674ff95ca7'))
PATCH = Path(_ptp_config.value('input_6e9358b388'))
DONOR = Path(_ptp_config.value('input_677b0b5ee9'))
SCRIPTS = Path(_ptp_config.value('input_4d4739d191'))
TITLE_ID = 72210357680152576
sys.path.insert(0, str(SCRIPTS))
import bktr_romfs as B
from _lib import bezel_voltage as bezel
from _lib import hoshioji_romfs as H
from nsp_plainromfs import parse_romfs

def identity(path):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'path': str(path), 'size': path.stat().st_size, 'sha256': digest}

def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    entry = f'\n- {stamp} 《星之王子 制裁院篇 NS》：{message}\n'
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_4f74bcd12b'))):
        with path.open('a', encoding='utf-8', newline='\n') as stream:
            stream.write(entry)

def stage_zip(source, output):
    assert not output.exists(), f'Inspect existing stage: {output}'
    result = []
    with zipfile.ZipFile(source) as archive:
        assert len(archive.namelist()) == len(set(archive.namelist()))
        for item in archive.infolist():
            relative = PurePosixPath(item.filename)
            assert not relative.is_absolute() and '..' not in relative.parts and ('\\' not in item.filename)
            if item.is_dir():
                continue
            target = output.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(archive.read(item, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
            result.append(identity(target))
    return {'source': identity(source), 'files': result}

def open_package(path, keys, prefix):
    """Read an NSP with the selected program's actual CNMT identity."""
    entries = B.pfs0_list(str(path))
    meta, = [entry for entry in entries if '.cnmt.' in entry[0]]
    cnmt = H.cnmt(path, meta[1], keys)
    program, = [entry for entry in cnmt['contents'] if entry['kind'] == 1]
    entry, = [item for item in entries if item[0] == program['id'] + '.nca']
    tickets = [item for item in entries if item[0].endswith('.tik')]
    assert len(tickets) <= 1
    ticket_path = None
    if tickets:
        _, offset, size = tickets[0]
        ticket_path = ROOT / 'private_metadata' / (prefix + '.tik')
        ticket_path.parent.mkdir(exist_ok=True)
        with path.open('rb') as stream:
            stream.seek(offset)
            data = stream.read(size)
        if ticket_path.exists():
            assert ticket_path.read_bytes() == data
        else:
            with ticket_path.open('xb') as stream:
                stream.write(data)
    nca = B.Nca(str(path), keys, str(ticket_path) if ticket_path else None, off=entry[1], size=entry[2])
    check = H.check_program(nca, program)
    assert check['cnmt_match']
    return (nca, cnmt, check)

def open_xci(path, keys):
    candidates = sorted(set(B.xci_ncas(str(path))))
    applications = []
    for size, name, offset in candidates:
        if '.cnmt.' not in name:
            continue
        try:
            application = H.cnmt(path, offset, keys)
        except (AssertionError, ValueError):
            continue
        if application['kind'] == 128 and application['title_id'] == TITLE_ID:
            applications.append(application)
    assert applications and all((item == applications[0] for item in applications))
    application = applications[0]
    program, = [item for item in application['contents'] if item['kind'] == 1]
    matches = [item for item in candidates if item[1] == program['id'] + '.nca']
    for size, name, offset in matches:
        try:
            nca = B.Nca(str(path), keys, off=offset, size=size)
        except AssertionError:
            continue
        if nca.nca_size != program['bytes'] or nca.title_id != TITLE_ID:
            nca.f.close()
            continue
        check = H.check_program(nca, program)
        if check['cnmt_match']:
            return (nca, application, check)
        check.update({'exact_container_identity': False, 'acceptance_requires': 'Matching official-update NCA CNMT hash and its merged resource IVFC chains', 'base_distribution_flag': nca.hdr[516], 'base_key_generation': nca.crypt_type, 'base_key_generation2': nca.crypto_type2})
        return (nca, application, check)
    raise ValueError("No XCI program matches this title's CNMT hash")

def export_sources():
    xci, = GAME.glob('*.xci')
    update_path, = GAME.glob('*.nsp')
    keys = B.load_keys(_ptp_config.value('input_49a19e02dd'))
    base, application, base_check = open_xci(xci, keys)
    update = None
    try:
        assert application['title_id'] == TITLE_ID
        bi, = [i for i in range(4) if base.fsh[i][3] == 3]
        base_section = B.pick_romfs_reader(base, bi)
        update, metadata, update_check = open_package(update_path, keys, 'update')
        assert update_check['cnmt_match'], 'A repacked base requires an exact official update'
        assert metadata['kind'] == 129 and metadata['related_id'] == TITLE_ID
        assert metadata['title_id'] == application['related_id']
        assert metadata['version'] == 131072 and update.title_id == TITLE_ID
        ui, = [i for i in range(4) if update.fsh[i][4] == 4]
        patch = H.Patch(update, ui, base_section)
        levels = [struct.unpack_from('<QQI', update.fsh[ui], 24 + i * 24) for i in range(6)]
        assert patch.romfs == levels[-1][0]
        view = H.Romfs(patch.vread, levels, update.fsh[ui][200:232])
        files, _ = parse_romfs(view)
        save(REPORT / '实际更新RomFS目录.json', [{'name': name, 'size': size} for name, _, size in files])
        extracted = []
        for name, offset, size in files:
            filename = Path(name).name
            dependency = filename == 'boot.lua' or filename.startswith(('lua.', 'static~', 'script.', 'script~', 'font.', 'layout.', 'layout~'))
            ui_asset = filename.endswith(('.nxonnx32.bea', '.nxonnx32.jaJP.bea')) and (not filename.startswith(('texture~', 'static~', 'script.', 'script~', 'font.', 'lua.')))
            if not dependency and (not ui_asset):
                continue
            relative = Path(name)
            assert not relative.is_absolute() and '..' not in relative.parts
            target = ROOT / ('original_romfs' if dependency else 'original_ui_romfs') / relative
            assert not target.exists(), f'Inspect partial export: {target}'
            data = view.read(offset, size)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
            extracted.append({'name': name, 'size': size, 'sha256': hashlib.sha256(data).hexdigest(), 'kind': 'dependency' if dependency else 'ui'})
        manifest = {'title_id': f'{TITLE_ID:016X}', 'base_version': application['version'], 'update_version': metadata['version'], 'base_program_hash': base_check, 'update_program_hash': update_check, 'effective_file_count': len(files), 'relocations': len(patch.relocs), 'subsections': len(patch.subs), 'verified_ivfc_blocks': len(view.checked), 'verified_ivfc_hash_blocks': len(view.hash_checked), 'selected_resources': extracted, 'base_exact_cnmt_hash_match': base_check['cnmt_match'], 'update_exact_cnmt_hash_match': True, 'exported_resource_integrity': 'PASS: official-update merged-IVFC chains', 'base_identity_note': "Base ciphertext mismatch retained; no claim of original-container identity. Every exported resource is authenticated by the exact official update's merged IVFC tree.", 'runtime_tested': False}
        save(REPORT / '原版与更新合并资源核验.json', manifest)
        return manifest
    finally:
        base.f.close()
        if update is not None:
            update.f.close()

def main():
    assert not (ROOT / 'baseline_patch').exists()
    progress('开始只读核对制裁院篇输入，保留原版XCI/更新NSP/旧成品；独立暂存专属译库与旧补丁。')
    baseline = stage_zip(PATCH, ROOT / 'baseline_patch')
    donor = stage_zip(DONOR, ROOT / 'donor')
    save(REPORT / '现有补丁与译库身份.json', {'baseline_patch': baseline, 'donor': donor})
    save(REPORT / '原始安装包身份.json', {'files': [identity(p) for p in sorted(GAME.iterdir()) if p.is_file()]})
    progress('已记录本体XCI/更新NSP/旧补丁/译库身份；正核验本作CNMT、Program NCA哈希及更新合并资源。')
    manifest = export_sources()
    for label, package_path in (('original', ROOT / 'original_romfs/Archive/font.nxonnx32.jaJP.bea'), ('baseline', ROOT / f'baseline_patch/atmosphere/contents/{TITLE_ID:016X}/romfs/Archive/font.nxonnx32.jaJP.bea')):
        data = package_path.read_bytes()
        for member in bezel.members(data):
            path = ROOT / (label + '_font_members') / Path(member[0]).name
            path.parent.mkdir(exist_ok=True)
            with path.open('xb') as stream:
                stream.write(bezel.unpack(data, member))
    progress(f"制裁院篇独立输入核验完成：Title ID {TITLE_ID:016X}、更新131072，已读资源IVFC链通过；解出{len(manifest['selected_resources'])}项文本/字体/界面依赖，准备按本册路线提取与补译。")
    print(json.dumps({'status': 'PASS', 'title_id': f'{TITLE_ID:016X}', 'resources': len(manifest['selected_resources']), 'verified_blocks': manifest['verified_ivfc_blocks']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
