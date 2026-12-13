# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Kogado Omnibus PE32: constant arguments to native text/choice wrappers."""
from pathlib import Path
from collections import Counter
import hashlib
import capstone
import pefile
WRAPPERS = {343518: ('text', 3), 345953: ('text', 4), 345793: ('text', 5), 340418: ('choice', 2), 343503: ('choice', 3)}

def extract_omnibus(path, wrap):
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    assert digest == '08a21f2d29229d24a931bc140b6f749f7abc4cf8ed715ac1969dbd93236e98d9', 'Unverified Omnibus build'
    pe = pefile.PE(str(path))
    base = pe.OPTIONAL_HEADER.ImageBase
    assert pe.OPTIONAL_HEADER.Magic == 267 and base == 268435456
    cs = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    cs.detail = True
    cs.skipdata = True
    code = next((s for s in pe.sections if s.Name.rstrip(b'\x00') == b'.text'))
    ins = list(cs.disasm(code.get_data(), base + code.VirtualAddress))
    kinds, bodies = ({}, {})
    for rva, signature in WRAPPERS.items():
        va = base + rva
        first = next(cs.disasm(pe.get_data(rva, 8), va))
        assert first.mnemonic == 'jmp' and first.operands[0].type == capstone.x86.X86_OP_IMM
        target = first.operands[0].imm
        body = list(cs.disasm(pe.get_data(target - base, 600), target))
        ret = next((x for x in body if x.mnemonic == 'ret'))
        assert ret.operands[0].imm == signature[1] * 4
        if signature[0] == 'text':
            assert any((x.mnemonic == 'mov' and x.op_str.endswith('[edx + 0x60]') for x in body))
        kinds[va] = kinds[target] = signature
        bodies[hex(va)] = hex(target)
    cache = {}

    def string(va):
        if va == 0:
            return ''
        if va in cache:
            return cache[va]
        assert va % 2 == 0
        sec = next((s for s in pe.sections if base + s.VirtualAddress <= va < base + s.VirtualAddress + s.SizeOfRawData), None)
        assert sec is not None and sec.Name.rstrip(b'\x00') in (b'.rdata', b'.data'), hex(va)
        data = pe.get_data(va - base, 8192)
        end = 0
        while end + 2 <= len(data) and data[end:end + 2] != b'\x00\x00':
            end += 2
        assert end + 2 <= len(data), hex(va)
        text = data[:end].decode('utf-16le')
        assert all((ord(c) >= 32 or c in '\t\r\n' for c in text)), (hex(va), text)
        cache[va] = text
        return text
    rows, ledger = ([], [])
    counts = Counter()
    max_line = 0
    for j, x in enumerate(ins):
        if x.id == 0 or x.mnemonic != 'call' or x.operands[0].type != capstone.x86.X86_OP_IMM:
            continue
        target = x.operands[0].imm
        if target not in kinds:
            continue
        kind, arity = kinds[target]
        args = []
        for y in reversed(ins[max(0, j - 32):j]):
            if y.mnemonic in ('call', 'ret') or y.mnemonic.startswith('j'):
                break
            if y.mnemonic == 'push':
                assert y.operands[0].type == capstone.x86.X86_OP_IMM, (hex(x.address), y.op_str)
                args.append(y.operands[0].imm)
        assert len(args) == arity, (hex(x.address), kind, args)
        item = dict(source='Omnibus2008', call_rva=hex(x.address - base), helper_rva=hex(target - base), argument_values=[hex(v) for v in args], output_lines=[])
        if kind == 'text':
            speaker = string(args[0])
            body_lines = [string(v) for v in args[2:]]
            assert not any(('\r' in s or '\n' in s for s in body_lines))
            body = ''.join(body_lines)
            max_line = max(max_line, *(len(s) for s in body_lines))
            values = [wrap(speaker, body)] if body.strip() else []
            item.update(speaker=speaker, payload=body_lines, voice=args[1], disposition='empty-text' if not values else 'dialogue' if speaker.strip() else 'narration')
        else:
            values = [string(v) for v in args]
            assert all((s.strip() for s in values))
            item.update(payload=values, disposition='choice')
        for value in values:
            assert value.strip() and '\r' not in value and ('\n' not in value)
            rows.append(value)
            item['output_lines'].append(len(rows))
        counts[kind, arity] += 1
        ledger.append(item)
    assert counts['text', 3] and counts['text', 4] and counts['text', 5]
    return (rows, ledger, dict(calls=len(ledger), text_calls=sum((n for (k, a), n in counts.items() if k == 'text')), choice_calls=sum((n for (k, a), n in counts.items() if k == 'choice')), choice_rows=sum((len(x['output_lines']) for x in ledger if x['disposition'] == 'choice')), counts={f'{k}-{a}': n for (k, a), n in counts.items()}, decoded_pointers=len(cache), max_source_line_characters=max_line, empty_text_calls=sum((x['disposition'] == 'empty-text' for x in ledger)), wrapper_bodies=bodies, source_sha256=digest))
