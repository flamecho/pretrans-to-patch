"""Verify text growth and relocation of native branch and script label offsets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import struct
from audit_yamiiro import pak, instructions, u16, yami
from yamiiro_address_audit import fields, decode_labels

def repack(native, replace):
    layout = pak(native)
    b = layout['block']
    out = bytearray(native[:layout['header']])
    moved = {}
    for i, ((p, n), name) in enumerate(zip(layout['entries'], layout['names'])):
        payload = replace.get(name, native[p:p + n])
        start = len(out)
        assert start % b == 0
        out.extend(payload)
        out.extend(b'\x00' * (-len(payload) % b))
        struct.pack_into('<II', out, layout['table'] + 8 * i, start // b, len(payload))
        moved[name] = (start, len(payload))
    result = pak(out)
    assert result['names'] == layout['names'] and result['entries'] == list(moved.values())
    for (p, n), name, (q, m) in zip(layout['entries'], layout['names'], result['entries']):
        assert out[q:q + m] == replace.get(name, native[p:p + n]), name
    return bytes(out)

def encode_labels(raw):
    index = {}
    word = raw[0]
    following = 257
    codes = []
    for char in raw[1:]:
        pair = (word, char)
        if pair in index:
            word = index[pair]
            continue
        codes.append(word)
        index[pair] = following
        following += 1
        word = char
    codes.append(word)
    out = b'LZW\x00' + struct.pack('<IIII', len(raw), 1, len(codes), len(raw)) + struct.pack('<%dH' % len(codes), *codes)
    assert decode_labels(out) == raw
    return out

def rewrite(native, edits, additional=None, instruction_replacements=None):
    directory = pak(native)
    raws = {n: native[p:p + s] for n, (p, s) in zip(directory['names'], directory['entries'])}
    branches, counts, cross, labels, label_rows = fields(native)
    slices = defaultdict(dict)
    maps = {}
    new = {}
    for member, replacements in (instruction_replacements or {}).items():
        assert member in raws
        starts = {pos: size for pos, size, _, _ in instructions(raws[member])}
        for pos, payload in replacements.items():
            assert pos in starts and len(payload) >= 4
            size = u16(payload, 0)
            assert size >= 4 and len(payload) == size + (size & 1)
            assert payload[2:4] == raws[member][pos + 2:pos + 4]
            slices[member][pos] = payload
    for name, field, value, *inner in edits:
        if inner:
            pos, relative = inner
            assert field == pos + relative - 4
        else:
            pos = field - 2
            relative = 12
        raw = raws[name]
        old_size = u16(raw, pos)
        assert raw[pos + 2:pos + 4] == (b'(\x01' if inner else b'$\x03')
        n = u16(raw, pos + relative - 2)
        chunk = value.encode('utf-16le')
        assert len(chunk) % 2 == 0
        tail = raw[pos + relative + 2 * n:pos + old_size]
        assert tail[:2] == b'\x00\x00'
        length = relative + len(chunk) + len(tail)
        payload = struct.pack('<H', length) + raw[pos + 2:pos + relative - 2] + struct.pack('<H', len(chunk) // 2) + chunk + tail
        assert pos not in slices[name] and length % 2 == old_size % 2
        slices[name][pos] = payload + raw[pos + old_size:pos + old_size + (length & 1)]
    for name, raw in raws.items():
        if name.startswith('_') and (not name.startswith('_varset')):
            continue
        out = bytearray()
        move = {}
        for pos, n, op, flag in instructions(raw):
            move[pos] = len(out)
            data = raw[pos:pos + (n + 1 & ~1)]
            out.extend(slices[name].get(pos, data))
        move[len(raw)] = len(out)
        maps[name] = move
        new[name] = out
    fields_by_name = defaultdict(list)
    for member, field, target, address in branches:
        fields_by_name[member].append((field, target, address))
    for member, refs in fields_by_name.items():
        starts = sorted(maps[member])
        idx = 0
        for field, target, address in sorted(refs):
            while starts[idx + 1] <= field:
                idx += 1
            command = starts[idx]
            assert command not in slices[member]
            relocated = maps[member][command] + field - command
            assert new[member][relocated:relocated + 4] == raws[member][field:field + 4]
            struct.pack_into('<I', new[member], relocated, maps[target][address])
    label_lines = labels.decode('utf-8').split('\r\n')
    ordered = [n for n in directory['names'] if n in maps]
    for n, member in enumerate(ordered, 1):
        label_lines[n] = re.sub(':(\\d+)\\(', lambda m: f':{maps[member][int(m[1])]}(', label_lines[n])
    new['_scr_label'] = encode_labels('\r\n'.join(label_lines).encode('utf-8'))
    if additional:
        assert not set(additional) & set(new)
        new.update(additional)
    result = repack(native, {name: bytes(payload) for name, payload in new.items() if payload != raws[name]})
    refs2, stats2, cross2, labels2, rows2 = fields(result)
    assert counts == stats2
    assert [(r['member'], r['label'], maps[r['member']][r['offset']], r['source_line']) for r in label_rows] == [(r['member'], r['label'], r['offset'], r['source_line']) for r in rows2]
    assert len(refs2) == len(branches) and len(cross) == len(cross2)
    for (before, field, scene, address), (after, field2, scene2, address2) in zip(branches, refs2):
        assert (before, scene, maps[scene][address]) == (after, scene2, address2)
    for member, p, target in cross:
        assert [member, maps[member][p], target] in cross2
    return (result, {'edited_text_records': len(edits), 'jump_targets': len(refs2), 'scenes_calls': len(cross2), 'relocated_labels': len(rows2), 'runtime_tested': False, 'prototype_only': True})

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    a = p.parse_args()
    w = a.work
    raw = (w / 'resources/SCRIPT.PAK').read_bytes()
    directory = pak(raw)
    segments = json.loads((w / 'text_positions.json').read_text('utf-8'))['segments']
    selected = {}
    for row in segments:
        original = row['text']
        translated = row['translation']
        scene = row['scene']
        if any((c in original for c in '$@\n\r')) or any((c in translated for c in '$@\n\r\u200b')):
            continue
        delta = len(translated.encode('utf-16le')) - len(original.encode('utf-16le'))
        if delta <= 0 or (scene in selected and delta <= selected[scene][0]):
            continue
        selected[scene] = (delta, row)
    edits = [(directory['names'][i], r['offset'] - directory['entries'][i][0], r['translation']) for i, (_, r) in sorted(selected.items())]
    result, proof = rewrite(raw, edits)
    out = w / 'relocation_proof'
    out.mkdir(exist_ok=True)
    (out / 'SCRIPT.PAK').write_bytes(result)
    (out / 'proof.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf-8')
    print('Actual expanding-text relocation proof PASS', proof, flush=True)
if __name__ == '__main__':
    main()
