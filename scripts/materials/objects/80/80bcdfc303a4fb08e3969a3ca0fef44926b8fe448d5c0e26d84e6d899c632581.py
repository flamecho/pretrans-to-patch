"""Align the active source scripts and the eight Sorayume extras to the provided SQLite."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_06afedc74d as _ptp_config
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from prepare_shini import archive
from prepare_bws_translation import translation_table, norm
import sorayume_extract as sora

def extract_frames(work):
    r = work / 'resources'
    entries, data = archive.load(r / 'SCRDATA.BIN', r / 'SCRDATA.ARC')
    scripts = {e['name']: archive.unpack_entry(data, e) for e in entries}
    assert len(scripts) == 407
    included, reachable, _ = sora.build_order(scripts)
    stats = Counter()
    pairs = []
    for name, code in scripts.items():
        assert code.startswith(b'SCR 2.00')
        rows, err = sora.D.disasm(code)
        assert not err and code[rows[-1][0] + rows[-1][2] if rows else 16:] == b'\x00', (name, err)
        stats['scripts'] += 1
        stats['instructions'] += len(rows)
        if name not in included:
            continue
        blocks = sora.debug_blocks(rows)
        slots = {}
        for off, op, size, ident, ops in rows:
            strings = [(i, v) for i, (t, v) in enumerate(ops) if t == 3]
            if op == 253 and len(strings) == 1:
                ix, v = strings[0]
                for t, slot in ops:
                    if t == 6:
                        slots[slot] = (off, ix, size, v)
            elif op in (90, 252, 240) and strings:
                operand, value = strings[0]
                src = sora.clean(sora.subst(value, ops) if op == 252 else value)
                if src:
                    pairs.append({'script': name, 'op': op, 'offset': off, 'id': ident, 'size': size, 'operand': operand, 'original': value, 'source': src, 'name_slots': [v for t, v in ops[1:] if t == 6] if op == 252 else []})
            elif op == sora.OPT_OP and (not any((a < off < b for a, b in blocks))):
                for i, (t, v) in enumerate(ops):
                    if t == 3:
                        s = v.rsplit(',', 1)[0]
                        record = {'operand': i, 'size': size, 'text_offset': off, 'original': v, 'separator': ','}
                    elif t == 6 and v in sora.CHOICE_SLOTS and (v in slots):
                        o, ix, n, val = slots[v]
                        s = val.rsplit(':', 1)[0]
                        record = {'operand': ix, 'size': n, 'text_offset': o, 'original': val, 'separator': ':', 'slot': v}
                    else:
                        continue
                    src = sora.clean(s)
                    if src:
                        pairs.append(dict(record, script=name, op=op, offset=off, id=ident, source=src))
    for path in sorted((r / 'omake').glob('*.dat')):
        lines = path.read_bytes().decode('cp932').split('\r\n')
        buffer = []
        which = 0
        for line in lines + ['']:
            if line.strip():
                buffer.append(line.strip().strip('\u3000'))
                continue
            if not buffer:
                continue
            item = ''.join(buffer).replace('*', sora.NAME_SLOTS['1802']).replace('@', sora.NAME_SLOTS['0c02']).strip().strip('\u3000').strip()
            if item:
                pairs.append({'script': 'omake/' + path.name, 'line': which, 'op': -1, 'original': buffer, 'source': sora.TEXT_PATCH.get(item, item)})
            which += 1
            buffer = []
    stats['reachable_scripts'] = len(reachable)
    stats['story_scripts'] = len(included)
    return (pairs, stats)

def audit(work, db):
    rows, total = extract_frames(work)
    exact, normalized = translation_table(db)
    missing = []
    capacity = []
    kinds = Counter()
    names = Counter()
    for row in rows:
        key = row['source']
        given = exact.get(key, set())
        matches = given or normalized.get(norm(key), set())
        shape = 'omake' if row['op'] == -1 else f"op_{row['op']:02x}"
        kinds[shape] += 1
        if len(matches) != 1:
            row.update(translation=None, match='missing' if not matches else 'ambiguous')
            missing.append(dict(row, candidates=sorted(matches)))
            continue
        target = next(iter(matches))
        row.update(translation=target, match='exact' if given else 'normalized')
        total[row['match']] += 1
        if row['op'] == 252:
            names[tuple(row['name_slots'])] += 1
        if row['op'] != -1:
            original = row['original']
            available = 255 - row['size'] + len(original.encode('cp932'))
            estimated = sum((1 if ord(c) < 128 else 2 for c in target))
            if estimated > available:
                capacity.append((row['script'], row['id'], row['op'], estimated, available))
    out = {'counts': dict(total), 'coverage_by_kind': dict(kinds), 'total_rows': len(rows), 'missing_count': len(missing), 'capacity': capacity, 'names': [[s, n] for s, n in names.most_common()], 'database_sha256': hashlib.sha256(db.read_bytes()).hexdigest()}
    for name, data in [('translation_audit.json', out), ('unmatched.json', missing)]:
        (work / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print('Coverage', dict(total), dict(kinds), 'total', len(rows), 'unmatched', len(missing), 'over nominal byte limit', len(capacity), flush=True)
    print('Name slot shapes', names.most_common(), 'unmatched sample', missing[:3], flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_41200f90e0')).glob('*ソラユメ*.zip')
    audit(a.work, db)
