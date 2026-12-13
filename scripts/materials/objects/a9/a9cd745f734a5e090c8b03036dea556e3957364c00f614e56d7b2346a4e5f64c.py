"""Recover native Beasts message lanes, waits, titles and visible choice arguments."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from audit_mouju import E
from prepare_bws_translation import translation_table, norm
from build_bws_patch import CPK
from stcm_typed_rewrite import u
PROFILE = {'STORY_01': {'body': 302848, 'wait': 304136, 'name': 304392, 'variant': 194744, 'choice': 63664, 'title': 8940}, 'STORY_02': {'body': 308740, 'wait': 310028, 'name': 310284, 'variant': 197880, 'choice': 66340, 'title': 9084}}
NAMES = {1: 'ユーリア', 2: 'ユーリ'}
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
NAME = re.compile('#Name\\[([12])\\]')

def clean(text):
    return MACRO.sub('', NAME.sub(lambda m: NAMES[int(m[1])], text)).strip()

def text_record(raw, off, n, index, role='BODY'):
    field = u(raw, off + 12 + 12 * index)
    size = u(raw, off + 8)
    if field >= 1073741824:
        return None
    assert off + 12 + 12 * n <= field and field + 16 <= off + size, (off, index, field)
    kind, words, one, length = (u(raw, field + 4 * i) for i in range(4))
    assert kind == 0 and one == 1 and (length == words * 4) and (field + 16 + length <= off + size)
    data = raw[field + 16:field + 16 + length]
    end = data.index(0)
    assert not any(data[end:])
    text = data[:end].decode('utf-8')
    assert all((ord(c) >= 32 for c in text)), (off, index, text)
    return [field, text, n, role, off]

def frames(path, profile):
    raw = path.read_bytes()
    recs = E.walk(path)
    out = []
    main = []
    alt = []
    has_variant = False

    def flush(reason):
        nonlocal has_variant
        if main:
            source = clean(''.join((r[1] for r in main)))
            if source:
                out.append({'kind': 'B', 'source': source, 'records': list(main), 'alternates': [list(alt)] if has_variant else [], 'boundary': reason})
        main.clear()
        alt.clear()
        has_variant = False
    for off, op, n, size, ss in recs:
        if op == profile['body'] and n == 1:
            r = text_record(raw, off, n, 0)
            if r is not None:
                if main and main[-1][4] + u(raw, main[-1][4] + 8) != off:
                    flush('noncontiguous_message')
                main.append(r)
                alt.append(r)
        elif op == profile['variant'] and n == 8:
            if main and main[-1][4] + u(raw, main[-1][4] + 8) != off:
                flush('noncontiguous_message')
            primary = [text_record(raw, off, n, j) for j in (1, 2, 3)]
            secondary = [text_record(raw, off, n, j) for j in (5, 6, 7)]
            assert all((r is not None for r in primary + secondary))
            main.extend(primary)
            alt.extend(secondary)
            has_variant = True
        elif op == profile['wait'] and n == 0:
            flush('original_wait')
        elif op == profile['name'] and n == 2:
            flush('name_window')
        elif op == profile['choice'] and n == 3:
            flush('choice_prompt')
            r = text_record(raw, off, n, 0, 'CHOICE')
            if r is not None and clean(r[1]):
                out.append({'kind': 'O', 'source': clean(r[1]), 'records': [r], 'alternates': [], 'boundary': 'choice'})
        elif op == profile['title'] and n == 2:
            flush('title')
            r = text_record(raw, off, n, 0, 'TITLE')
            if r is not None and clean(r[1]):
                out.append({'kind': 'T', 'source': clean(r[1]), 'records': [r], 'alternates': [], 'boundary': 'title'})
    flush('file_end')
    return out

def audit(work, db):
    exact, normal = translation_table(db)
    rows = []
    missing = []
    stats = Counter()
    alternate_missing = []
    boundaries = Counter()
    for archive, profile in PROFILE.items():
        for p in sorted((work / 'scripts' / archive / 'SCRIPT').glob('*.DAT')):
            for r in frames(p, profile):
                r.update(archive=archive, file=p.relative_to(work / 'scripts' / archive).as_posix())
                values = exact.get(r['source'], set())
                match = 'exact' if values else 'normalized'
                values = values or normal.get(norm(r['source']), set())
                r['translation'] = next(iter(values)) if len(values) == 1 else None
                r['match'] = match
                stats[r['kind']] += 1
                boundaries[r['boundary']] += 1
                if r['translation'] is None:
                    missing.append(r)
                else:
                    stats[match] += 1
                r['alternate_translations'] = []
                for records in r['alternates']:
                    source = clean(''.join((t[1] for t in records)))
                    v = exact.get(source, set()) or normal.get(norm(source), set())
                    tr = next(iter(v)) if len(v) == 1 else None
                    r['alternate_translations'].append(tr)
                    stats['alternate_groups'] += 1
                    if tr is None:
                        alternate_missing.append({'archive': archive, 'file': r['file'], 'records': records, 'source': source, 'primary_source': r['source'], 'primary_translation': r['translation']})
                rows.append(r)
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as out:
        for r in rows:
            out.write(json.dumps(r, ensure_ascii=False) + '\n')
    (work / 'unmatched.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'variant_unmatched.json').write_text(json.dumps(alternate_missing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    a = CPK(str(work / 'resources/SYSTEM.CPK'))
    try:
        for e in a.entries:
            if e['name'].startswith('DATABASE/dbDictionary_'):
                data = a.raw(e)
                dest = work / 'dictionary' / e['file']
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(data)
                print('DICTIONARY', e['name'], len(data), data[:96].hex(), flush=True)
    finally:
        a.f.close()
    report = {'counts': dict(stats), 'boundaries': dict(boundaries), 'unmatched': len(missing), 'alternate_unmatched': len(alternate_missing), 'database_sha256': hashlib.sha256(db.read_bytes()).hexdigest(), 'runtime_tested': False}
    (work / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Native message lane audit', report, 'MISSING SAMPLES', missing[:6], 'ALT SAMPLES', alternate_missing[:3], flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_4cc8746529')).glob('*猛獣たち*.zip')
    audit(a.work, db)
