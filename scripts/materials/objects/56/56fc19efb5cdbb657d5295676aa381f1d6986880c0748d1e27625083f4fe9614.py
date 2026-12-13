"""Lossless soft-row planning and inverse-verified STCM/native/table writing."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_right
from collections import defaultdict, Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import jieba
WORK = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORK / 'adapters'))
from stcm2l_jewelic import layout, rewrite, u, put
from jewelic_uf import read_font
CODEC = json.loads((WORK / 'reports/alias_codec.json').read_text('utf-8'))
ENC = {c: int(v, 16).to_bytes(1 if int(v, 16) < 256 else 2, 'big') for c, v in CODEC['unicode_to_code'].items()}
DEC = {v: c for c, v in ENC.items()}
FONT = read_font((WORK / 'build/members/system/380').read_bytes())
TOKEN = re.compile('#[A-Za-z_]+\\[[^]]*\\]|#n|.', re.S)
CONTROL = re.compile('#[A-Za-z_]+\\[[^]]*\\]')
PUNCT = set('，。！？；：、,.!?;:')
BAD_START = set('，。！？；：、,.!?;:）】」』》〉％%')
BAD_END = set('（【「『《〈')

def encode(text):
    result = bytearray()
    for c in text:
        if ord(c) < 128:
            result.append(ord(c))
        else:
            result.extend(ENC[c])
    return bytes(result)

def decode(raw):
    parts = []
    p = 0
    while p < len(raw):
        a = raw[p]
        n = 2 if 129 <= a < 160 or 224 <= a < 253 else 1
        b = raw[p:p + n]
        if n == 1 and a < 128:
            parts.append(chr(a))
        elif b in DEC:
            parts.append(DEC[b])
        else:
            parts.append(b.decode('cp932'))
        p += n
    return ''.join(parts)

def measure(text, custom_names=True):
    width = 0
    scale = 1
    for atom in TOKEN.findall(text):
        if atom.startswith('#Name['):
            width += (5 if custom_names else 2 if atom == '#Name[0]' else 1) * 18 * scale
        elif atom.startswith('#Scale['):
            scale = float(atom[7:-1])
        elif atom.startswith('#'):
            continue
        else:
            code = int.from_bytes(ENC.get(atom, atom.encode('ascii') if ord(atom) < 128 else b''), 'big')
            width += FONT.records[FONT.mapping[code]][0] * scale
    return width

@lru_cache(maxsize=60000)
def wrap(text, max_width=414, max_rows=3):
    atoms = TOKEN.findall(text)
    assert '#n' not in atoms, text
    visible = ''
    positions = {}
    n = 0
    for index, atom in enumerate(atoms):
        if not atom.startswith('#') or atom.startswith('#Name['):
            visible += '姓' if atom.startswith('#Name[') else atom
            n += 1
        positions[index + 1] = n
    lexical = set()
    cursor = 0
    for word in jieba.cut(visible, HMM=False):
        cursor += len(word)
        lexical.add(cursor)

    @lru_cache(maxsize=None)
    def solve(start, rows):
        remaining = ''.join(atoms[start:])
        if measure(remaining) <= max_width and native_count(remaining) <= 46:
            return (remaining,)
        if rows <= 1:
            return None
        options = []
        for stop in range(start + 1, len(atoms)):
            left = ''.join(atoms[start:stop])
            right = ''.join(atoms[stop:])
            if measure(left) > max_width or native_count(left) > 46:
                break
            prev = next((a for a in reversed(atoms[start:stop]) if not a.startswith('#')), '')
            following = next((a for a in atoms[stop:] if not a.startswith('#')), '')
            if not prev or not following or following in BAD_START or (prev in BAD_END):
                continue
            if prev in '…—―' and following == prev:
                continue
            priority = 0 if prev in PUNCT else 1 if positions[stop] in lexical else 2
            options.append((priority, -stop, stop, left))
        for priority, _, stop, left in sorted(options):
            result = solve(stop, rows - 1)
            if result is not None:
                return (left,) + result
        return None
    result = solve(0, max_rows)
    assert result is not None, ('cannot fit', text, max_width, max_rows)
    assert ''.join(result) == text
    return result

def native_count(text):
    return len(encode(CONTROL.sub('', text).replace('#n', '')))

def insert_soft_commands(original, requests):
    """Insert only straight-line BODY commands, mapping all original typed refs."""
    commands, refs = layout(original)
    by_boundary = defaultdict(list)
    for ident, owner, count in requests:
        ic, op, np, size = commands[owner]
        assert (ic, op, np) == (0, 210, 1)
        by_boundary[owner + size].append((ident, count))
    chunks = []
    previous = 0
    delta = 0
    new_fields = {}
    added = []
    boundaries = []
    for boundary, rows in sorted(by_boundary.items()):
        chunks.append(original[previous:boundary])
        previous = boundary
        at = boundary + delta
        for ident, count in rows:
            fields = []
            for _ in range(count):
                field = at + 28
                command = struct.pack('<4I3I4II', 0, 210, 1, 48, field, 4278190080, 4278190080, 0, 1, 1, 4, 0)
                assert len(command) == 48
                chunks.append(command)
                fields.append(field)
                added.append(at)
                at += 48
                delta += 48
            new_fields[ident] = fields
        boundaries.append((boundary, delta))
    chunks.append(original[previous:])
    out = bytearray(b''.join(chunks))

    def shift(pos):
        last = 0
        for boundary, total in boundaries:
            if boundary > pos:
                break
            last = total
        return pos + last
    for p in refs:
        put(out, shift(p), shift(u(original, p)))
    after, after_refs = layout(out)
    assert len(after) == len(commands) + len(added)
    assert set(after) == {shift(p) for p in commands} | set(added)
    for p in refs:
        assert u(out, shift(p)) == shift(u(original, p))
    reverse = bytearray(out)
    for p in refs:
        put(reverse, shift(p), u(original, p))
    chunks = []
    last = 0
    for at in sorted(added):
        chunks.append(reverse[last:at])
        last = at + 48
    chunks.append(reverse[last:])
    assert b''.join(chunks) == original
    return (bytes(out), shift, new_fields, dict(inserted_body_commands=len(added), insertion_inverse_identical=True))

def build_scripts():
    groups = [json.loads(row) for row in (WORK / 'reports/translations_frozen.jsonl').read_text('utf-8').splitlines()]
    by_file = defaultdict(list)
    for g in groups:
        by_file[g['member']].append(g)
    reports = []
    ledger = []
    for member, rows in by_file.items():
        original = (WORK / 'original/members' / member).read_bytes()
        commands, refs = layout(original)
        starts = list(commands)
        assignments = {}
        requests = []
        pending = {}
        for g in rows:
            target = g['target_frozen']
            if g['role'] in ('body', 'body_variant'):
                planned = wrap(target, 414, 19 if member.rsplit('/', 1)[1] == '1004' else 3)
                fields = g['fields'][:]
                if len(planned) > len(fields):
                    if g['role'] == 'body_variant':
                        call = g['command']
                        np = commands[call][2]
                        args = [u(original, call + 16 + 12 * i) for i in range(np)]
                        first = args.index(fields[0])
                        available = args[first:first + 3]
                        assert available[:len(fields)] == fields and len(available) == 3, (g['id'], available, fields)
                        for f in available[len(fields):]:
                            assert u(original, f) == 0 and u(original, f + 8) == 1
                            assert not any(original[f + 16:f + 16 + u(original, f + 12)])
                        fields = available
                    else:
                        owner = starts[bisect_right(starts, fields[-1]) - 1]
                        requests.append((g['id'], owner, len(planned) - len(fields)))
                        pending[g['id']] = planned[len(fields):]
                for f, t in zip(fields, list(planned) + [''] * len(fields)):
                    assert f not in assignments, (member, hex(f))
                    assignments[f] = encode(t)
                g = dict(g, soft_rows=list(planned), max_rendered_width=max(map(measure, planned)), actual_field_count=len(fields))
            else:
                assert len(g['fields']) == 1
                assignments[g['fields'][0]] = encode(target)
            ledger.append(g)
        inserted, shift, new_fields, insert_report = insert_soft_commands(original, requests)
        targets = {shift(field): value for field, value in assignments.items()}
        for ident, fields in new_fields.items():
            for field, t in zip(fields, pending[ident]):
                targets[field] = encode(t)
        rebuilt, proof, new_positions = rewrite(inserted, targets)
        path = WORK / 'build/members' / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(rebuilt)
        for field, value in targets.items():
            p = new_positions[field]
            n = u(rebuilt, p + 12)
            assert rebuilt[p + 16:p + 16 + n].rstrip(b'\x00') == value
            assert encode(decode(value)) == value
        reports.append(dict(member=member, original_sha256=hashlib.sha256(original).hexdigest(), sha256=hashlib.sha256(rebuilt).hexdigest(), bytes=len(rebuilt), **proof, **insert_report))
    (WORK / 'reports/layout_ledger.jsonl').write_text(''.join((json.dumps(g, ensure_ascii=False) + '\n' for g in ledger)), encoding='utf-8')
    (WORK / 'reports/script_write_proofs.json').write_text(json.dumps(reports, ensure_ascii=False, indent=2), encoding='utf-8')
    return reports

def build_tables():
    rows = json.loads((WORK / 'reports/table_translations_frozen.json').read_text('utf-8'))
    by_member = defaultdict(list)
    for r in rows:
        by_member[r['member']].append(r)
    proofs = []
    for member, fields in by_member.items():
        original = (WORK / 'original/members' / member).read_bytes()
        out = bytearray(original)
        changes = []
        for r in fields:
            text = r['target_frozen']
            if r['role'] == 'glossary_body':
                text = '#n'.join(wrap(text, 414, 30))
            payload = encode(text) + b'\x00'
            assert len(payload) <= r['capacity'], (r['id'], len(payload), r['capacity'])
            off, cap = (r['offset'], r['capacity'])
            assert original[off:off + cap].split(b'\x00')[0].decode('cp932') == r['source']
            out[off:off + cap] = payload + b'\xff' * (cap - len(payload))
            assert decode(bytes(out[off:off + cap]).split(b'\x00')[0]).replace('#n', '') == r['target_frozen']
            changes.append((off, cap))
            r['target_wrapped'] = text
        reverse = bytearray(out)
        for off, cap in changes:
            reverse[off:off + cap] = original[off:off + cap]
        assert reverse == original
        path = WORK / 'build/members' / member
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(out)
        proofs.append(dict(member=member, fields=len(fields), bytes=len(out), sha256=hashlib.sha256(out).hexdigest(), inverse_identical=True))
    (WORK / 'reports/table_write_proofs.json').write_text(json.dumps(proofs, indent=2), encoding='utf-8')
    (WORK / 'reports/table_layout.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    return proofs

def build_elf():
    original = (WORK / 'original/EBOOT.ELF').read_bytes()
    out = bytearray(original)
    rows = json.loads((WORK / 'reports/native_translations_frozen.json').read_text('utf-8'))
    for r in rows:
        offset = r['va'] + 192
        capacity = r['capacity']
        assert original[offset:offset + capacity] == r['source'].encode('cp932') + b'\x00'
        payload = encode(r['target_frozen']) + b'\x00'
        if len(payload) > capacity:
            aligned = capacity + 3 & ~3
            assert not any(original[offset + capacity:offset + aligned])
            capacity = aligned
        assert len(payload) <= capacity, (hex(r['va']), r['source'], r['target_frozen'], len(payload), capacity)
        out[offset:offset + capacity] = payload.ljust(capacity, b'\x00')
        r['changed_capacity'] = capacity
        assert decode(bytes(out[offset:offset + capacity]).split(b'\x00')[0]) == r['target_frozen']
    utf8 = {2125548: '游戏存档', 2125568: 'Jewelic Nightmare的游戏存档。', 2125628: '系统数据', 2125652: '包含通关记录等数据。'}
    utf_rows = []
    for va, target in utf8.items():
        off = va + 192
        end = original.index(0, off)
        source = original[off:end].decode('utf-8')
        payload = target.encode('utf-8') + b'\x00'
        assert len(payload) <= end + 1 - off
        out[off:end + 1] = payload.ljust(end + 1 - off, b'\x00')
        utf_rows.append(dict(va=va, source=source, target=target, capacity=end + 1 - off))
    reverse = bytearray(out)
    for r in rows:
        off = r['va'] + 192
        cap = r['changed_capacity']
        reverse[off:off + cap] = original[off:off + cap]
    for r in utf_rows:
        off = r['va'] + 192
        cap = r['capacity']
        reverse[off:off + cap] = original[off:off + cap]
    assert reverse == original
    path = WORK / 'build/EBOOT.ELF'
    path.write_bytes(out)
    proof = dict(cp932_fields=len(rows), utf8_fields=utf_rows, bytes=len(out), sha256=hashlib.sha256(out).hexdigest(), inverse_identical=True, native_fields=rows, runtime_tested=False)
    (WORK / 'reports/elf_write_proof.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    return proof

def main():
    jieba.setLogLevel(30)
    scripts = build_scripts()
    tables = build_tables()
    elf = build_elf()
    print(json.dumps(dict(scripts=len(scripts), soft_body_commands_added=sum((r['inserted_body_commands'] for r in scripts)), tables=len(tables), elf_cp932_fields=elf['cp932_fields'], elf_sha256=elf['sha256']), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
