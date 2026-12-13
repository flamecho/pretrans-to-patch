"""Title-scoped lossless native writers with independent reader checks."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9208fd1311 as _ptp_config
import copy
import json
import struct
import sys
from pathlib import Path
import zstandard
SKILL = Path(_ptp_config.value('input_f056c9cf88'))
sys.path.insert(0, str(SKILL))
from _lib.bezel_voltage import bin_strings, members, scb, unpack
from _lib.lua52 import OPNAMES, decode, parse, walk
from preview_intake import layout, sarc
from native_layout_guard import sarc_contracts
from native_bea_stream_guard import reorder_encoded_payloads, stream_contracts

def aligned(n, a=16):
    return (n + a - 1) // a * a

def bea_replace(data, changes):
    """Preserve native directory order and exact encoded unchanged members."""
    assert not stream_contracts(data)['issues'], 'Source violates native streaming order'
    original = {m[0]: m for m in members(data)}
    assert changes.keys() <= original.keys()
    changes = {k: v for k, v in changes.items() if v != unpack(data, original[k])}
    if not changes:
        return data
    count = struct.unpack_from('<H', data, 32)[0]
    table = struct.unpack_from('<Q', data, 40)[0]
    nodes = {}
    for off in struct.unpack_from(f'<{count}Q', data, table):
        if data[off:off + 5] == b'ASST0':
            noff = struct.unpack_from('<Q', data, off + 40)[0]
            size = struct.unpack_from('<H', data, noff)[0]
            nodes[data[noff + 2:noff + 2 + size].decode('utf-8')] = off
    out = bytearray(data)
    for name, raw in changes.items():
        compression = original[name][4]
        encoded = zstandard.ZstdCompressor(level=15, write_content_size=True).compress(raw) if compression == 2 else raw
        assert compression in (0, 2)
        start = aligned(len(out))
        out.extend(b'\x00' * (start - len(out)))
        out.extend(encoded)
        struct.pack_into('<II', out, nodes[name] + 20, len(encoded), len(raw))
        struct.pack_into('<Q', out, nodes[name] + 32, start)
    out = bytes(out)
    if stream_contracts(out)['issues']:
        out = reorder_encoded_payloads(out)
    new = {m[0]: m for m in members(out)}
    assert new.keys() == original.keys()
    for name, old in original.items():
        if name in changes:
            assert unpack(out, new[name]) == changes[name]
        else:
            current = new[name]
            assert current[:3] == old[:3] and current[4] == old[4]
            assert out[current[3]:current[3] + current[1]] == data[old[3]:old[3] + old[1]]
    assert not stream_contracts(out)['issues']
    return out

def scb_replace(raw, selectors):
    """Selectors: (command byte offset, argument index) -> (expected, target)."""
    strings, commands, labels = scb(raw)
    code, code_len, aux, aux_len, index, index_len, pool, pool_len = struct.unpack_from('<8I', raw, 8)
    offsets = list(struct.unpack_from(f'<{len(strings)}I', raw, index + 4))
    old_code = bytearray(raw[code:aux])
    new_pool = bytearray(raw[pool:])
    lookup = {s: i for i, s in enumerate(strings)}
    cmd_map = {off: (op, args) for off, op, args in commands}
    for (off, arg), (expected, target) in selectors.items():
        op, args = cmd_map[off]
        assert op in (11, 12, 19)
        assert arg == 0 if op != 19 else arg % 3 == 0
        assert strings[args[arg]] == expected
        assert '\x00' not in target
        if target not in lookup:
            lookup[target] = len(offsets)
            offsets.append(len(new_pool))
            new_pool.extend(target.encode('utf-8') + b'\x00')
        struct.pack_into('<I', old_code, off - code + 4 + arg * 4, lookup[target])
    new_index = struct.pack(f'<{len(offsets) + 1}I', len(offsets), *offsets)
    out = bytearray(raw[:40]) + old_code + raw[aux:index] + new_index + new_pool
    struct.pack_into('<8I', out, 8, 40, code_len, aux, aux_len, index, len(new_index), index + len(new_index), len(new_pool))
    out = bytes(out)
    ns, nc, nl = scb(out)
    assert ns[:len(strings)] == strings and nl == labels
    assert len(nc) == len(commands) and out[aux:index] == raw[aux:index]
    for (off, op, args), (noff, nop, nargs) in zip(commands, nc):
        assert (off, op, len(args)) == (noff, nop, len(nargs))
        for j, (a, b) in enumerate(zip(args, nargs)):
            if (off, j) in selectors:
                assert ns[b] == selectors[off, j][1]
            else:
                assert a == b
    return out

def bin_replace(raw, changes):
    ss = bin_strings(raw)
    table, base = struct.unpack_from('<II', raw, 20)
    assert changes.keys() <= set(range(len(ss)))
    for i, (expected, target) in changes.items():
        assert ss[i] == expected and '\x00' not in target
        ss[i] = target
    pool, offsets = (bytearray(), [])
    for value in ss:
        offsets.append(len(pool))
        pool.extend(value.encode('utf-8') + b'\x00')
    out = raw[:table] + struct.pack(f'<{len(offsets)}I', *offsets) + pool
    assert out[:table] == raw[:table] and base == table + len(offsets) * 4
    assert bin_strings(out) == ss
    return out

def sarc_replace(raw, changes):
    assert not sarc_contracts(raw)['issues'], 'Input SARC violates native layout contracts'
    original = dict(sarc(raw))
    assert changes.keys() <= original.keys()
    header = struct.unpack_from('<H', raw, 4)[0]
    sfat, count = struct.unpack_from('<HH', raw, header + 4)
    nodes = header + sfat
    payload = struct.unpack_from('<I', raw, 12)[0]
    out = bytearray(raw[:payload])
    for i, (name, data) in enumerate(original.items()):
        replacement = changes.get(name, data)
        required_alignment = 128
        if replacement[:4] == b'BNTX':
            assert replacement[12:14] == b'\xff\xfe'
            exponent = replacement[14]
            assert 4 <= exponent <= 16
            required_alignment = max(required_alignment, 1 << exponent)
        start = aligned(len(out), required_alignment)
        out.extend(b'\x00' * (start - len(out)))
        out.extend(replacement)
        struct.pack_into('<II', out, nodes + i * 16 + 8, start - payload, len(out) - payload)
    struct.pack_into('<I', out, 8, len(out))
    out = bytes(out)
    after = dict(sarc(out))
    assert len(after) == count and after.keys() == original.keys()
    for name, data in original.items():
        assert after[name] == changes.get(name, data)
    assert not sarc_contracts(out)['issues'], 'Output SARC violates native layout contracts'
    return out

def bflyt_replace(raw, changes):
    """Append UTF16 strings inside selected txt1 sections, retaining all geometry."""
    before = layout(raw)
    targets = {r['section_offset']: r for r in before['text_panes']}
    assert changes.keys() <= targets.keys()
    head = struct.unpack_from('<H', raw, 6)[0]
    pos, out = (head, bytearray(raw[:head]))
    while pos < len(raw):
        size = struct.unpack_from('<I', raw, pos + 4)[0]
        block = bytearray(raw[pos:pos + size])
        if pos in changes:
            expected, target = changes[pos]
            assert targets[pos]['text'] == expected and '\x00' not in target
            text = target.encode('utf-16-le') + b'\x00\x00'
            old_capacity = max(struct.unpack_from('<2H', block, 84))
            capacity = max(old_capacity, len(text))
            assert capacity < 65536
            start = aligned(len(block), 4)
            block.extend(b'\x00' * (start - len(block)))
            block.extend(text + b'\x00' * (capacity - len(text)))
            block.extend(b'\x00' * (aligned(len(block), 4) - len(block)))
            struct.pack_into('<I', block, 100, start)
            struct.pack_into('<HH', block, 84, capacity, len(text))
            struct.pack_into('<I', block, 4, len(block))
        out.extend(block)
        pos += size
    struct.pack_into('<I', out, 12, len(out))
    out = bytes(out)
    after = layout(out)
    assert len(before['text_panes']) == len(after['text_panes'])
    for a, b in zip(before['text_panes'], after['text_panes']):
        target = changes.get(a['section_offset'], (a['text'], a['text']))[1]
        assert b['text'] == target and b['buffer_bytes'] >= a['buffer_bytes']
        assert {k: v for k, v in a.items() if k not in ('text', 'section_offset', 'buffer_bytes')} == {k: v for k, v in b.items() if k not in ('text', 'section_offset', 'buffer_bytes')}
    return out

def lua_string(s):
    if s is None:
        return struct.pack('<Q', 0)
    b = s.encode('utf-8') + b'\x00'
    return struct.pack('<Q', len(b)) + b

def lua_proto(p):

    def seq(items):
        return struct.pack('<I', len(items)) + b''.join(items)
    cs = []
    for c in p['consts']:
        if c is None:
            cs.append(b'\x00')
        elif isinstance(c, bool):
            cs.append(b'\x01' + bytes([c]))
        elif isinstance(c, (int, float)):
            cs.append(b'\x03' + struct.pack('<d', c))
        else:
            cs.append(b'\x04' + lua_string(c))
    return struct.pack('<IIBBB', p['line'], p['lastline'], p['params'], p['vararg'], p['stack']) + seq([struct.pack('<I', c) for c in p['code']]) + seq(cs) + seq([lua_proto(q) for q in p['protos']]) + seq([bytes(pair) for pair in p['upvalues']]) + lua_string(p['source']) + seq([struct.pack('<I', c) for c in p['lines']]) + seq([lua_string(n) + struct.pack('<II', a, b) for n, a, b in p['locals']]) + seq([lua_string(n) for n in p['upnames']])

def lua_write(raw, p):
    assert raw[:4] == b'BZLA'
    out = raw[:38] + lua_proto(p)
    assert parse(out[20:]) == p
    return out

def ins(op, a=0, b=0, c=0, bx=None):
    value = OPNAMES.index(op) | a << 6
    if bx is not None:
        assert 0 <= bx < 262144
        return value | bx << 14
    assert 0 <= b < 512 and 0 <= c < 512 and (0 <= a < 256)
    return value | b << 23 | c << 14

def lua_normalize_display(p, after_pc, reg, substitutions, outer_vararg=None):
    """Insert display-only string:gsub; relocate branches and debug scopes."""
    old = list(p['code'])
    original_stack = p['stack']
    temp = original_stack
    assert temp + 4 < 250

    def const(value):
        if value not in p['consts']:
            p['consts'].append(value)
        return p['consts'].index(value)
    gsub = const('gsub')
    assert gsub < 256
    added = []
    for source, target in substitutions.items():
        added += [ins('SELF', temp, reg, 256 + gsub), ins('LOADK', temp + 2, bx=const(source)), ins('LOADK', temp + 3, bx=const(target)), ins('CALL', temp, 4, 2), ins('MOVE', reg, temp)]
    n = len(added)
    if outer_vararg is not None:
        op, a, b, c, _ = decode(old[after_pc])
        assert op == 'CALL' and a == reg and (c == 0)
        old[after_pc] = ins('CALL', a, b, 2)
        op, a, b, c, _ = decode(old[after_pc + 1])
        assert op == 'CALL' and b == 0
        old[after_pc + 1] = ins('CALL', a, outer_vararg, c)

    def new_pc(pc):
        return pc + (n if pc > after_pc else 0)
    for pc, word in enumerate(old):
        op, a, b, c, bx = decode(word)
        if op in ('JMP', 'FORLOOP', 'FORPREP', 'TFORLOOP'):
            target = pc + 1 + bx - 131071
            assert 0 <= target <= len(old)
            old[pc] = ins(op, a, bx=new_pc(target) - (new_pc(pc) + 1) + 131071)
    p['code'] = old[:after_pc + 1] + added + old[after_pc + 1:]
    if p['lines']:
        p['lines'][after_pc + 1:after_pc + 1] = [p['lines'][after_pc]] * n
    p['locals'] = [(s, new_pc(a), new_pc(b)) for s, a, b in p['locals']]
    p['stack'] = temp + 4
    return {'after_pc': after_pc, 'result_register': reg, 'inserted_instructions': n, 'original_stack': original_stack, 'new_stack': p['stack'], 'substitutions': substitutions}
