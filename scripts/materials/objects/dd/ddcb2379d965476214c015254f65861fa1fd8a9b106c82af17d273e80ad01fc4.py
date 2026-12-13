"""Read-only intake and provisional text inventory for Hyakki PSP ULJM06184.

No patch production or changes to the source ISO/database are performed here.
MESSAGE/control display semantics still require the title's native consumers.
"""
from __future__ import annotations
import _ptp_source_config_cef921c101 as _ptp_config
import collections
import hashlib
import importlib.util
import json
import re
import sqlite3
import struct
from datetime import datetime
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
REPORT = Path(_ptp_config.value('input_31494f3284'))
ORIGINAL_ISO = Path(_ptp_config.value('input_ed74ab6ede'))
DONOR_DB = WORK / 'translation_database' / '百鬼夜行～怪談ロマンス～.sqlite'
CPK_HELPER = Path(_ptp_config.value('input_fcd35e92dd'))
PROGRESS = Path(_ptp_config.value('input_2079a7334c'))

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def save_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def save_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf-8')

def progress(message: str) -> None:
    timestamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with PROGRESS.open('a', encoding='utf-8') as output:
        output.write(f'\n- {timestamp}《百鬼夜行 ～怪談ロマンス～》PSP：{message}\n')
    with (REPORT / '进度.md').open('a', encoding='utf-8') as output:
        output.write(f'\n- {timestamp} {message}\n')

def load_cpk():
    spec = importlib.util.spec_from_file_location('hyakki_verified_cpk_helper', CPK_HELPER)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module

def active_line(line: str) -> str:
    """Remove a real line comment, respecting quoted tag arguments."""
    quote = None
    for index, character in enumerate(line):
        if character in ('"', "'"):
            if quote == character:
                quote = None
            elif quote is None:
                quote = character
        elif character == ';' and quote is None:
            return line[:index].strip(' \t')
    return line.strip(' \t')

def parse_tag(text: str):
    if not text.startswith('['):
        return None
    quote = None
    close = None
    for index, character in enumerate(text[1:], 1):
        if character in ('"', "'"):
            if quote == character:
                quote = None
            elif quote is None:
                quote = character
        elif character == ']' and quote is None:
            close = index
            break
    if close is None or text[close + 1:].strip():
        return None
    inner = text[1:close].strip()
    match = re.match('(/?[A-Za-z0-9_]+)(.*)\\Z', inner, re.S)
    if match is None:
        return None
    kind, tail = match.groups()
    attrs = {}
    attr_pattern = re.compile('(\\w+)\\s*=\\s*(?:"([^"]*)"|\'([^\']*)\'|([^\\s\\]]+))')
    consumed = 0
    for attribute in attr_pattern.finditer(tail):
        if tail[consumed:attribute.start()].strip():
            return None
        name, *values = attribute.groups()
        attrs[name.lower()] = next((value for value in values if value is not None))
        consumed = attribute.end()
    if tail[consumed:].strip():
        return None
    return (kind.upper(), attrs)

def parse_script(blob: bytes, file: str, member_id: int) -> tuple[list[dict], list[dict]]:
    text = blob.decode('cp932', errors='strict')
    physical = text.splitlines(keepends=True)
    events = []
    issues = []
    message = None
    offset = 0
    label = None
    for line_number, raw in enumerate(physical, 1):
        length = len(raw.encode('cp932'))
        line = raw.rstrip('\r\n')
        active = active_line(line).rstrip('\x1a')
        tag = parse_tag(active)
        source = {'member_id': member_id, 'file': file, 'line': line_number, 'byte_offset': offset, 'byte_length': length, 'label': label}
        if message is not None:
            if tag and tag[0] == '/' + message['kind']:
                message['end_line'] = line_number
                message['end_offset'] = offset + length
                message['raw_text'] = '\n'.join((part['text'] for part in message['parts']))
                message['physical_flat_text'] = ''.join((part['text'] for part in message['parts']))
                events.append(message)
                message = None
            elif active:
                message['parts'].append({'text': active, **source})
        elif not active:
            pass
        elif active.startswith('*'):
            label = active.split()[0]
            events.append({'kind': 'LABEL', 'value': label, **source})
        elif tag:
            kind, attrs = tag
            if kind in ('MESSAGE', 'BACKLOG'):
                message = {'kind': kind, 'attrs': attrs, 'parts': [], **source}
            else:
                events.append({'kind': kind, 'attrs': attrs, **source})
                if kind.startswith('/'):
                    issues.append({'issue': 'orphan closing command', 'kind': kind, **source})
        else:
            issues.append({'issue': 'unclassified outside block', 'raw': active, **source})
        offset += length
    assert offset == len(blob), (file, offset, len(blob))
    if message is not None:
        issues.append({'issue': 'unterminated block', 'message': message})
    return (events, issues)

def read_akb(blob: bytes) -> dict:
    assert blob[:4] == b'AKB\x00'
    header = struct.unpack_from('<11I', blob)
    _, directories, files, labels, strings, *_ = header
    assert 44 + directories * 8 + files * 40 + labels * 16 == strings
    records = []
    for index in range(files):
        values = struct.unpack_from('<10I', blob, 44 + directories * 8 + index * 40)
        ptr = strings + values[1]
        end = blob.index(0, ptr)
        records.append({'index': index, 'name': blob[ptr:end].decode('cp932') + '.ks', 'values': list(values)})
    return {'header': list(header), 'records': records, 'field_warning': "File record fields require title-specific proof. Slot 8 is not this title's MESSAGE count."}

def normalize_candidate(text: str) -> str:
    """Conservative candidate lookup only; never substitutes or edits source text."""
    return re.sub('\\s+', '', text.replace('[br]', '').replace('[BR]', ''))

def main() -> None:
    REPORT.mkdir(parents=True, exist_ok=True)
    cpk_module = load_cpk()
    source = WORK / 'iso_extract' / 'DATA0.cpk'
    cpk = cpk_module.CPK(str(source))
    selected = []
    scripts = []
    non_script = []
    for entry in cpk.entries:
        name = entry.get('name') or ''
        suffix = Path(name).suffix.lower()
        if suffix not in {'.ks', '.fnt', '.akb', '.nmb', '.csv', '.hdg'}:
            continue
        payload = cpk.raw(entry)
        assert len(payload) == entry['ExtractSize'], (name, len(payload), entry['ExtractSize'])
        target = WORK / 'native_members' / f"{entry['id']:05d}" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(payload)
        else:
            assert target.read_bytes() == payload, f'Refuse to overwrite changed extraction: {target}'
        metadata = {'id': entry['id'], 'name': name, 'offset': entry['offset'], 'packed_size': entry['FileSize'], 'size': len(payload), 'sha256': sha256(payload), 'path': str(target)}
        selected.append(metadata)
        if suffix == '.ks':
            events, issues = parse_script(payload, name, entry['id'])
            scripts.append({'metadata': metadata, 'events': events, 'issues': issues})
        else:
            non_script.append(metadata)
    cpk.f.close()
    save_json(REPORT / 'selected_members_by_id.json', selected)
    akb_meta = next((x for x in non_script if x['name'].lower() == 'kslist.akb'))
    akb = read_akb(Path(akb_meta['path']).read_bytes())
    assert collections.Counter((x['name'].lower() for x in akb['records'])) == collections.Counter((x['metadata']['name'].lower() for x in scripts))
    save_json(REPORT / 'akb_index_by_record.json', akb)
    conn = sqlite3.connect(f'file:{DONOR_DB.as_posix()}?mode=ro', uri=True)
    donor_rows = []
    by_exact = collections.defaultdict(list)
    by_normal = collections.defaultdict(list)
    for record_id, source_text, machine_trans, origin in conn.execute('SELECT id,source,machineTrans,origin FROM artificialtrans ORDER BY id'):
        parsed = json.loads(machine_trans)
        row = {'id': record_id, 'source': source_text, 'translation': parsed.get('rengong', ''), 'origin': origin}
        donor_rows.append(row)
        by_exact[source_text].append(row)
        by_normal[normalize_candidate(source_text)].append(row)
    conn.close()
    save_jsonl(REPORT / 'donor_rows.jsonl', donor_rows)
    extraction = []
    all_events = []
    all_issues = []
    by_kind = collections.Counter()
    controls = collections.Counter()
    for script in scripts:
        for event in script['events']:
            all_events.append(event)
            if event['kind'] not in {'MESSAGE', 'BACKLOG', 'SELECT'}:
                continue
            if event['kind'] in {'MESSAGE', 'BACKLOG'}:
                text = event['physical_flat_text']
                kind = event['kind'].lower()
            else:
                text = event['attrs'].get('word', '')
                kind = 'choice' if text else 'graphic_or_dynamic_select'
            row = {'kind': kind, 'source': event['file'], 'member_id': event['member_id'], 'line': event['line'], 'byte_offset': event['byte_offset'], 'label': event['label'], 'attrs': event['attrs'], 'raw_text': text, 'scope_review': 'development_test' if event['file'].lower().startswith('test') or event['file'].lower() == 'mini_test.ks' else 'game_script_candidate'}
            candidates = by_exact.get(text, [])
            if candidates:
                match_type = 'exact'
            else:
                candidates = by_normal.get(normalize_candidate(text), []) if text else []
                match_type = 'whitespace_and_br_normalized' if candidates else 'unmatched'
            row['donor_match_type'] = match_type
            row['donor_candidates'] = [{'id': c['id'], 'source': c['source'], 'translation': c['translation']} for c in candidates]
            row['reviewed'] = False
            extraction.append(row)
            by_kind[kind] += 1
            controls.update(re.findall('\\[[^\\]]*\\]', text))
        all_issues.extend(script['issues'])
    match_stats = collections.Counter((row['donor_match_type'] for row in extraction if row['kind'] in {'message', 'choice'}))
    unmatched = [row for row in extraction if row['kind'] in {'message', 'choice'} and (not row['donor_candidates'])]
    save_jsonl(REPORT / 'script_events.jsonl', all_events)
    save_jsonl(REPORT / 'text_inventory_candidates.jsonl', extraction)
    save_jsonl(REPORT / 'unmatched_text_candidates.jsonl', unmatched)
    save_json(REPORT / 'source_text_inventory_summary.json', {'script_records': len(scripts), 'unique_script_names': len({x['metadata']['name'].lower() for x in scripts}), 'akb_script_records': len(akb['records']), 'exact_index_name_multiset_match': True, 'event_count': len(all_events), 'by_kind': dict(by_kind), 'donor_rows': len(donor_rows), 'candidate_match_stats': dict(match_stats), 'unmatched_count': len(unmatched), 'ambiguous_candidates': sum((len(row['donor_candidates']) > 1 for row in extraction)), 'inline_control_occurrences': dict(controls), 'parser_issues': all_issues, 'donor_provenance': 'Archive note states Deepseek-V3-250324 machine translation, unproofread; rengong is the storage key, not proof of human authorship.', 'license_in_archive': 'CC BY-NC-ND 4.0; retained verbatim. No external publication performed.', 'match_review_state': 'Provisional candidates only; no donor translation has been approved or written into game resources.', 'runtime_tested': False})
    repertoire = set()
    for row in donor_rows:
        repertoire.update(row['source'])
        repertoire.update(row['translation'])
    for row in extraction:
        repertoire.update(re.sub('\\[[^\\]]*\\]', '', row['raw_text']))
        repertoire.update(row['attrs'].get('name', ''))
    repertoire.difference_update('\r\n\t')
    (REPORT / 'preview_conservative_repertoire.txt').write_text(''.join(sorted(repertoire)), encoding='utf-8')
    progress(f"按条目ID保存{len(selected)}个正文/表/字库成员；AKB与CPK的126条脚本记录名称多集完全一致（125个不同名称）。候选提取{by_kind['message']}条MESSAGE与{by_kind['choice']}个文字选项，译库{len(donor_rows)}条；候选匹配{dict(match_stats)}，尚待语义审核。仅做只读提取/预览准备，无补丁写回，runtime_tested:false。")
    print(json.dumps({'script_records': len(scripts), 'by_kind': dict(by_kind), 'candidate_match_stats': dict(match_stats), 'unmatched': len(unmatched), 'parser_issues': len(all_issues), 'repertoire': len(repertoire)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
