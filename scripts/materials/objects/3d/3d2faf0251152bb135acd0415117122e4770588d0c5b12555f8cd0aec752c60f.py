"""Locate the exact STCM2L text objects behind each aligned Glass Heart Princess page."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
from prepare_bws_translation import CPK, translation_table, norm
import ghp_extract as ghp

def located_boxes(data, nodes, kind):
    starts = {n[0] for n in nodes}
    boxes = []
    records = []
    previous_end = None
    for start, span, k, ref, text in nodes:
        role = kind[k, ref]
        if role not in ('NAME', 'TEXT', 'CHOICE'):
            continue
        if records and (role in ('NAME', 'CHOICE') or k == 3 or previous_end is None or (not 0 <= start - previous_end <= ghp.BOX_GAP)):
            boxes.append(records)
            records = []
        if role != 'NAME':
            field = start + (36 if k == 3 else 32 + 12 * k) - 16
            records.append((field, text, k, role))
        p = start + span
        tail, previous_end = ghp.bare_records(data, p, starts)
        for mark, value in tail:
            length, = struct.unpack_from('<I', data, p + 12)
            if mark == 'break':
                if records:
                    boxes.append(records)
                records = []
            else:
                records.append((p, value, 0, role if role != 'NAME' else 'TEXT'))
            p += 16 + length
        assert p == previous_end
        if role == 'CHOICE':
            if records:
                boxes.append(records)
            records = []
    if records:
        boxes.append(records)
    expected = [b['lines'] for b in ghp.build_boxes(data, nodes, kind) if b['lines']]
    assert expected == [[r[1] for r in box] for box in boxes]
    return boxes

def align(work, db):
    exact, normalized = translation_table(db)
    summary = {}
    required = set()
    manifests = {}
    rows = []
    for name in ('STORY_01', 'STORY_02'):
        cpk_path = work / 'resources' / f'{name}.CPK'
        manifests[name] = hashlib.sha256(cpk_path.read_bytes()).hexdigest()
        a = CPK(str(cpk_path))
        scripts = []
        count = Counter()
        try:
            for entry in a.entries:
                path = Path(entry['name'])
                if path.parent != Path('SCRIPT') or path.suffix.upper() != '.DAT':
                    continue
                data = a.raw(entry)
                assert len(data) == entry['ExtractSize']
                if not data.startswith(b'STCM2L'):
                    count['non_STCM_members'] += 1
                    continue
                scripts.append((entry['name'], data, ghp.scan_nodes(data)))
        finally:
            a.f.close()
        kind = ghp.classify_global([ns for _, _, ns in scripts])
        for path, data, nodes in scripts:
            if any((kind[n[2], n[3]] == 'TEXT' and ghp.RE_GALLERY_FILE.search(n[4]) for n in nodes)):
                count['gallery_scripts_skipped'] += 1
                continue
            count['scripts'] += 1
            original = work / 'scripts' / name / path
            original.parent.mkdir(parents=True, exist_ok=True)
            original.write_bytes(data)
            used = set()
            for records in located_boxes(data, nodes, kind):
                raw = ''.join((record[1] for record in records))
                source = ghp.transform(raw).strip()
                if not source or source in ghp.EXCLUDE_EXACT or ghp.EXCLUDE_LINE.match(source):
                    continue
                if not ghp.JP.search(source) and (not re.search('[「」『』。、！？…—]', source)):
                    continue
                values = exact.get(source)
                key = 'exact' if values else 'normalized'
                values = values or normalized.get(norm(source), set())
                if len(values) != 1:
                    raise ValueError((name, path, source, values))
                translation, = values
                offsets = [r[0] for r in records]
                assert len(set(offsets)) == len(offsets) and (not used.intersection(offsets))
                used.update(offsets)
                count[key] += 1
                count['choices' if records[0][3] == 'CHOICE' else 'body'] += 1
                if ghp.RE_NAME_INLINE.search(raw):
                    count['dynamic_name'] += 1
                if ghp.RE_STYLE.search(ghp.RE_NAME_INLINE.sub('', raw)):
                    count['styled'] += 1
                if '\u200b' in translation:
                    count['zero_width_space'] += 1
                required.update((c for c in translation if ord(c) >= 32))
                rows.append({'archive': name, 'file': path, 'source': source, 'translation': translation, 'records': records})
        summary[name] = dict(count)
        print(name, dict(count), flush=True)
    assert len(rows) == 36009
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + '\n')
    result = {'archives': summary, 'source_cpk_sha256': manifests, 'database_sha256': hashlib.sha256(db.read_bytes()).hexdigest()}
    (work / 'alignment.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_d954a26008')).glob('*Glass Heart Princess*.zip')
    align(a.work, db)
if __name__ == '__main__':
    main()
