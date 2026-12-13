"""Relocate only typed STCM fields; exact inverse proves preservation of all other bytes."""
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'adapters'))
from stcm_layout import layout, u, put

def codec():
    proof = json.loads((HERE / 'font_ready/proof.json').read_text('utf-8'))
    encoding = {c: bytes.fromhex(v) for c, v in proof['encoding'].items()}
    reverse = {v: c for c, v in encoding.items()}
    assert len(reverse) == len(encoding)

    def decode(raw):
        out = []
        at = 0
        while at < len(raw):
            size = 2 if 129 <= raw[at] <= 159 or 224 <= raw[at] <= 252 else 1
            value = raw[at:at + size]
            out.append(reverse[value] if value in reverse else value.decode('cp932'))
            at += size
        return ''.join(out)

    def encode(text):
        raw = b''.join((encoding[c] if c in encoding else c.encode('cp932') for c in text))
        assert decode(raw) == text, (text, decode(raw))
        return raw
    return (encode, decode)

def rewrite(original, rows, encode, decode):
    commands, refs = layout(original, 1)
    edits = {}
    deltas = Counter()
    inserts = {}
    field_receipts = []
    duplicates = 0
    for row in rows:
        records = row['records']
        parts = row['parts']
        for record, text in zip(records, parts):
            off = record['command']
            header = record['header']
            data_at = header + 16
            op, np, size = commands[off]
            length = u(original, header + 12)
            assert (u(original, header), u(original, header + 4), u(original, header + 8)) == (0, length // 4, 1)
            assert data_at + length <= off + size
            assert original[data_at:data_at + length].rstrip(b'\x00').decode('cp932') == record['source']
            value = encode(text) + b'\x00'
            value = value.ljust(len(value) + 3 & ~3, b'\x00')
            if data_at in edits:
                assert edits[data_at] == (length, value), (row['id'], off)
                duplicates += 1
                continue
            edits[data_at] = (length, value)
            deltas[off] += len(value) - length
            field_receipts.append({'header': header, 'command': off, 'text': text, 'group': row['id']})
        if len(parts) > len(records):
            assert row['role'] in ('body', 'debug_body')
            record = records[-1]
            off = record['command']
            op, np, size = commands[off]
            assert op == 1210 and np == 1 and (u(original, off + 12) == off + 24)
            length = u(original, record['header'] + 12)
            assert original[record['header'] + 16 + length:off + size] == b'\x00' * 4
            anchor = off + size
            assert anchor not in inserts
            sequence = []
            for text in parts[len(records):]:
                value = encode(text) + b'\x00'
                value = value.ljust(len(value) + 3 & ~3, b'\x00')
                command = bytearray(original[off:off + 24]) + bytearray(struct.pack('<4I', 0, len(value) // 4, 1, len(value))) + value + b'\x00' * 4
                put(command, 8, len(command))
                put(command, 12, 0)
                sequence.append(command)
            inserts[anchor] = sequence
            assert anchor not in edits
            edits[anchor] = (0, b''.join(sequence))
    offsets = sorted(edits)
    ends = []
    cumulative = []
    delta = 0
    chunks = []
    last = 0
    for at in offsets:
        length, value = edits[at]
        assert at >= last
        chunks.extend((original[last:at], value))
        last = at + length
        ends.append(last)
        delta += len(value) - length
        cumulative.append(delta)
    chunks.append(original[last:])
    output = bytearray(b''.join(chunks))

    def translate(p):
        i = bisect_right(ends, p) - 1
        return p + (cumulative[i] if i >= 0 else 0)
    extra_commands = []
    extra_refs = []
    for anchor, sequence in inserts.items():
        start = translate(anchor) - len(edits[anchor][1])
        patched = []
        for command in sequence:
            put(command, 12, start + 24)
            output[start:start + len(command)] = command
            extra_commands.append(start)
            extra_refs.append(start + 12)
            patched.append(command)
            start += len(command)
        edits[anchor] = (0, b''.join(patched))
    writes = {}
    for field in refs:
        target = u(original, field)
        i = bisect_left(offsets, target) - 1
        assert i < 0 or target >= ends[i], (hex(field), hex(target))
        assert target not in edits or edits[target][0] == 0
        writes[field] = translate(target)
    writes.update({off + 8: commands[off][2] + d for off, d in deltas.items()})
    for at, (length, value) in edits.items():
        if length:
            writes[at - 12] = len(value) // 4
            writes[at - 4] = len(value)
    for field, value in writes.items():
        put(output, translate(field), value)
    new_commands, new_refs = layout(output, 1)
    assert list(new_commands) == sorted([translate(p) for p in commands] + extra_commands)
    assert [p for p in new_refs if p not in set(extra_refs)] == [translate(p) for p in refs]
    for field in refs:
        assert u(output, translate(field)) == translate(u(original, field))
    for row in field_receipts:
        at = translate(row['header'])
        length = u(output, at + 12)
        actual = decode(bytes(output[at + 16:at + 16 + length]).rstrip(b'\x00'))
        assert actual == row['text']
        row['new_header'] = at
        row['new_command'] = translate(row['command'])
    for field in writes:
        put(output, translate(field), u(original, field))
    reverse = []
    last = 0
    for at in offsets:
        length, value = edits[at]
        p = translate(at) - (len(value) if not length else 0)
        assert output[p:p + len(value)] == value
        reverse.extend((output[last:p], original[at:at + length]))
        last = p + len(value)
    reverse.append(output[last:])
    assert b''.join(reverse) == original
    for field, value in writes.items():
        put(output, translate(field), value)
    return (bytes(output), {'commands_before': len(commands), 'commands_after': len(new_commands), 'references': len(refs), 'translated_fields': len(field_receipts), 'duplicate_physical_choices': duplicates, 'inserted_soft_body_commands': len(extra_commands), 'inverse_byte_identity': True, 'source_sha256': hashlib.sha256(original).hexdigest(), 'output_sha256': hashlib.sha256(output).hexdigest(), 'field_receipts': field_receipts})

def main():
    encode, decode = codec()
    groups = defaultdict(list)
    for line in (HERE / 'reports/layout_frozen.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        groups[row['file']].append(row)
    out = HERE / 'scripts_ready'
    out.mkdir(exist_ok=True)
    proofs = {}
    counts = Counter()
    receipts = HERE / 'reports/script_field_readback.jsonl'
    with receipts.open('w', encoding='utf-8') as stream:
        for name, rows in sorted(groups.items()):
            original = (HERE / 'original_members/GAME' / name).read_bytes()
            data, proof = rewrite(original, rows, encode, decode)
            target = out / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(data)
            for row in proof.pop('field_receipts'):
                stream.write(json.dumps(dict(file=name, **row), ensure_ascii=False) + '\n')
            proofs[name] = proof
            for key, value in proof.items():
                if type(value) == int:
                    counts[key] += value
    result = {'counts': dict(counts), 'scripts': proofs, 'runtime_tested': False}
    (HERE / 'reports/script_rebuild_proof.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print(dict(counts), flush=True)
if __name__ == '__main__':
    main()
