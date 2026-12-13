"""Register the user's supplied official 1.0.2 update without starting Eden."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import configparser
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from deploy_eden_ready_repairs import checked_child, digest
from prepare_shini import B, cnmt
WORK = Path(__file__).resolve().parents[1]
SOURCE = WORK / _ptp_config.value('input_c784767e72')
TITLE = '0100AFA01750C000'

def main():
    for executable in ('eden.exe', 'eden-cli.exe'):
        process = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {executable}', '/FO', 'CSV', '/NH'], capture_output=True, check=True)
        assert ('"' + executable + '"').encode() not in process.stdout.lower(), 'Eden is running'
    profile = Path(os.environ['APPDATA']) / 'eden'
    config_path = profile / 'config/qt-config.ini'
    original_config = config_path.read_bytes()
    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.read_string(original_config.decode('utf-8-sig'))
    nand = Path(ini['Data%20Storage']['nand_directory']).resolve()
    assert nand == (profile / 'nand').resolve()
    registered = nand / 'user/Contents/registered'
    keys = B.load_keys(str(WORK / _ptp_config.value('credentials_51dc03c86d')))
    eden_keys = B.load_keys(str(profile / _ptp_config.value('credentials_8f6cac8445')))
    assert keys['header_key'] == eden_keys['header_key']
    update, = [p for p in SOURCE.glob('*.nsp') if '[0100AFA01750C800]' in p.name]
    base, = [p for p in SOURCE.glob('*.nsp') if '[0100AFA01750C000]' in p.name]
    entries = {name: (offset, size) for name, offset, size in B.pfs0_list(str(update))}
    meta_name, = [n for n in entries if n.endswith('.cnmt.nca')]
    info = cnmt(update, entries[meta_name][0], keys)
    assert info['kind'] == 129 and info['version'] == 131072
    assert info['title_id'] == int(TITLE, 16) + 2048 and info['related_id'] == int(TITLE, 16)
    stamp = datetime.now().astimezone().strftime('%Y%m%d_%H%M%S')
    session = WORK / '_eden_patch_backups' / (stamp + '_ShiniSetup')
    session.mkdir(parents=True, exist_ok=False)
    stage = session / 'verified_update'
    stage.mkdir()
    journal = session / 'setup.json'
    report = {'created_at': datetime.now().astimezone().isoformat(), 'title_id': TITLE, 'official_update': '1.0.2', 'update_version': 131072, 'runtime_tested': False, 'backup_directory': str(session), 'source_update': str(update), 'registered_files': [], 'key_values_logged': False}
    save = lambda: journal.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    content = []
    with update.open('rb') as stream:
        offset, size = entries[meta_name]
        stream.seek(offset)
        blob = stream.read(size)
        identifier = meta_name.split('.')[0]
        checksum = hashlib.sha256(blob).hexdigest()
        assert checksum.startswith(identifier)
        source = stage / (identifier + '.nca')
        source.write_bytes(blob)
        content.append((identifier, source, checksum, size, 'metadata'))
        for record in info['contents']:
            if record['kind'] == 6:
                continue
            offset, size = entries[record['id'] + '.nca']
            assert size == record['bytes']
            stream.seek(offset)
            target = stage / (record['id'] + '.nca')
            with target.open('xb') as output:
                remaining = size
                checksum = hashlib.sha256()
                while remaining:
                    data = stream.read(min(4 << 20, remaining))
                    assert data
                    output.write(data)
                    checksum.update(data)
                    remaining -= len(data)
            assert checksum.hexdigest() == record['sha256']
            content.append((record['id'], target, record['sha256'], size, record['kind']))
    keys_path = profile / _ptp_config.value('credentials_2d92ae6971')
    original_keys = keys_path.read_bytes() if keys_path.exists() else b''
    existing = {}
    for path in (profile / 'keys').glob(_ptp_config.value('credentials_fb3f498e9c')):
        existing.update(B.load_keys(str(path)))
    additions = []
    for archive in (base, update):
        _, offset, size = next((row for row in B.pfs0_list(str(archive)) if row[0].endswith('.tik')))
        with archive.open('rb') as stream:
            stream.seek(offset)
            ticket = stream.read(size)
        assert ticket[641] == 0
        rights = ticket[672:688].hex()
        value = ticket[384:400].hex()
        assert int(rights[:16], 16) in (int(TITLE, 16), int(TITLE, 16) + 2048)
        if rights in existing:
            assert existing[rights].lower() == value
        else:
            additions.append(f'{rights} = {value}')
    (session / 'qt-config.ini').write_bytes(original_config)
    if keys_path.exists():
        (session / _ptp_config.value('credentials_169a6cb896')).write_bytes(original_keys)
    text = original_config.decode('utf-8-sig')
    newline = '\r\n' if '\r\n' in text else '\n'
    lines = text.splitlines()
    scan_path = SOURCE.as_posix()
    matched = any((re.match('Paths\\\\gamedirs\\\\\\d+\\\\path=', line) and line.split('=', 1)[1].replace('\\', '/').casefold() == scan_path.casefold() for line in lines))
    if not matched:
        size_index, = [i for i, line in enumerate(lines) if line.startswith('Paths\\gamedirs\\size=')]
        index = int(lines[size_index].split('=', 1)[1]) + 1
        pattern = re.compile('^(Paths\\\\gamedirs\\\\)(\\d+)(\\\\.*)$')
        for i, line in enumerate(lines):
            match = pattern.match(line)
            if match and int(match[2]) >= index:
                lines[i] = match[1] + str(int(match[2]) + 1) + match[3]
        lines[size_index] = f'Paths\\gamedirs\\size={index}'
        begin = lines.index('[UI]') + 1
        end = next((i for i in range(begin, len(lines)) if lines[i].startswith('[')), len(lines))
        prefix = f'Paths\\gamedirs\\{index}\\'
        lines[end:end] = [prefix + 'path=' + scan_path, prefix + 'deep_scan\\default=true', prefix + 'deep_scan=false', prefix + 'expanded\\default=true', prefix + 'expanded=true']
    new_config = (newline.join(lines) + newline).encode('utf-8')
    if original_config.startswith(b'\xef\xbb\xbf'):
        new_config = b'\xef\xbb\xbf' + new_config
    report.update(game_scan_folder=scan_path, ticket_entries_added=len(additions), status='staged')
    save()
    for identifier, source, checksum, size, kind in content:
        bucket = '000000' + hashlib.sha256(bytes.fromhex(identifier)).digest()[:1].hex().upper()
        destination = registered / bucket / (identifier + '.nca')
        checked_child(destination, registered)
        if destination.exists():
            assert digest(destination) == checksum
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            checked_child(source, session)
            source.rename(destination)
        assert destination.stat().st_size == size and digest(destination) == checksum
        report['registered_files'].append({'path': str(destination), 'sha256': checksum, 'bytes': size, 'kind': kind})
        save()
    assert (keys_path.read_bytes() if keys_path.exists() else b'') == original_keys
    if additions:
        separator = b'\r\n' if b'\r\n' in original_keys else b'\n'
        leading = separator if original_keys and (not original_keys.endswith(b'\n')) else b''
        keys_path.write_bytes(original_keys + leading + separator.join((line.encode('ascii') for line in additions)) + separator)
    assert config_path.read_bytes() == original_config
    if not matched:
        config_path.write_bytes(new_config)
    registered_meta = next((Path(row['path']) for row in report['registered_files'] if row['kind'] == 'metadata'))
    assert cnmt(registered_meta, 0, eden_keys) == info
    report.update(status='registered_verified', completed_at=datetime.now().astimezone().isoformat())
    save()
    record = WORK / '解析报告' / ('Eden_死神更新配置_' + stamp + '.json')
    record.write_bytes(journal.read_bytes())
    print(json.dumps({'report': str(record), 'official_update': '1.0.2', 'registered_files': len(content), 'game_scan_folder': scan_path, 'runtime_tested': False}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
