"""Visible fields through this game's typed commands and local wrappers."""
from collections import Counter, defaultdict
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import struct
import sys
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from stcm2l_jewelic import layout, u

def object_text(data, pointer):
    if not 80 <= pointer < len(data) - 16:
        return None
    kind, words, one, length = struct.unpack_from('<4I', data, pointer)
    if (kind, one) != (0, 1) or length != words * 4 or (not 0 < length <= 65536):
        return None
    raw = data[pointer + 16:pointer + 16 + length]
    if len(raw) != length or b'\x00' not in raw:
        return None
    zero = raw.index(0)
    if any(raw[zero:]):
        return None
    try:
        text = raw[:zero].decode('cp932')
    except UnicodeDecodeError:
        return None
    if any((ord(c) < 32 and c not in '\n\r\t' for c in text)):
        return None
    return text

def inventory_file(path):
    data = path.read_bytes()
    commands, refs = layout(data)
    targets = {u(data, p) for p in refs if u(data, p) in commands}
    args = {p: [u(data, p + 16 + i * 12) for i in range(v[2])] for p, v in commands.items()}

    @lru_cache(maxsize=None)
    def wrapper(start, ancestry=()):
        assert start not in ancestry, (path.name, 'recursive local wrapper', hex(start))
        pending = [start]
        visited = set()
        results = []
        while pending:
            at = pending.pop()
            if at in visited:
                continue
            visited.add(at)
            ic, op, np, size = commands[at]
            aa = args[at]
            if not ic and op == 0:
                continue
            if not ic and op == 1:
                assert len(aa) == 1 and aa[0] == 4294967105
                pending.append(u(data, at + 20))
                continue
            if not ic and op == 5:
                assert aa[-1] == 4294967105
                pending.append(u(data, at + 16 + 12 * (np - 1) + 4))
            if not ic and op in (210, 212, 231):
                results.append((at, op, tuple(aa)))
            elif ic:
                for child_at, child_op, dependencies in wrapper(op, ancestry + (start,)):
                    remap = tuple((aa[x - 4294967040] if 4294967040 <= x < 4294967040 + np else x for x in dependencies))
                    results.append((at, child_op, remap))
            following = at + size
            if following in commands:
                pending.append(following)
        return tuple(sorted(set(results)))
    groups = []
    buffer = []
    physical = set()
    wrappers = {}

    def add(fields, role, command=None, branch=None):
        values = [(p, object_text(data, p)) for p in fields]
        assert all((t is not None for p, t in values)), (path.name, role, values)
        values = [(p, t) for p, t in values if t]
        if not values:
            return
        fields = [p for p, t in values]
        text = ''.join((t for p, t in values))
        ident = f'script/{path.name}:' + ','.join((f'{p:x}' for p in fields))
        groups.append(dict(id=ident, member=f'script/{path.name}', role=role, fields=fields, source_parts=[t for p, t in values], source=text, command=command, variant=branch))
        for p in fields:
            assert p not in physical, (path.name, 'multiply classified', hex(p))
            physical.add(p)

    def flush():
        if buffer:
            add(buffer, 'body')
            buffer.clear()
    for at, (ic, op, np, size) in commands.items():
        aa = args[at]
        if at in targets:
            flush()
        if not ic and op == 210:
            assert np == 1
            if object_text(data, aa[0]) is not None:
                buffer.append(aa[0])
        elif not ic and op == 211:
            flush()
        elif not ic and op in (212, 231, 216, 471):
            flush()
            index = 1 if op == 471 else 0
            if object_text(data, aa[index]) is not None:
                add([aa[index]], {212: 'speaker', 231: 'choice', 216: 'chapter', 471: 'default_name'}[op], at)
        elif ic:
            use = wrapper(op)
            if not use:
                continue
            flush()
            concrete = defaultdict(list)
            for child_at, child_op, dependencies in use:
                for dep in dependencies:
                    if 4294967040 <= dep < 4294967040 + np:
                        pointer = aa[dep - 4294967040]
                    else:
                        pointer = dep
                    text = object_text(data, pointer)
                    if text is not None and text:
                        concrete[child_op].append((child_at, pointer, dep))
            body = concrete.get(210, [])
            if body:
                by_invocation = defaultdict(list)
                for invocation, pointer, dep in body:
                    by_invocation[invocation].append(pointer)
                for invocation, pointers in sorted(by_invocation.items()):
                    add(list(dict.fromkeys(pointers)), 'body_variant', at, invocation)
            for child_op in (212, 231):
                for invocation, pointer, dep in concrete.get(child_op, []):
                    if pointer not in physical:
                        add([pointer], 'speaker' if child_op == 212 else 'choice', at, invocation)
            if concrete:
                wrappers[hex(op)] = {hex(k): [(hex(a), hex(p), hex(dep)) for a, p, dep in vals] for k, vals in concrete.items()}
    flush()
    return (groups, dict(commands=len(commands), references=len(refs), fields=len(physical), local_text_wrappers=list(wrappers), source_sha256=hashlib.sha256(data).hexdigest()))

def normalize(text):
    text = text.replace('#Name[0]', '月代').replace('#Name[1]', 'みちる')
    text = re.sub('#(?!Name\\[)[A-Za-z_]+\\[[^\\]]*\\]', '', text)
    text = text.replace('#n', '')
    return re.sub('[\\s\\u3000]+', '', text)

def match(groups):
    conn = sqlite3.connect((WORK / 'original/donor.sqlite').as_uri() + '?mode=ro', uri=True)
    repair_rows = json.loads((WORK / 'reports/donor_repairs_authored.json').read_text(encoding='utf-8'))
    repairs = {}
    if isinstance(repair_rows, list):
        for row in repair_rows:
            repairs[row.get('id', row.get('donor_id'))] = row
    else:
        print('REPAIR_SCHEMA', repair_rows.keys())
    db = defaultdict(list)
    for ident, source, payload in conn.execute('SELECT id,source,machineTrans FROM artificialtrans'):
        target = json.loads(payload).get('rengong')
        if target:
            db[normalize(source)].append(dict(id=ident, source=source, target=target))
    conn.close()
    counts = Counter()
    for group in groups:
        candidates = db.get(normalize(group['source']), [])
        if not candidates:
            source = re.sub('^[^\\s「」（）]{1,12}(?=「)', '', group['source'])
            candidates = db.get(normalize(source), [])
        unique = {c['target'] for c in candidates}
        group['donor_candidates'] = candidates
        if len(unique) == 1:
            group['match_status'] = 'normalized_unique_candidate'
            group['target_candidate'] = next(iter(unique))
        elif len(unique) > 1:
            group['match_status'] = 'ambiguous'
        else:
            group['match_status'] = 'missing'
        counts[group['match_status']] += 1
    return dict(counts)

def main():
    groups = []
    files = {}
    for path in (WORK / 'original/members/script').iterdir():
        current, report = inventory_file(path)
        groups.extend(current)
        files[path.name] = report
    matched = match(groups)
    out = WORK / 'reports/visible_script_groups.jsonl'
    out.write_text(''.join((json.dumps(g, ensure_ascii=False) + '\n' for g in groups)), encoding='utf-8')
    summary = dict(files=files, groups=len(groups), roles=dict(Counter((g['role'] for g in groups))), matches=matched)
    (WORK / 'reports/visible_script_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'files'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
