"""Resolve original default/custom voice lanes without hard-coding variable names."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter
import difflib
import json
from pathlib import Path
import re
from audit_beasts import NAME, clean
FULL = '尤莉娅'
NICK = '尤莉'
FULL_ALIASES = tuple(dict.fromkeys((FULL, '尤莉亚', '尤丽娅', '尤利娅', '尤利亚')))
NICK_ALIASES = ('尤莉', '尤丽', '尤利')
ALIAS = re.compile('|'.join((re.escape(s) for s in sorted(set(FULL_ALIASES + NICK_ALIASES), key=len, reverse=True))))
SOURCE_NAME = re.compile('#Name\\[([12])\\]|ユーリア|ユーリ')
REFERENCES = _ptp_config.value('references_f7d79f846a')
CN_REF = _ptp_config.value('cn_ref_e23c532137')
COMPLEX = _ptp_config.value('text_mapping_13e2c70881')

def once(text, old, new):
    assert text.count(old) == 1, (text, old, new)
    return text.replace(old, new, 1)

def canon(text):
    return text.replace('ユーリア', '<FULL>').replace('ユーリ', '<NICK>')

def core(text):
    text = canon(text).replace('<FULL>', '').replace('<NICK>', '')
    for word in REFERENCES:
        text = text.replace(word, '')
    return re.sub('[\\W_]+', '', text)

def edits(source, target):
    a, b = (canon(source), canon(target))
    return [(a[i:j], b[k:l]) for kind, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if kind != 'equal']

def replace_reference(text, old, new):
    full = '<FULL>' in old
    nick = '<NICK>' in old
    assert full or nick, (old, new)
    aliases = list(ALIAS.finditer(text))
    preferred = [m for m in aliases if (m[0] in FULL_ALIASES) == full]
    found = preferred or aliases
    if not found:
        return text
    match = found[0]
    start, end = match.span()
    value = ''
    if new:
        assert new in CN_REF, (old, new)
        value = CN_REF[new]
        if any((mark in old for mark in ('さま', '殿下', '王女'))) or new in ('彼女', 'お前', '君', '王女殿下', '姫さま'):
            honor = re.match('(?:公主殿下|女王陛下|殿下|陛下|大人|公主)', text[end:])
            if honor:
                end += len(honor[0])
    elif start > 0 and text[start - 1] == '，':
        start -= 1
    elif end < len(text) and text[end] == '，':
        end += 1
    return text[:start] + value + text[end:]

def adapt(row, records, index, events):
    source = clean(''.join((r[1] for r in records)))
    target = row['translation']
    changes = edits(row['source'], source)
    initial = target
    if index in COMPLEX:
        assert core(row['source']) != core(source), (index, source)
        for old, new in COMPLEX[index]:
            target = once(target, old, new)
        method = 'Reviewed source wording variation; localized only changed address, pronoun or interjection'
    else:
        assert core(row['source']) == core(source), (index, changes)
        for old, new in changes:
            if '<FULL>' in old or '<NICK>' in old:
                target = replace_reference(target, old, new.strip('、。！？!？\u3000'))
            elif (old, new) == ('王女', ''):
                target = once(target, '公主' if '公主' in target else '王女', '')
        method = 'Source-equivalent address/reference adaptation from supplied human primary wording'
    events.append({'archive': row['archive'], 'file': row['file'], 'offset': records[0][0], 'kind': method, 'primary_source': row['source'], 'alternate_source': source, 'provided_primary': initial, 'target': target, 'source_edits': changes})
    return target

def restore_names(row, records, text, events):
    raw = ''.join((r[1] for r in records))
    ids = NAME.findall(raw)
    assert not re.search('[\\x00-\\x1f\\u200b]', text), (row['file'], text)
    if not ids:
        return text
    references = list(SOURCE_NAME.finditer(raw))
    names = list(ALIAS.finditer(text))
    assert len(names) == len(references), (row['archive'], row['file'], records[0][0], raw, text, ids, len(names), len(references))
    chunks = []
    last = 0
    for source, match in zip(references, names):
        chunks.append(text[last:match.start()])
        slot = source[1]
        chunks.append(f'#Name[{slot}]' if slot else match[0])
        last = match.end()
        if slot and (slot == '1' and match[0] != FULL or (slot == '2' and match[0] != NICK)):
            events.append({'archive': row['archive'], 'file': row['file'], 'offset': records[0][0], 'kind': 'Restore exact source name slot from supplied alternate spelling or called form', 'provided_name': match[0], 'slot': slot})
    chunks.append(text[last:])
    target = ''.join(chunks)
    assert NAME.findall(target) == ids
    return target

def resolve(work):
    report = json.loads((work / 'translation_audit.json').read_text('utf-8'))
    assert report['unmatched'] == 0 and report['database_sha256'] == '59d1ab5f357f3e765687dd43071583250e5e044a65ee84c7840ac53df1cee4ca'
    rows = [json.loads(s) for s in (work / 'aligned_rows.jsonl').open(encoding='utf-8')]
    missing = json.loads((work / 'variant_unmatched.json').read_text('utf-8'))
    assert len(missing) == 218
    indexes = {(r['archive'], r['file'], r['records'][0][0]): i for i, r in enumerate(missing)}
    events = []
    errors = []
    stats = Counter()
    complex_seen = set()
    for row in rows:
        try:
            row['native_translation'] = restore_names(row, row['records'], row['translation'], events)
        except Exception as error:
            errors.append({'file': row['file'], 'offset': row['records'][0][0], 'stage': 'primary names', 'error': repr(error)})
            continue
        resolved = []
        for records, provided in zip(row['alternates'], row['alternate_translations']):
            key = (row['archive'], row['file'], records[0][0])
            index = indexes.get(key)
            try:
                if provided is None:
                    assert index is not None
                    if index in COMPLEX:
                        complex_seen.add(index)
                    target = adapt(row, records, index, events)
                    stats['adapted_alternates'] += 1
                else:
                    target = provided
                    stats['provided_alternates'] += 1
                resolved.append(restore_names(row, records, target, events))
            except Exception as error:
                errors.append({'archive': row['archive'], 'file': row['file'], 'offset': records[0][0], 'index': index, 'stage': 'alternate', 'error': repr(error)})
        row['native_alternates'] = resolved
    (work / 'variant_resolution_errors.json').write_text(json.dumps(errors, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'variant_adaptations.json').write_text(json.dumps(events, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Variant resolution', dict(stats), 'errors', len(errors), 'complex reviewed', len(complex_seen), flush=True)
    for error in errors[:18]:
        print(error, flush=True)
    assert not errors and complex_seen == set(COMPLEX)
    assert stats['adapted_alternates'] == 218 and stats['provided_alternates'] == 580
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    report.update(alternate_unmatched=0, alternate_resolution=dict(stats), variant_event_counts=dict(Counter((e['kind'] for e in events))))
    (work / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    resolve(p.parse_args().work)
