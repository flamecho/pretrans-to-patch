"""Extract QuinRose KAG display records and conservatively match donor rows."""
from pathlib import Path
from collections import Counter, defaultdict
import csv
import hashlib
import json
import re
import sqlite3
import unicodedata
WORK = Path(__file__).resolve().parent
SRC = WORK / 'native_extract'
DONOR = WORK / 'donor.sqlite'
OUT = WORK / 'text_audit'
MESSAGE = re.compile('\\[message\\b([^\\]]*)\\](.*?)\\[/message\\]', re.S | re.I)
SELECT = re.compile('\\[(?:select|selectcom|link)\\b([^\\]]*)\\]', re.I)
ATTR = re.compile('\\b([\\w-]+)\\s*=\\s*(?:\\"([^\\"]*)\\"|\'([^\']*)\'|([^\\s\\]]+))')
MACRO = re.compile('\\[(firstname|familyname)\\]', re.I)
FORMATTING = re.compile('\\[/?(?:br|f|ruby|rb|rt|r|i|b|u)\\b[^\\]]*\\]', re.I)
CONTROL = re.compile('\\[[^\\]]+\\]')
VISIBLE_JA = re.compile('[\\u3040-\\u30ff\\u3400-\\u9fff\\uf900-\\ufaff]')

def decode(data):
    if data.startswith((b'\xff\xfe', b'\xfe\xff')):
        return data.decode('utf-16')
    try:
        return data.decode('cp932')
    except UnicodeDecodeError:
        return data.decode('utf-8')

def byte_offset(original, text, position):
    if original.startswith(b'\xff\xfe'):
        return 2 + len(text[:position].encode('utf-16le'))
    if original.startswith(b'\xfe\xff'):
        return 2 + len(text[:position].encode('utf-16be'))
    try:
        original.decode('cp932')
        encoding = 'cp932'
    except UnicodeDecodeError:
        encoding = 'utf-8'
    return len(text[:position].encode(encoding))

def attrs(text):
    return {m.group(1).lower(): next((g for g in m.groups()[1:] if g is not None), '') for m in ATTR.finditer(text)}

def flatten(text):
    text = FORMATTING.sub('', text)
    text = re.sub('^\\s*;[^\\r\\n]*', '', text, flags=re.M)
    return text.replace('\r', '').replace('\n', '').replace('\t', '').strip()

def normalized(text, default_names=False, tight=False):
    text = unicodedata.normalize('NFC', text)
    if default_names:
        text = MACRO.sub(lambda m: '⟦GIVEN⟧' if m.group(1).lower() == 'firstname' else '⟦FAMILY⟧', text)
        text = text.replace('アリス', '⟦GIVEN⟧').replace('リデル', '⟦FAMILY⟧')
    text = text.translate(str.maketrans({'\u3000': ' ', '\xa0': ' '}))
    text = re.sub('\\s+', ' ' if not tight else '', text).strip()
    return text

def string_digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def read_donor():
    con = sqlite3.connect(DONOR)
    records = con.execute('SELECT id,source,machineTrans,origin FROM artificialtrans ORDER BY id').fetchall()
    con.close()
    index = defaultdict(list)
    for row_id, source, machine, origin in records:
        try:
            value = json.loads(machine or '{}')
        except json.JSONDecodeError:
            value = {}
        zh = value.get('rengong') if isinstance(value, dict) else None
        if not isinstance(source, str) or not isinstance(zh, str) or (not zh.strip()):
            continue
        row = {'id': row_id, 'source': source, 'translation': zh, 'origin': origin}
        for mode in (False, True):
            for tight in (False, True):
                key = normalized(source, default_names=mode, tight=tight)
                if key:
                    index[mode, tight, key].append(row)
    return (len(records), index)

def safe_candidate(rows):
    by_translation = defaultdict(list)
    for row in rows:
        by_translation[row['translation']].append(row)
    if len(by_translation) != 1:
        return (None, 'conflicting_donor_translations')
    return (next(iter(by_translation.values()))[0], 'exact_unique_text_candidate')

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    db_count, donor = read_donor()
    records, summary = ([], Counter())
    scripts = sorted((SRC / 'scenario').glob('*.ks'))
    for file_index, path in enumerate(scripts):
        original = path.read_bytes()
        text = decode(original)
        if '�' in text or '�' in text.replace('\ufeff', ''):
            summary['script_decode_replacement_character'] += 1
        found = []
        for message_index, match in enumerate(MESSAGE.finditer(text)):
            body = match.group(2)
            plain = flatten(body)
            if not plain:
                continue
            found.append({'kind': 'body', 'record_index': message_index, 'source_offset_chars': match.start(), 'source_offset_bytes': byte_offset(original, text, match.start()), 'control': match.group(1), 'body_raw': body, 'source': plain, 'macro_sequence': MACRO.findall(body)})
        for choice_index, match in enumerate(SELECT.finditer(text)):
            properties = attrs(match.group(1))
            target = properties.get('word', properties.get('text'))
            if not target:
                continue
            found.append({'kind': 'choice', 'record_index': choice_index, 'source_offset_chars': match.start(), 'source_offset_bytes': byte_offset(original, text, match.start()), 'control': match.group(0), 'body_raw': target, 'source': target, 'macro_sequence': MACRO.findall(target)})
        found.sort(key=lambda row: row['source_offset_chars'])
        for local_index, row in enumerate(found):
            row['member'] = path.relative_to(SRC).as_posix()
            row['member_index'] = file_index
            row['id'] = f"{file_index:03d}:{local_index:05d}:{row['source_offset_chars']:08X}"
            row['source_sha256'] = string_digest(row['source'])
            candidate = None
            for mode, tight in ((False, False), (True, False), (False, True), (True, True)):
                key = normalized(row['source'], default_names=mode, tight=tight)
                rows = donor.get((mode, tight, key), [])
                if rows:
                    candidate, method = safe_candidate(rows)
                    if candidate:
                        row['donor_id'] = candidate['id']
                        row['translation_candidate'] = candidate['translation']
                        row['donor_source'] = candidate['source']
                        row['match_method'] = method + ('_nameaware' if mode else '') + ('_whitespace_compact' if tight else '')
                        if row['macro_sequence']:
                            donor_macros = MACRO.findall(candidate['translation'])
                            row['donor_macro_sequence'] = donor_macros
                            row['macro_contract_safe'] = [x.lower() for x in donor_macros] == [x.lower() for x in row['macro_sequence']]
                            if not row['macro_contract_safe']:
                                row['status'] = 'manual_name_macro_review'
                        break
                    row['match_method'] = method
                    row['donor_conflicts'] = [{'id': r['id'], 'translation': r['translation']} for r in rows[:6]]
                    break
            if 'translation_candidate' not in row:
                row['status'] = 'unmatched_needs_context_translation'
            elif row.get('status') != 'manual_name_macro_review':
                row['status'] = 'candidate_context_review_required'
            if row.get('status') == 'candidate_context_review_required':
                row['macro_contract_safe'] = True
            summary[row['status']] += 1
            summary[row['kind'] + '_records'] += 1
            records.append(row)
    (OUT / 'display_records.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8')
    report = {'source_archive_entries': db_count, 'source_entries_with_rengong_translation': len({r['id'] for rows in donor.values() for r in rows}), 'scenario_files': len(scripts), 'display_records': len(records), 'summary': dict(summary), 'physical_source_japanese_characters': len(set(''.join((r['source'] for r in records)))), 'macro_values_preserved_as_tokens': True, 'image_contained_text_included': False, 'donor_notice': 'DeepSeek-V4.1-Flash machine translation, unproofread; rengong field is not proof of proofreading.', 'translation_api_called': False, 'line_wrapping_performed': False, 'patch_production_started': False, 'database': str(DONOR), 'records_file': str(OUT / 'display_records.jsonl')}
    (OUT / 'match_summary.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
