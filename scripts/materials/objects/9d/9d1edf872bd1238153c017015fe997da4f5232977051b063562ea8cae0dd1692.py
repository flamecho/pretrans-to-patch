"""Locate both native Flower & Snow layouts and align supplied human translations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
from prepare_bws_translation import translation_table, norm
from ghp_stcm_rewrite import layout
import kedamono_ns_build as B
from _lib import kedamono_ns_extract as E

def frames(path):
    recs = E.walk(path)
    if not recs:
        return []
    text_op, name_op, opt_op = E.classify(recs)
    if text_op is None:
        return []
    per = sorted((len([s for _, s in r[4] if s and s != 'c']) for r in recs if r[1] == text_op))
    layout_b = bool(per) and per[len(per) // 2] <= 1
    out = []
    cur = []
    alternates = []
    legacy = []

    def flush():
        if not cur:
            return
        source = E.join_lines([r[1] for r in cur])
        if source.strip():
            duplicate = bool(legacy and legacy[-1] == source)
            out.append({'kind': 'B', 'source': source, 'records': list(cur), 'alternates': list(alternates), 'legacy_suppressed': duplicate})
            if not duplicate:
                legacy.append(source)
        cur.clear()
        alternates.clear()
    for off, op, n, size, ss in recs:
        if op == E.OP_WAIT:
            if layout_b:
                flush()
            continue
        if op == E.TITLE or not ss:
            continue
        if op == name_op:
            if layout_b:
                flush()
            continue
        strs = [s for _, s in ss]
        if op == opt_op:
            for field, s in ss:
                if E.has_jp(s):
                    source = E.clean(s)
                    legacy.append(source)
                    out.append({'kind': 'O', 'source': source, 'records': [[field - 4, s, n, 'CHOICE', off]], 'alternates': [], 'legacy_suppressed': False})
            continue
        if op == text_op:
            items = [[field - 4, s, n, 'BODY', off] for field, s in ss if s and s != 'c']
            if items:
                cur.extend(items)
                if not layout_b:
                    flush()
            continue
        if n >= 4:
            group = E.split_variant(strs)
            if group is strs or len(group) == len(strs):
                continue
            half = len(strs) // 2
            start = half if group is not strs and group == strs[half:] and any(('#Name[' in s for s in group)) else 0
            main = [[field - 4, s, n, 'BODY', off] for field, s in ss[start:start + half] if E.is_text(E.clean(s))]
            other = [[field - 4, s, n, 'BODY', off] for field, s in (ss[:half] if start else ss[half:]) if E.is_text(E.clean(s))]
            if main:
                cur.extend(main)
                alternates.append(other)
                flush()
    flush()
    expected, _, _ = E.extract(path)
    assert [r['source'] for r in out if not r['legacy_suppressed']] == expected, path
    return out

def filtered(rows):
    rows = [r for r in rows if not B.DEV.search(r['source'])]
    out = []
    i = 0
    while i < len(rows):
        if B.TUTO.search(rows[i]['source']):
            j = i + 1
            while j < len(rows) and (not rows[j]['source'].startswith(('「', '（'))):
                j += 1
            i = j
            continue
        out.append(rows[i])
        i += 1
    rows = out
    flag = [bool(B.UI.search(r['source'])) for r in rows]
    out = []
    i = 0
    while i < len(rows):
        if not flag[i]:
            out.append(rows[i])
            i += 1
            continue
        j = last = i
        while j < len(rows):
            if flag[j]:
                last = j
            elif j - last > 1:
                break
            j += 1
        j = last + 1
        if sum(flag[i:j]) >= 3:
            i = j
            continue
        out.extend(rows[i:j])
        i = j
    return [r for r in out if not B.SYS.search(r['source'])]

def audit(work, dbroot):
    paths = sorted(dbroot.glob('*猛獣使い*.zip'), key=lambda p: ('校对' not in p.name, p.name))
    assert len(paths) == 2
    dbs = [(p, translation_table(p)) for p in paths]
    counts = Counter()
    allrows = []
    generations = Counter()
    errors = []
    for archive in ('GAME_01', 'GAME_02'):
        paths = sorted((work / 'scripts' / archive).rglob('*'), key=lambda p: int(p.name) if p.name.isdigit() else -1)
        for path in paths:
            if not path.is_file():
                continue
            raw = path.read_bytes()
            if not raw.startswith(b'STCM2L'):
                counts['non_STCM'] += 1
                continue
            gen = struct.unpack_from('<I', raw, 40)[0]
            generations[gen] += 1
            try:
                commands, refs = layout(raw, gen)
                counts['commands'] += len(commands)
                counts['references'] += len(refs)
            except Exception as error:
                errors.append({'archive': archive, 'file': path.name, 'error': repr(error)})
            rows = frames(path)
            counts['all_STCM'] += 1
            for row in rows:
                row.update(archive=archive, file=path.relative_to(work / 'scripts' / archive).as_posix())
            allrows.extend(rows)
    legacy = filtered([r for r in allrows if not r['legacy_suppressed']])
    output = next((Path(__file__).resolve().parents[1] / '提取结果').glob('*猛獣使い*Flower*txt'), None)
    if output is not None:
        assert [r['source'] for r in legacy] == output.read_text('utf-8-sig').splitlines()
    assert len(legacy) == 39977, len(legacy)
    rows = filtered(allrows)
    missing = []
    variants = []
    for row in rows:
        source = row['source']
        target = None
        matched = None
        database = None
        for path, (exact, normalized) in dbs:
            values = exact.get(source, set())
            matched = 'exact' if values else 'normalized'
            values = values or normalized.get(norm(source), set())
            if len(values) == 1:
                target = next(iter(values))
                database = path.name
                break
            if len(values) > 1:
                break
        row.update(translation=target, database=database, match=matched)
        counts['body' if row['kind'] == 'B' else 'choices'] += 1
        counts['legacy_suppressed_kept'] += row['legacy_suppressed']
        counts['matched_' + matched] += target is not None
        if database:
            counts[database] += 1
        if target is None:
            missing.append(row)
        for alternate in row['alternates']:
            alt = E.join_lines([r[1] for r in alternate])
            if alt != source:
                variants.append({'archive': row['archive'], 'file': row['file'], 'source': source, 'alternate': alt})
        counts['variant_groups'] += bool(row['alternates'])
    report = {'counts': dict(counts), 'legacy_lines': len(legacy), 'existing_text_file_checked': output is not None, 'generations': dict(generations), 'structure_errors': errors, 'unmatched': len(missing), 'variant_text_differences': variants, 'databases': [{'file': p.name, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p, _ in dbs]}
    (work / 'translation_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'unmatched.json').write_text(json.dumps(missing, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + '\n')
    print('Flower & Snow native alignment', report, 'missing examples', missing[:3], flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--dbroot', type=Path, default=Path(_ptp_config.value('input_b48a5bfab8')))
    a = p.parse_args()
    audit(a.work, a.dbroot)
