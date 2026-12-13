"""Read the supplied Gakuen 1.1 resources into one flat Japanese reading TXT.

Static archive reads only. New output/evidence paths are required.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import collections
import dataclasses
import difflib
import hashlib
import json
import re
import sys
import xml.etree.ElementTree as ET
SKILL = Path(_ptp_config.value('input_99ded457c9'))
sys.path.insert(0, str(SKILL / 'scripts/extraction'))
from _lib.taskforce_text import parse, reading_text
from _lib.safeio import write_new, safe_destination
from dx4_read import DX4, sha

def file_hash(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def jb(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf8')

def jl(rows):
    return b''.join(((json.dumps(r, ensure_ascii=False) + '\n').encode('utf8') for r in rows))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--evidence', type=Path, required=True)
    ap.add_argument('--text', type=Path, required=True)
    args = ap.parse_args()
    w, ev, out = (args.work.resolve(), args.evidence.resolve(), args.text.resolve())
    if ev.exists() or out.exists():
        raise FileExistsError('New evidence and TXT paths required')
    app = w / 'install_update11/app'
    config = (app / 'taskforce.xml').read_bytes()
    setting = re.search('<setting\\s+file="([^"]+)"', config.decode('cp932'))
    assert setting and setting[1].lower() == 'system\\settings.xml'
    system = w / 'install_base/app/kamisama1/System.bin'
    with DX4(system) as arc:
        settings = arc.read('Settings.xml')
    root = ET.fromstring('<root>' + re.sub('^<\\?xml[^>]*\\?>', '', settings.decode('utf8')) + '</root>')
    scenarios = [e.text.replace('\\', '/') for e in root.findall('./script/scenario')]
    assert len(set(scenarios)) == len(scenarios)
    name = root.find('./name')
    mark = name.attrib['mark']
    assert mark == '○'
    plates = {p.attrib['name']: p.attrib['file'] for p in name.findall('./plate')}
    aliases = _ptp_config.value('aliases_5b533f4f7f')
    for original, visible in aliases.items():
        assert plates[original].casefold() == plates[visible].casefold()
    native_evidence = json.loads((w / 'native_evidence.json').read_text(encoding='utf8'))
    assert file_hash(app / 'Taskforce2.exe') == native_evidence['exe_sha256']
    commands = native_evidence['command_registry']['commands']
    native, manifests, source_manifest = ({}, [], [])
    payloads = {}
    for version in ['install_base', 'install_update11']:
        path = w / version / 'app/kamisama1/Script.bin'
        source = dict(selector=f'{version}/app/kamisama1/Script.bin', path=str(path), bytes=path.stat().st_size, sha256=file_hash(path))
        source_manifest.append(source)
        with DX4(path) as arc:
            info = dict(**source, header=arc.header, padding=arc.padding, members=[])
            for entry in arc.entries:
                data = arc.read(entry['name'])
                selector = f"{version}/Script.bin/{entry['name']}"
                native[selector] = data
                info['members'].append(dict(**entry, selector=selector, sha256=sha(data)))
                payloads['members/' + selector] = data
            manifests.append(info)
    loaded = {s.split('/', 1)[1] for s in scenarios}
    for manifest in manifests:
        assert loaded == {e['name'] for e in manifest['members']}
    version_diff, text_diff = ([], [])
    for scenario in scenarios:
        folder, member = scenario.split('/', 1)
        assert folder == 'Script'
        old = native[f'install_base/Script.bin/{member}']
        new = native[f'install_update11/Script.bin/{member}']
        if old == new:
            continue
        version_diff.append(dict(member=member, before_sha256=sha(old), after_sha256=sha(new), diff=list(difflib.unified_diff(old.decode('cp932').splitlines(), new.decode('cp932').splitlines(), n=2))))
        old_msgs = parse(old, name_mark=mark, commands=commands)[1]
        new_msgs = parse(new, name_mark=mark, commands=commands)[1]
        assert len(old_msgs) == len(new_msgs)
        for index, (a, b) in enumerate(zip(old_msgs, new_msgs), 1):
            ra = reading_text(a, aliases=aliases, remove_control='＠')
            rb = reading_text(b, aliases=aliases, remove_control='＠')
            if ra != rb:
                text_diff.append(dict(member=member, message_ordinal=index, before_offset=a.offset, after_offset=b.offset, before=ra, after=rb))
    records, ledger, excluded, edges, choices, quoted, stats_files, rows = ([], [], [], [], [], [], [], [])
    for scenario in scenarios:
        member = scenario.split('/', 1)[1]
        key = f'install_update11/Script.bin/{member}'
        data = native[key]
        lines, messages = parse(data, name_mark=mark, commands=commands)
        for line in lines:
            ledger.append(dict(selector=f'{key}@0x{line.offset:x}', member=member, line=line.number, offset=line.offset, length=len(line.raw), raw_sha256=sha(line.raw), role=line.role))
            if line.role not in ['command', 'assignment', 'macro_call']:
                continue
            t = line.text.strip()
            identity = dict(member=member, line=line.number, offset=line.offset, statement=t, raw_sha256=sha(line.raw))
            if re.search('(?i)\\b(?:goto|gosub)\\s+', t) or t.lower() == 'return':
                edges.append(identity)
            if re.match('(?i)(?:gbaseselect(?:_custom)?|addselect|getselect|gselect|select|input)\\b', t):
                choices.append(dict(**identity, strings=re.findall('"([^"\\r\\n]*)"', t)))
            if re.match('(?i)(?:scenetitle|scene|addscenedata)\\b', t):
                excluded.append(dict(**identity, role='scene_or_gallery_metadata'))
            fields = re.findall('"([^"\\r\\n]*)"', t)
            if fields:
                quoted.append(dict(**identity, fields=fields))
        start = len(rows) + 1
        counts = collections.Counter()
        for message in messages:
            rec = dataclasses.asdict(message)
            rec.update(id=f'{key}@0x{message.offset:x}', source_member=member, source_carrier='Script.bin', source_version='1.1', source_member_sha256=sha(data), speaker_display=aliases.get(message.speaker_key, message.speaker_key), native_control_count=sum((s.count('＠') for s in message.text_lines)), kind='speaker_message' if message.speaker_key else 'narration')
            if member == 'debug.txt':
                assert message.text_lines == ('デバッグモード',)
                excluded.append(dict(**rec, role='debug_message'))
                continue
            text = reading_text(message, aliases=aliases, remove_control='＠')
            rec.update(output_line=len(rows) + 1, reading=text)
            records.append(rec)
            rows.append(text)
            counts[rec['kind']] += 1
        stats_files.append(dict(member=member, physical_lines=len(lines), native_messages=len(messages), included_messages=sum(counts.values()), counts=dict(counts), output_start=start if counts else None, output_end=len(rows) if counts else None, line_roles=dict(collections.Counter((l.role for l in lines)))))
    inventory, auxiliary = ([], [])
    text_ext = {'.txt', '.def', '.xml', '.lua', '.ks', '.scr', '.csv', '.ini', '.json', '.xls'}
    for path in sorted((w / 'install_base/app/kamisama1').glob('*.bin')):
        with DX4(path) as arc:
            candidates = [e for e in arc.entries if Path(e['name']).suffix.lower() in text_ext]
            inventory.append(dict(carrier=path.name, sha256=file_hash(path), header=arc.header, members=len(arc.entries), extensions=dict(collections.Counter((Path(e['name']).suffix.lower() for e in arc.entries))), text_candidates=candidates))
            if path.name == 'Script.bin':
                continue
            for e in candidates:
                data = arc.read(e['name'])
                ext = Path(e['name']).suffix.lower()
                role = 'active_configuration' if e['name'] == 'Settings.xml' else 'inactive_configuration' if e['name'] == 'Settings2.xml' else 'sound_effect_spreadsheet' if ext == '.xls' else 'media_coordinate_reference'
                encoding = None
                for candidate in ['utf-8-sig', 'cp932']:
                    try:
                        decoded = data.decode(candidate)
                        encoding = candidate
                        break
                    except UnicodeDecodeError:
                        pass
                auxiliary.append(dict(carrier=path.name, member=e['name'], bytes=len(data), sha256=sha(data), role=role, encoding=encoding, preview=decoded[:300] if encoding and ext != '.xls' else None))
                payloads[f"auxiliary/{path.name}/{e['name']}"] = data
    output = b'\xef\xbb\xbf' + ('\n'.join(rows) + '\n').encode('utf8')
    stats = dict(version='1.1', format='Taskforce2 / DXArchive v4 / CP932 native message blocks', output=str(out), output_sha256=sha(output), rows=len(rows), bytes=len(output), characters=sum(map(len, rows)), kind_counts=dict(collections.Counter((r['kind'] for r in records))), input_scenarios=len(scenarios), narrative_scenarios=sum((f['included_messages'] > 0 for f in stats_files)), physical_lines=len(ledger), physical_line_roles=dict(collections.Counter((l['role'] for l in ledger))), physical_body_lines=sum((len(r['text_lines']) for r in records)), speaker_keys=len({r['speaker_key'] for r in records if r['speaker_key']}), unconfigured_speakers=sorted({r['speaker_key'] for r in records if r['speaker_key'] and r['speaker_key'] not in plates}), aliases=aliases, alias_messages=sum((r['speaker_key'] in aliases for r in records)), removed_at_marks=sum((r['native_control_count'] for r in records)), multiple_at_messages=sum((r['native_control_count'] > 1 for r in records)), trailing_ascii_layout_preserved=sum((s != s.rstrip(' \t') for r in records for s in r['text_lines'])), image_choice_statements=len(choices), choice_image_paths=len({s.casefold() for c in choices for s in c['strings']}), changed_members=len(version_diff), changed_reading_messages=len(text_diff), files=stats_files)
    payloads.update({'stats.json': jb(stats), 'records.jsonl': jl(records), 'source_lines.jsonl': jl(ledger), 'source_manifest.json': jb(source_manifest), 'member_manifest.json': jb(manifests), 'version_diff.json': jb(version_diff), 'version_message_diff.json': jb(text_diff), 'control_edges.json': jb(edges), 'image_choices.json': jb(choices), 'quoted_command_fields.json': jb(quoted), 'excluded_metadata.json': jb(excluded), 'carrier_inventory.json': jb(inventory), 'auxiliary_member_audit.json': jb(auxiliary), 'active_settings.xml': settings, 'native_evidence.json': jb(native_evidence), 'names.json': jb(dict(mark=mark, plates=plates, aliases=aliases, observed=sorted({r['speaker_key'] for r in records if r['speaker_key']}))), 'reading_layout.json': jb(dict(mode='single', pages=[], unit='one native message token per row', order='active settings order, then stored source order; branches once', excluded_messages=['debug.txt: デバッグモード'], text_sha256=sha(output))), 'native_disassembly.txt': (w / 'native_disassembly.txt').read_bytes(), 'effective/taskforce.xml': config, 'effective/Taskforce2.exe': (app / 'Taskforce2.exe').read_bytes(), 'nameplates/azumi.png': (w / 'azumi.png').read_bytes(), 'nameplates/seito_a.png': (w / 'seito_a.png').read_bytes()})
    identities = []
    paths = [Path(_ptp_config.value('input_5e0380f006')), w / 'outer/[JP]神様(仮) 学園騒乱編/KAMISAMA1.ISO', w / 'outer/[JP]神様(仮) 学園騒乱編/补丁/gakuen_update11.exe', app / 'Taskforce2.exe', system]
    for path in paths:
        identities.append(dict(path=str(path), bytes=path.stat().st_size, sha256=file_hash(path)))
    payloads['source_identity.json'] = jb(identities)
    for relative, data in payloads.items():
        write_new(safe_destination(ev, relative), data)
    write_new(out, output)
    print(json.dumps({k: v for k, v in stats.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
