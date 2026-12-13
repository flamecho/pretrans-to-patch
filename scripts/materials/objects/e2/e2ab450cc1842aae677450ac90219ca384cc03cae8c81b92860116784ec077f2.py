"""Match the game's native dialogue, choices and dictionary against the supplied NS translation."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_a1a52ea8d4 as _ptp_config
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from prepare_bws_translation import translation_table, norm
from prepare_shini import archive
from nso_x import lz4_block
import shini_extract as shini

def flat_nso(data):
    flags, = struct.unpack_from('<I', data, 12)
    out = bytearray()
    for k, off in enumerate((16, 32, 48)):
        start, addr, size = struct.unpack_from('<3I', data, off)
        compressed, = struct.unpack_from('<I', data, 96 + 4 * k)
        segment = lz4_block(data[start:start + compressed], size) if flags & 1 << k else data[start:start + size]
        assert len(segment) == size and len(out) <= addr
        digest = data[160 + 32 * k:192 + 32 * k]
        if flags & 8 << k:
            assert hashlib.sha256(segment).digest() == digest
        out.extend(b'\x00' * (addr - len(out)))
        out.extend(segment)
    return bytes(out)

def dictionary(flat):

    def get(offset):
        return flat[offset:flat.index(0, offset)].decode('utf-8')
    values = []
    for i in range(532572, 533772, 12):
        w, d1, d2 = struct.unpack_from('<III', flat, i)
        assert all((393216 < v < 524288 for v in (w, d1))) and (d2 == 0 or 393216 < d2 < 524288), hex(i)
        values.append((i, w, d1, get(w), get(d1)))
        if d2:
            values.append((i, w, d2, get(w), get(d2)))
    assert len(values) == 105 and values[-1][3] == '物語'
    return values

def audit(work, db):
    flat = flat_nso((work / 'main').read_bytes())
    (work / 'main.flat').write_bytes(flat)
    exact, normalized = translation_table(db)

    def find(source):
        direct = exact.get(source, set())
        vals = direct or normalized.get(norm(source), set())
        if len(vals) == 1:
            return (next(iter(vals)), 'exact' if direct else 'normalized')
        return (None, 'ambiguous' if vals else 'missing')
    src = work / 'resources'
    entries, data = archive.load(src / 'SCRDATA.BIN', src / 'SCRDATA.ARC')
    scripts = {entry['name']: archive.unpack_entry(data, entry) for entry in entries}
    assert len(scripts) == 461
    order = shini.dispatch_order(scripts)
    included = set(order + shini.EHON) - shini.EXCLUDE
    results = []
    counts = Counter()
    unmatched = []
    systems = Counter()
    token_counts = Counter()
    for path, blob in scripts.items():
        instructions, error = shini.D.disasm(blob)
        assert not error, (path, error)
        counts['scripts'] += 1
        counts['instructions'] += len(instructions)
        prev = None
        between = False
        for offset, op, size, ident, ops in instructions:
            if op in (33, 35):
                between = True
            strings = [(index, value) for index, (t, value) in enumerate(ops) if t == 3]
            if op not in shini.MSG_OPS | {shini.OPT_OP} or not strings:
                continue
            pairs = strings[:1] if op in shini.MSG_OPS else strings
            for index, raw in pairs:
                src = shini.segments(raw) if op in shini.MSG_OPS else shini.clean(raw.rsplit(',', 1)[0])
                if not src or src.startswith('【分岐'):
                    continue
                translation, status = find(src)
                row = {'script': path, 'offset': offset, 'id': ident, 'operand': index, 'op': op, 'source': src, 'original': raw, 'translation': translation, 'match': status}
                if path not in included:
                    systems[path] += 1
                    if path != 'EHON01':
                        continue
                    counts['replay_' + status] += 1
                else:
                    counts[f'op_{op:03x}_{status}'] += 1
                    if op in shini.MSG_OPS:
                        if prev == src and between:
                            counts['branch_duplicate'] += 1
                        prev = src
                        between = False
                if status in ('missing', 'ambiguous'):
                    unmatched.append(row)
                for tag in re.findall('#[^#]{0,80}#|@[zZ0]|\\\\[ndu]|%s|\\$', raw):
                    token_counts['sprite' if tag.startswith('#') else tag] += 1
                results.append(row)
    glossary = []
    for record, w, d, word, description in dictionary(flat):
        key = '【%s】%s' % (word.replace('%s', shini.NAME).strip(), description.replace('%s', shini.NAME).strip())
        target, status = find(key)
        provenance = None
        if target is None and record == 533760:
            assert status == 'missing' and word == '物語' and (norm(description) == norm('様々な言葉を組み合わせ、作り出されたもの。'))
            target = '【故事】由各种词语组合创作而成。'
            status = 'supplemental'
            provenance = '按用户补译授权，以更新 1.0.2 的 main 内原生词典末条补译；译名沿用同一 SQLite 译库的正文用词。'
        counts['glossary_' + status] += 1
        item = {'record': record, 'term_offset': w, 'desc_offset': d, 'term': word, 'desc': description, 'translation': target, 'match': status}
        if provenance:
            item['provenance'] = provenance
        glossary.append(item)
    payload = {'counts': dict(counts), 'unmatched': unmatched, 'outside_story': dict(systems), 'controls': dict(token_counts), 'glossary': glossary, 'database_sha256': hashlib.sha256(db.read_bytes()).hexdigest()}
    (work / 'translation_audit.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    with (work / 'aligned_rows.jsonl').open('w', encoding='utf-8') as f:
        for row in results:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print('coverage', dict(counts), 'outside story', dict(systems), 'controls', dict(token_counts), flush=True)
    print('unmatched', len(unmatched), unmatched[:12], flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('--db', type=Path)
    a = p.parse_args()
    db = a.db
    if db is None:
        db, = Path(_ptp_config.value('input_e7f261526a')).glob('*死神と少女*.zip')
    audit(a.work, db)
if __name__ == '__main__':
    main()
