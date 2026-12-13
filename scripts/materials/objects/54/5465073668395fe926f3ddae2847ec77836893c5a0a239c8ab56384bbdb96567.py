"""Garnet PSP STCM2: guarded typed relocation, inverse and opaque-byte proof."""
from bisect import bisect_right
from collections import Counter, defaultdict
import hashlib
import json
import struct
from script_native import W, parse, u
from full_font import FullFont

def put(data, at, value):
    struct.pack_into('<I', data, at, value)

def object_bytes(raw):
    assert b'\x00' not in raw
    payload = raw + b'\x00'
    payload += b'\x00' * (-len(payload) % 4)
    return struct.pack('<4I', 0, len(payload) // 4, 1, len(payload)) + payload

def references(data, commands, exports):
    refs = [32]
    starts = {c['offset'] for c in commands}
    code = commands[0]['offset']
    for c in commands:
        p = c['offset']
        if c['call']:
            assert c['op'] in starts
            refs.append(p + 4)
        for index, (a, b, z) in enumerate(c['args']):
            at = p + 16 + index * 12
            if 0 < a < 1073741824:
                assert a % 4 == 0 and 92 <= a < u(data, 32) - 12
                assert u(data, a) in (0, 1), (hex(p), hex(a))
                refs.append(at)
            if a == 4294967105:
                assert b in starts and z == 4278190080
                refs.append(at + 4)
            elif 0 < b < 1073741824:
                assert a == 928 and b == 848 and (z == 4278190080) and (b < code)
                refs.append(at + 4)
            assert z == 0 or z >= 1073741824
    export = u(data, 32)
    for index, (name, target) in enumerate(exports):
        assert target in starts
        refs.append(export + index * 40 + 36)
    return refs

def rewrite(data, targets, soft_lines, font):
    cmds, exports = parse(data)
    refs = references(data, cmds, exports)
    commands = {c['offset']: c for c in cmds}
    fields = {f['offset']: (c, f) for c in cmds for f in c['fields']}
    assert set(targets) <= fields.keys()
    changes = []
    sizes = Counter()
    for at, target in sorted(targets.items()):
        c, f = fields[at]
        assert not c['call'] and c['op'] in (210, 212, 216, 231, 471)
        original = f['raw']
        assert not any(original[original.index(0):])
        value = object_bytes(font.encode(target))
        before = 16 + f['length']
        changes.append(dict(at=at, length=before, new=value, role='text'))
        sizes[c['offset']] += len(value) - before
    for owner, lines in sorted(soft_lines.items()):
        c = commands[owner]
        assert not c['call'] and c['op'] == 210 and (c['param_count'] == 1) and (len(c['fields']) == 1)
        assert not c['opaque_tail'] and c['args'][0][1:] == (4278190080, 4278190080), c
        values = [object_bytes(font.encode(line)) for line in lines]
        insertion = bytearray()
        for value in values:
            insertion.extend(struct.pack('<4I', 0, 210, 1, 28 + len(value)))
            insertion.extend(struct.pack('<3I', 0, 4278190080, 4278190080))
            insertion.extend(value)
        changes.append(dict(at=owner + c['size'], length=0, new=bytes(insertion), role='soft_line'))
    changes.sort(key=lambda e: (e['at'], e['length']))
    ends, deltas = ([], [])
    delta = 0
    pieces = []
    last = 0
    for e in changes:
        at = e['at']
        assert last <= at
        pieces.append(data[last:at])
        e['new_at'] = at + delta
        pieces.append(e['new'])
        last = at + e['length']
        delta += len(e['new']) - e['length']
        ends.append(last)
        deltas.append(delta)
    pieces.append(data[last:])
    output = bytearray(b''.join(pieces))

    def shift(at):
        i = bisect_right(ends, at) - 1
        return at + (deltas[i] if i >= 0 else 0)
    replaced = [(e['at'], e['at'] + e['length']) for e in changes if e['length']]
    replace_starts = [a for a, b in replaced]
    writes = {}
    for at in refs:
        value = u(data, at)
        i = bisect_right(replace_starts, value) - 1
        assert i < 0 or value == replaced[i][0] or value >= replaced[i][1], (hex(at), hex(value))
        writes[at] = shift(value)
    for owner, change in sizes.items():
        writes[owner + 12] = commands[owner]['size'] + change
    for at, value in writes.items():
        put(output, shift(at), value)
    added = []
    for e in changes:
        if e['role'] != 'soft_line':
            continue
        at = e['new_at']
        end = at + len(e['new'])
        while at < end:
            put(output, at + 16, at + 28)
            added.append(at)
            at += u(output, at + 12)
        assert at == end
    parsed, new_exports = parse(output)
    assert len(parsed) == len(cmds) + len(added)
    assert [c['offset'] for c in parsed if c['offset'] not in set(added)] == [shift(c['offset']) for c in cmds]
    assert new_exports == [(name, shift(target)) for name, target in exports]
    new_refs = references(output, parsed, new_exports)
    assert len(new_refs) == len(refs) + len(added)
    for at in refs:
        assert u(output, shift(at)) == shift(u(data, at))
    inverse = bytearray(output)
    for at in writes:
        put(inverse, shift(at), u(data, at))
    original_parts = []
    old_last = new_last = 0
    for e in changes:
        at, pos = (e['at'], e['new_at'])
        assert data[old_last:at] == inverse[new_last:pos]
        original_parts.extend((inverse[new_last:pos], data[at:at + e['length']]))
        old_last = at + e['length']
        new_last = pos + len(e['new'])
    assert data[old_last:] == inverse[new_last:]
    original_parts.append(inverse[new_last:])
    assert b''.join(original_parts) == data
    output_fields = {f['offset']: f for c in parsed for f in c['fields']}
    for at, target in targets.items():
        f = output_fields[shift(at)]
        assert font.decode(f['raw'].split(b'\x00')[0]) == target
    return (bytes(output), dict(commands_before=len(cmds), commands_after=len(parsed), translated_objects=len(targets), soft_lines_added=len(added), typed_references=len(refs), inverse_exact=True, untouched_bytes_exact=True, branch_callee_export_identities_preserved=True), {at: shift(at) for at in targets})

def main():
    font = FullFont((W / 'build/N2_full_required.uf').read_bytes(), json.loads((W / 'build/character_keys.json').read_text('utf8')))
    targets = json.loads((W / 'translation/field_targets.json').read_text('utf8'))
    extra = json.loads((W / 'translation/soft_D2_insertions.json').read_text('utf8'))
    by_file, extra_by_file = (defaultdict(dict), defaultdict(dict))
    for key, target in targets.items():
        script, field = key.split(':')
        by_file[script][int(field, 16)] = target
    for key, lines in extra.items():
        script, command = key.split(':')
        extra_by_file[script][int(command, 16)] = lines
    dest = W / 'build/scripts'
    dest.mkdir(exist_ok=True)
    reports = []
    positions = {}
    for source in sorted((W / 'data0').glob('*.stcm2')):
        data = source.read_bytes()
        rebuilt, proof, new_positions = rewrite(data, by_file[source.stem], extra_by_file[source.stem], font)
        (dest / source.name).write_bytes(rebuilt)
        proof.update(file=source.name, source_sha256=hashlib.sha256(data).hexdigest(), target_sha256=hashlib.sha256(rebuilt).hexdigest(), bytes_before=len(data), bytes_after=len(rebuilt))
        reports.append(proof)
        positions[source.stem] = {str(a): b for a, b in new_positions.items()}
        if len(reports) % 50 == 0:
            print('Rewritten and inverse-verified', len(reports), '/521', flush=True)
    assert len(reports) == 521
    (W / 'build/script_rewrite_proof.json').write_text(json.dumps(dict(files=reports, runtime_tested=False), indent=2), encoding='utf8')
    (W / 'build/rewritten_field_positions.json').write_text(json.dumps(positions), encoding='utf8')
    print(dict(files=len(reports), translated_objects=sum((r['translated_objects'] for r in reports)), added_soft_lines=sum((r['soft_lines_added'] for r in reports)), source_bytes=sum((r['bytes_before'] for r in reports)), target_bytes=sum((r['bytes_after'] for r in reports)), inverse_all=True))
if __name__ == '__main__':
    main()
