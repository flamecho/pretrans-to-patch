"""Register the supplied Vinculum update and its source folder without booting Eden."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from deploy_eden_ready_repairs import WORK, checked_child, digest
sys.path.insert(0, _ptp_config.value('input_6c42f23d64'))
import bktr_romfs as B
from _lib.hoshioji_romfs import cnmt

def main():
    for exe in ('eden.exe', 'eden-cli.exe'):
        result = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {exe}', '/FO', 'CSV', '/NH'], check=True, capture_output=True)
        if ('"' + exe + '"').encode() in result.stdout.lower():
            raise RuntimeError('Eden is running')
    folder = Path(_ptp_config.value('input_fe8a6c77e1'))
    update = folder / 'Iris_School_of_Wizardry_-Vinculum_Hearts-_[0100AD300B786800][v262144].nsp'
    base = folder / 'Iris_School_of_Wizardry_Vinculum_Hearts [v0].nsp'
    profile = Path(os.environ['APPDATA']) / 'eden'
    registered = profile / 'nand/user/Contents/registered'
    stamp = datetime.now().astimezone().strftime('%Y%m%d_%H%M%S')
    session = WORK / '_eden_patch_backups' / (stamp + '_VinculumSetup')
    session.mkdir(parents=True, exist_ok=False)
    workkeys = B.load_keys(str(WORK / _ptp_config.value('credentials_658aa0b676')))
    edenkeys = B.load_keys(str(profile / _ptp_config.value('credentials_c9e2fc405a')))
    assert workkeys['header_key'] == edenkeys['header_key']
    assert workkeys['titlekek_04'] == edenkeys['titlekek_04']
    report = {'created_at': datetime.now().astimezone().isoformat(), 'runtime_tested': False, 'title_id': '0100AD300B786000', 'update_version': 262144, 'source_update': str(update), 'backup_directory': str(session), 'registered_files': [], 'delta_fragment_ids_skipped': [], 'key_values_logged': False}
    journal = session / 'setup.json'

    def save():
        journal.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    entries = {name: (offset, size) for name, offset, size in B.pfs0_list(str(update))}
    meta_name, = [n for n in entries if n.endswith('.cnmt.nca')]
    info = cnmt(update, entries[meta_name][0], workkeys)
    assert info['kind'] == 129 and info['version'] == 262144
    assert info['title_id'] == 72248015900403712
    assert info['related_id'] == 72248015900401664
    staged = session / 'verified_update'
    staged.mkdir()
    install = []
    with update.open('rb') as stream:
        meta_off, meta_size = entries[meta_name]
        stream.seek(meta_off)
        meta_data = stream.read(meta_size)
        meta_id = meta_name.split('.')[0]
        meta_hash = hashlib.sha256(meta_data).hexdigest()
        assert meta_hash.startswith(meta_id)
        target = staged / (meta_id + '.nca')
        target.write_bytes(meta_data)
        install.append((meta_id, target, meta_hash, meta_size, 'metadata'))
        for record in info['contents']:
            name = record['id'] + '.nca'
            offset, size = entries[name]
            assert size == record['bytes']
            stream.seek(offset)
            h = hashlib.sha256()
            target = staged / name
            output = target.open('xb') if record['kind'] != 6 else None
            try:
                remaining = size
                while remaining:
                    data = stream.read(min(4 << 20, remaining))
                    assert data, 'Short NSP payload'
                    h.update(data)
                    if output:
                        output.write(data)
                    remaining -= len(data)
            finally:
                if output:
                    output.close()
            assert h.hexdigest() == record['sha256']
            assert h.hexdigest().startswith(record['id'])
            if record['kind'] == 6:
                report['delta_fragment_ids_skipped'].append(record['id'])
            else:
                install.append((record['id'], target, record['sha256'], size, record['kind']))
    additions = []
    for source in (base, update):
        table = B.pfs0_list(str(source))
        _, offset, size = next((e for e in table if e[0].endswith('.tik')))
        with source.open('rb') as stream:
            stream.seek(offset)
            ticket = stream.read(size)
        assert ticket[641] == 0, 'Expected common ticket'
        rights = ticket[672:688].hex()
        assert int(rights[:16], 16) in (72248015900401664, 72248015900403712)
        additions.append((rights, ticket[384:400].hex()))
    keys_path = profile / _ptp_config.value('credentials_7c223d4686')
    keys_before = keys_path.read_bytes() if keys_path.exists() else b''
    keys_text = keys_before.decode('utf-8-sig')
    existing = {}
    for p in (profile / 'keys').glob(_ptp_config.value('credentials_6ae2372b38')):
        existing.update(B.load_keys(str(p)))
    keylines = []
    for rights, value in additions:
        if rights in existing:
            assert existing[rights].lower() == value
        else:
            keylines.append(f'{rights} = {value}')
    config = profile / 'config/qt-config.ini'
    config_before = config.read_bytes()
    text = config_before.decode('utf-8-sig')
    newline = '\r\n' if '\r\n' in text else '\n'
    lines = text.splitlines()
    scan_path = folder.as_posix()
    matches = [line for line in lines if re.match('Paths\\\\gamedirs\\\\\\d+\\\\path=', line) and line.split('=', 1)[1].replace('\\', '/').casefold() == scan_path.casefold()]
    assert not matches, 'Folder already configured; re-read its active index before continuing'
    size_index, = [i for i, line in enumerate(lines) if line.startswith('Paths\\gamedirs\\size=')]
    old_size = int(lines[size_index].split('=', 1)[1])
    new_index = old_size + 1
    pattern = re.compile('^(Paths\\\\gamedirs\\\\)(\\d+)(\\\\.*)$')
    for i, line in enumerate(lines):
        match = pattern.match(line)
        if match and int(match[2]) >= new_index:
            lines[i] = match[1] + str(int(match[2]) + 1) + match[3]
    lines[size_index] = f'Paths\\gamedirs\\size={new_index}'
    prefix = f'Paths\\gamedirs\\{new_index}\\'
    ui_start = lines.index('[UI]') + 1
    ui_end = next((i for i in range(ui_start, len(lines)) if lines[i].startswith('[')), len(lines))
    lines[ui_end:ui_end] = [prefix + 'path=' + scan_path, prefix + 'deep_scan\\default=true', prefix + 'deep_scan=false', prefix + 'expanded\\default=true', prefix + 'expanded=true']
    config_after = (newline.join(lines) + newline).encode('utf-8')
    if config_before.startswith(b'\xef\xbb\xbf'):
        config_after = b'\xef\xbb\xbf' + config_after
    (session / 'qt-config.ini').write_bytes(config_before)
    if keys_path.exists():
        (session / _ptp_config.value('credentials_a5a457cd31')).write_bytes(keys_before)
    report['game_scan_folder'] = scan_path
    report['game_scan_index'] = new_index
    report['backup_global_config'] = str(session / 'qt-config.ini')
    report['keys_added_from_supplied_tickets'] = len(keylines)
    save()
    for nca_id, source, sha, size, kind in install:
        bucket = f'000000{hashlib.sha256(bytes.fromhex(nca_id)).digest()[0]:02X}'
        target = registered / bucket / (nca_id + '.nca')
        checked_child(target, registered)
        assert not target.exists(), f'Unexpected existing content: {target}'
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
        assert target.stat().st_size == size and digest(target) == sha
        report['registered_files'].append({'path': str(target), 'sha256': sha, 'bytes': size, 'kind': kind})
        save()
    assert keys_path.read_bytes() == keys_before
    if keylines:
        key_newline = '\r\n' if '\r\n' in keys_text else '\n'
        updated_keys = keys_before + ((key_newline if keys_before and (not keys_before.endswith(b'\n')) else '') + key_newline.join(keylines) + key_newline).encode('ascii')
        keys_path.write_bytes(updated_keys)
    assert config.read_bytes() == config_before
    config.write_bytes(config_after)
    newkeys = B.load_keys(str(keys_path))
    for rights, value in additions:
        assert newkeys.get(rights, existing.get(rights)) == value
    installed_meta, = [r for r in report['registered_files'] if r['kind'] == 'metadata']
    assert cnmt(Path(installed_meta['path']), 0, edenkeys) == info
    report['status'] = 'ready_for_user_runtime_test'
    report['completed_at'] = datetime.now().astimezone().isoformat()
    save()
    dest = WORK / '解析报告' / f'Eden_Vinculum测试准备_{stamp}.json'
    dest.write_bytes(journal.read_bytes())
    print(json.dumps({'status': report['status'], 'registered_files': len(install), 'official_update_version': info['version'], 'game_scan_folder': scan_path, 'game_scan_index': new_index, 'report': str(dest)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
