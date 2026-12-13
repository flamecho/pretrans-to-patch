"""Extract the supplied Kamisama Rojiura 1.1 native text into one flat reading TXT.

No game or installer is executed. Run with --work, --evidence and --text; all
delivery targets must be new. Original members and selectors remain in evidence.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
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
SKILL = Path(_ptp_config.value('input_c91ce1b7c3'))
sys.path.insert(0, str(SKILL / 'scripts/extraction'))
from _lib.taskforce_text import parse, reading_text
from _lib.safeio import write_new, safe_destination
from dx4_read import DX4, sha

def file_hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def jbytes(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode('utf8')

def lines_bytes(rows):
    return b''.join(((json.dumps(row, ensure_ascii=False) + '\n').encode('utf8') for row in rows))

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--evidence', type=Path, required=True)
    ap.add_argument('--text', type=Path, required=True)
    args = ap.parse_args()
    work, evidence, output = (args.work.resolve(), args.evidence.resolve(), args.text.resolve())
    if output.exists() or evidence.exists():
        raise FileExistsError('New output/evidence paths required')
    effective = work / 'install_update11/app'
    config = (effective / 'taskforce.xml').read_bytes()
    config_text = config.decode('cp932', 'strict')
    setting_match = re.search('<setting\\s+file="([^"]+)"', config_text)
    assert setting_match and setting_match[1].lower() == 'system\\settings2.xml'
    system = work / 'full_base_install/app/kamisama1/System.bin'
    with DX4(system) as archive:
        settings = archive.read('Settings2.xml')
        settings_entry = next((e for e in archive.entries if e['name'].lower() == 'settings2.xml'))
    settings_text = settings.decode('utf8', 'strict')
    root = ET.fromstring('<root>' + re.sub('^<\\?xml[^>]*\\?>', '', settings_text) + '</root>')
    order = [element.text.replace('\\', '/') for element in root.findall('./script/scenario')]
    name_conf = root.find('./name')
    assert name_conf is not None and name_conf.attrib['mark'] == '○'
    plate = {p.attrib['name']: p.attrib['file'] for p in name_conf.findall('./plate')}
    aliases = {}
    for key, path in plate.items():
        if key != 'アズミ' and path.casefold() == plate['アズミ'].casefold():
            aliases[key] = 'アズミ'
    exe_path = effective / 'Taskforce2.exe'
    exe = exe_path.read_bytes()
    registry = {s.decode('ascii').casefold() for s in re.findall(b'[A-Z_]{2,}\\0', exe[2918368:2919388])}
    registry = {s.rstrip('\x00') for s in registry} | {'return', 'macro', 'endmacro', 'endm', 'se', 'bgm'}
    native = {}
    manifests = []
    diff = []
    sources = []
    for version in ['install_base', 'install_update11']:
        for carrier in ['Script.bin', 'Script2.bin']:
            path = work / version / 'app/kamisama1' / carrier
            source = dict(selector=f'{version}/app/kamisama1/{carrier}', path=str(path), bytes=path.stat().st_size, sha256=file_hash(path))
            sources.append(source)
            with DX4(path) as archive:
                carrier_info = dict(**source, header=archive.header, padding=archive.padding, members=[])
                for entry in archive.entries:
                    data = archive.read(entry['name'])
                    identity = f"{version}/{carrier}/{entry['name']}"
                    native[identity] = data
                    member = dict(**entry, selector=identity, sha256=sha(data))
                    carrier_info['members'].append(member)
                manifests.append(carrier_info)
    for carrier in ['Script.bin', 'Script2.bin']:
        for key, old in native.items():
            prefix = f'install_base/{carrier}/'
            if not key.startswith(prefix):
                continue
            member = key[len(prefix):]
            new = native[f'install_update11/{carrier}/{member}']
            if old != new:
                diff.append(dict(carrier=carrier, member=member, before_sha256=sha(old), after_sha256=sha(new), diff=list(difflib.unified_diff(old.decode('cp932').splitlines(), new.decode('cp932').splitlines(), n=2))))
    records, ledger, edges, choices, excluded, rows, file_stats = ([], [], [], [], [], [], [])
    for scenario in order:
        folder, member = scenario.split('/', 1)
        carrier = folder + '.bin'
        key = f'install_update11/{carrier}/{member}'
        data = native[key]
        if carrier == 'Script.bin':
            decoded = data.decode('cp932', 'strict')
            excluded.append(dict(selector=key, role='resource_definition', sha256=sha(data), bytes=len(data), physical_lines=len(decoded.splitlines())))
            continue
        source_lines, messages = parse(data, name_mark=name_conf.attrib['mark'], commands=registry)
        for line in source_lines:
            ledger.append(dict(selector=f'{key}@0x{line.offset:x}', member=member, line=line.number, offset=line.offset, length=len(line.raw), raw_sha256=sha(line.raw), role=line.role))
            if line.role in ['command', 'assignment', 'macro_call']:
                t = line.text.strip()
                if re.search('(?i)\\b(?:goto|gosub)\\s+', t) or t.lower() == 'return':
                    edges.append(dict(member=member, line=line.number, offset=line.offset, statement=t, raw_sha256=sha(line.raw)))
                if re.match('(?i)(?:gbaseselect(?:_custom)?|addselect|getselect)\\b', t):
                    choices.append(dict(member=member, line=line.number, offset=line.offset, statement=t, images=re.findall('"([^"\\r\\n]+)"', t), role='image_choice_reference'))
                if re.match('(?i)(?:scenetitle|scene|addscenedata)\\b', t):
                    excluded.append(dict(selector=f'{key}@0x{line.offset:x}', role='scene_title_or_gallery_metadata', raw_sha256=sha(line.raw), statement=t))
        start = len(rows) + 1
        count = collections.Counter()
        for msg in messages:
            text = reading_text(msg, aliases=aliases, remove_control='＠')
            rec = dataclasses.asdict(msg)
            rec.update(dict(id=f'{key}@0x{msg.offset:x}', source_member=member, source_carrier=carrier, source_version='1.1', source_member_sha256=sha(data), output_line=len(rows) + 1, speaker_display=aliases.get(msg.speaker_key, msg.speaker_key), reading=text, native_control_count=sum((s.count('＠') for s in msg.text_lines)), kind='speaker_message' if msg.speaker_key else 'narration'))
            records.append(rec)
            rows.append(text)
            count[rec['kind']] += 1
        file_stats.append(dict(member=member, physical_lines=len(source_lines), messages=len(messages), output_start=start if messages else None, output_end=len(rows) if messages else None, counts=dict(count), line_roles=dict(collections.Counter((l.role for l in source_lines)))))
    inventory = []
    for path in sorted((work / 'full_base_install/app/kamisama1').glob('*.bin')):
        with DX4(path) as archive:
            entry_list = archive.entries
            group = dict(carrier=path.name, header=archive.header, members=len(entry_list), extensions=dict(collections.Counter((Path(e['name']).suffix.lower() for e in entry_list))), text_candidates=[e for e in entry_list if Path(e['name']).suffix.lower() in {'.txt', '.def', '.xml', '.lua', '.ks', '.scr', '.csv', '.ini', '.json'}])
            inventory.append(group)
    output_bytes = b'\xef\xbb\xbf' + ('\n'.join(rows) + '\n').encode('utf8')
    stats = dict(version='1.1', format='Taskforce2 / DXArchive v4 / CP932 text messages', output=str(output), output_sha256=sha(output_bytes), bytes=len(output_bytes), rows=len(rows), characters=sum((len(s) for s in rows)), kind_counts=dict(collections.Counter((r['kind'] for r in records))), input_scenarios=len(order), narrative_scenarios=sum((bool(f['messages']) for f in file_stats)), speaker_keys=len({r['speaker_key'] for r in records if r['speaker_key']}), aliases=aliases, alias_messages=sum((r['speaker_key'] in aliases for r in records)), removed_at_marks=sum((r['native_control_count'] for r in records)), multiple_at_messages=sum((r['native_control_count'] > 1 for r in records)), trailing_ascii_layout_preserved=sum((s != s.rstrip(' \t') for r in records for s in r['text_lines'])), physical_body_lines=sum((len(r['text_lines']) for r in records)), image_choice_statements=len(choices), choice_image_paths=len({x.casefold() for c in choices for x in c['images']}), files=file_stats)
    payloads = {'records.jsonl': lines_bytes(records), 'source_lines.jsonl': lines_bytes(ledger), 'source_manifest.json': jbytes(sources), 'member_manifest.json': jbytes(manifests), 'stats.json': jbytes(stats), 'version_diff.json': jbytes(diff), 'control_edges.json': jbytes(edges), 'image_choices.json': jbytes(choices), 'excluded_metadata.json': jbytes(excluded), 'carrier_inventory.json': jbytes(inventory), 'reading_layout.json': jbytes(dict(pages=[], mode='single', unit='one native message token per row', order='active settings order, then source order; alternate branches retained once', text_sha256=sha(output_bytes))), 'active_settings.xml': settings, 'settings_source.json': jbytes(dict(path=str(system), entry=settings_entry, sha256=sha(settings))), 'names.json': jbytes(dict(mark=name_conf.attrib['mark'], plates=plate, aliases=aliases))}
    for identity, data in native.items():
        payloads['members/' + identity] = data
    for relative, data in payloads.items():
        write_new(safe_destination(evidence, relative), data)
    write_new(output, output_bytes)
    print(json.dumps({k: v for k, v in stats.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
