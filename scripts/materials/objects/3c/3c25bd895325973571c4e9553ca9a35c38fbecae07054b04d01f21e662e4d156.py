"""Read-only intake of this title's exact source and existing Chinese package."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import struct
import sys
import unicodedata
import zipfile
ROOT = Path(_ptp_config.value('input_c9e9402184'))
WORK = ROOT / _ptp_config.value('input_c1fe3bfd45')
REPORT = ROOT / '解析报告/[NS-JP]数乱digit_补译字体排版_20261206'
XCI = Path(_ptp_config.value('input_a4fac6fde1'))
PATCH = next(Path(_ptp_config.value('input_2c83ec324e')).glob('*数乱digit*v1.0.0*.zip'))
DONOR = Path(_ptp_config.value('input_9b67c9bfef'))
sys.path.insert(0, str(ROOT / 'tools'))
from digit_scd import decompress_lzs, iter_commands, parse_container, parse_message

def sha_file(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def normalized(source):
    return ''.join((c for c in unicodedata.normalize('NFKC', source) if not c.isspace()))

def messages(data):
    plain = decompress_lzs(data)
    _, start, count = parse_container(plain)
    commands = list(iter_commands(plain[start:start + count]))
    found = []
    for offset, _, op, payload in commands:
        if op not in (16, 17):
            continue
        m = parse_message(payload)
        found.append({'offset': offset, 'opcode': op, 'speaker': m['speaker'], 'name': m['name'].decode('utf-8').rstrip('\x00'), 'text': m['text'].decode('utf-8').rstrip('\x00'), 'padding': m['padding'].hex()})
    return (found, [op for _, _, op, _ in commands])

def main():
    REPORT.mkdir(parents=True, exist_ok=True)
    original_records, patch_records = ([], [])
    stats = Counter()
    original_opcodes = Counter()
    runtime_members = []
    with zipfile.ZipFile(DONOR) as donor:
        donor_entries = [{'name': n.filename, 'bytes': n.file_size} for n in donor.infolist()]
        notices = {}
        for n in donor.infolist():
            if n.file_size < 100000 and (not n.filename.endswith('.sqlite')):
                raw = donor.read(n, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
                for enc in ('utf-8-sig', 'gb18030', 'cp932'):
                    try:
                        notices[n.filename] = raw.decode(enc)
                        break
                    except UnicodeDecodeError:
                        pass
        db_name = next((n.filename for n in donor.infolist() if n.filename.endswith('.sqlite')))
        raw_db = donor.read(db_name, pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
        db = sqlite3.connect(':memory:')
        db.deserialize(raw_db)
        rows = db.execute("select source, json_extract(machineTrans, '$.rengong') from artificialtrans").fetchall()
    donor_map = {}
    for jp, zh in rows:
        if isinstance(zh, str) and zh:
            donor_map.setdefault(normalized(jp), set()).add(zh)
    donor_stats = Counter()
    with zipfile.ZipFile(PATCH) as patch:
        names = patch.namelist()
        assert len(names) == len(set(names)), 'Duplicate ZIP members'
        assert patch.testzip() is None, 'ZIP CRC failure'
        source_scripts = sorted((WORK / 'romfs/Data/SCD').glob('*.lzs'))
        for number, path in enumerate(source_scripts, 1):
            member = f'atmosphere/contents/01009a60205de000/romfs/Data/SCD/{path.name}'
            old, ops = messages(path.read_bytes())
            new, patch_ops = messages(patch.read(member))
            assert ops == patch_ops, path
            assert len(old) == len(new), path
            original_opcodes.update(ops)
            for a, b in zip(old, new, strict=True):
                identity = {'file': path.name, 'ordinal': len(original_records)}
                original_records.append({**identity, **a})
                patch_records.append({**identity, **b})
                stats[f"opcode_{a['opcode']:02x}"] += 1
                if a['opcode'] != 16:
                    continue
                stats['source_dynamic_names'] += a['text'].count('&')
                stats['patch_dynamic_names'] += b['text'].count('&')
                stats['name_fields_nonempty'] += bool(b['name'])
                stats['patch_soft_wraps'] += b['text'].count('\\')
                stats['source_soft_wraps'] += a['text'].count('\\')
                stats['max_patch_rows'] = max(stats['max_patch_rows'], b['text'].count('\\') + 1)
                source = a['text'].replace('#', '').replace('&', '紘可').replace('\\', '').strip()
                candidates = donor_map.get(normalized(source), set())
                donor_stats['unique_normalized_candidate' if len(candidates) == 1 else 'ambiguous' if candidates else 'no_candidate'] += 1
            if number % 70 == 0:
                print(f'Read-only script pair verification {number}/{len(source_scripts)}', flush=True)
        for info in patch.infolist():
            if info.filename.startswith('atmosphere/'):
                runtime_members.append({'path': info.filename, 'bytes': info.file_size})
            elif info.file_size < 2000000:
                out = WORK / 'baseline_notes' / info.filename
                assert out.resolve().is_relative_to((WORK / 'baseline_notes').resolve())
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(patch.read(info))
    required = set('零崎纮可紘数乱digitIdea Factory Co., Ltd.')
    names_required = set('零崎纮可')
    for record in patch_records:
        if record['opcode'] == 16:
            required.update(record['text'].replace('&', '纮可').replace('#', '').replace('\\', ''))
            required.update(record['name'].replace('&', '纮可'))
            names_required.update(record['name'].replace('&', '纮可'))
    from digit_ui_zh import UI_TRANSLATIONS
    required.update(''.join(UI_TRANSLATIONS.values()))
    required.difference_update('\x00\r\n')
    names_required.difference_update('\x00\r\n')
    (WORK / 'required_characters.txt').write_text(''.join(sorted(required)) + '\n', encoding='utf-8')
    (WORK / 'required_name_characters.txt').write_text(''.join(sorted(names_required)) + '\n', encoding='utf-8')
    for label, records in (('source', original_records), ('baseline', patch_records)):
        with gzip.open(WORK / f'{label}_messages.json.gz', 'wt', encoding='utf-8', compresslevel=9) as stream:
            json.dump(records, stream, ensure_ascii=False)
    result = {'status': 'SOURCE_AND_BASELINE_READ_ONLY_INTAKE_COMPLETE_FONT_PREVIEW_PENDING', 'recorded_at': datetime.now().astimezone().isoformat(), 'source': {'path': str(XCI), 'bytes': XCI.stat().st_size, 'sha256': sha_file(XCI)}, 'baseline': {'path': str(PATCH), 'bytes': PATCH.stat().st_size, 'sha256': sha_file(PATCH), 'crc_checked': True, 'members': len(names), 'runtime_members': runtime_members}, 'donor': {'path': str(DONOR), 'bytes': DONOR.stat().st_size, 'sha256': sha_file(DONOR), 'entries': donor_entries, 'notices': notices, 'rows': len(rows), 'normalized_candidate_counts': dict(donor_stats), 'note': 'Candidate matching only; no translation was automatically reapplied. Read supplied provenance before describing rengong as human translation.'}, 'scripts': len(source_scripts), 'message_statistics': dict(stats), 'source_opcode_counts': {f'0x{k:02X}': v for k, v in sorted(original_opcodes.items())}, 'native_build_id': (WORK / 'exefs/main').read_bytes()[64:96].hex(), 'initial_required_characters': len(required), 'initial_name_characters': len(names_required), 'runtime_tested': False, 'original_game_and_existing_patch_modified': False, 'known_followups': ['Trace native font selection and draw-size overrides', 'Complete native UI strings inventory', 'Review matching candidates in context', 'Freeze wording before semantic wrap revision']}
    save(REPORT / 'source-baseline-intake.json', result)
    print(json.dumps({k: result[k] for k in ('status', 'source', 'scripts', 'message_statistics', 'initial_required_characters', 'initial_name_characters', 'native_build_id')}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
