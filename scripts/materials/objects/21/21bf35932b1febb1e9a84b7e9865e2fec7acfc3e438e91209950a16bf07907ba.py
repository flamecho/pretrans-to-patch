# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified Kogado Royale PE32 calls, control-flow arguments and item names."""
from pathlib import Path
from collections import Counter
from itertools import product
import hashlib, re, struct, heapq
import capstone, pefile
SOURCE_HASH = '441a64b5d938b7bc66684326fe413ce1d16c4494e8e16aa2d9f7acd8df8b8684'
WRAP = {4919: ('text', 3, True), 4962: ('text', 4, True), 5023: ('text', 5, True), 5091: ('text', 2, False), 5132: ('text', 3, False), 5192: ('text', 4, False), 5259: ('choice', 2, False), 5304: ('choice', 3, False)}
REGS = {'eax', 'ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp', 'esp'}
BOTTOM = ('bottom',)

def disassemble(pe):
    P = pe
    B = pe.OPTIONAL_HEADER.ImageBase
    S = next((s for s in P.sections if s.Name.rstrip(b'\x00') == b'.text'))
    D = S.get_data()
    LO = B + S.VirtualAddress
    HI = LO + len(D)
    C = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    C.skipdata = True
    LINEAR = list(C.disasm_lite(D, LO))
    C.skipdata = False
    SEEDS = {B + e.address for e in P.DIRECTORY_ENTRY_EXPORT.symbols}
    for block in P.DIRECTORY_ENTRY_BASERELOC:
        for r in block.entries:
            if r.type == 3:
                a = int.from_bytes(P.get_data(r.rva, 4), 'little')
                if LO <= a < HI:
                    SEEDS.add(a)
    TABLESTARTS = set()
    for a in SEEDS:
        raw = P.get_data(a - B, 12)
        if len(raw) == 12 and all((LO <= v < HI for v in struct.unpack('<3I', raw))):
            TABLESTARTS.add(a)
    for a, z, m, op in LINEAR:
        if m == 'jmp' and '*4 + 0x' in op:
            table = int(op.split('*4 + ')[1].rstrip(']'), 16)
            if LO <= table < HI:
                TABLESTARTS.add(table)
    MASK = bytearray(len(D))
    TABLES = []
    for a in sorted(TABLESTARTS):
        end = a
        while end + 4 <= HI:
            v = int.from_bytes(D[end - LO:end - LO + 4], 'little')
            if not LO <= v < HI:
                break
            SEEDS.add(v)
            end += 4
        if end > a:
            MASK[a - LO:end - LO] = b'\x01' * (end - a)
            TABLES.append((a, end))
            SEEDS.add(end)
    SEEDS = {a for a in SEEDS if not MASK[a - LO]}
    Q = list(SEEDS)
    heapq.heapify(Q)
    SEEN = set()
    M = {}
    USED = bytearray(len(D))

    def enqueue(a):
        if LO <= a < HI and (not MASK[a - LO]) and (a not in SEEN) and (not USED[a - LO]):
            heapq.heappush(Q, a)
    while Q:
        start = heapq.heappop(Q)
        if start in SEEN or USED[start - LO]:
            continue
        SEEN.add(start)
        last = start
        for a, z, m, op in C.disasm_lite(D[start - LO:start - LO + 1024], start, 128):
            if any(USED[a - LO:a - LO + z]) or any(MASK[a - LO:a - LO + z]):
                break
            M[a] = (a, z, m, op)
            USED[a - LO:a - LO + z] = b'\x01' * z
            last = a + z
            if m == 'call' or m.startswith('j'):
                if op.startswith('0x'):
                    enqueue(int(op, 16))
                if m == 'jmp':
                    break
                if m.startswith('j'):
                    enqueue(last)
                    break
            if m in ['ret', 'retf', 'int3']:
                break
        else:
            enqueue(last)
    supp = 0
    for x in LINEAR:
        a, z, m, op = x
        if not any(USED[a - LO:a - LO + z]) and (not any(MASK[a - LO:a - LO + z])):
            M[a] = x
            supp += 1
    INS = sorted(M.values())
    return (INS, TABLES)

class NativeScript:

    def __init__(self, path, instructions=None):
        path = Path(path)
        assert hashlib.sha256(path.read_bytes()).hexdigest() == SOURCE_HASH, 'Unverified Royale build'
        self.P = pefile.PE(str(path))
        self.BASE = self.P.OPTIONAL_HEADER.ImageBase
        assert self.P.OPTIONAL_HEADER.Magic == 267 and self.BASE == 268435456
        self.INS, self.code_tables = disassemble(self.P) if instructions is None else (instructions, [])
        self.CACHE = {}
        self.VCACHE = {}
        self.ACTIVE = set()
        self.ADDR = {x[0]: i for i, x in enumerate(self.INS)}
        self.TARGETS = {int(x[3], 16) for x in self.INS if x[2].startswith('j') and x[3].startswith('0x')}
        self.PREDS = {}
        for j, x in enumerate(self.INS):
            if x[2] == 'jmp' and '*4 + 0x' in x[3]:
                table = int(x[3].split('*4 + ')[1].rstrip(']'), 16)
                if self.BASE <= table < self.BASE + self.P.OPTIONAL_HEADER.SizeOfImage:
                    raw = self.P.get_data(table - self.BASE, 1024)
                    for k in range(0, len(raw) - 3, 4):
                        a = int.from_bytes(raw[k:k + 4], 'little')
                        if a not in self.ADDR:
                            break
                        self.TARGETS.add(a)
                        self.PREDS.setdefault(self.ADDR[a], []).append(j)
        for j, x in enumerate(self.INS):
            if x[2].startswith('j') and x[3].startswith('0x') and (int(x[3], 16) in self.ADDR):
                self.PREDS.setdefault(self.ADDR[int(x[3], 16)], []).append(j)
            if j and self.INS[j - 1][0] + self.INS[j - 1][1] == x[0] and (self.INS[j - 1][2] not in ['ret', 'retf', 'jmp', 'int3']):
                if x[0] in self.TARGETS:
                    self.PREDS.setdefault(j, []).append(j - 1)
        self.FMAP = {}
        self.formats = []
        for j, x in enumerate(self.INS):
            if x[2] != 'call' or x[3] != '0x100014ec':
                continue
            paths = self.stack_paths(j, 2)
            assert paths, (hex(x[0] - self.BASE), 'format arguments')
            for path in paths:
                ptr = self.operand(path[1])
                text = self.string(ptr)
                rva = x[0] - self.BASE
                self.FMAP.setdefault(rva, []).append(text)
                self.formats.append(dict(call=hex(rva), format_ptr=hex(ptr - self.BASE), text=text))

    def string(self, a):
        assert isinstance(a, int), repr(a)
        if not a:
            return ''
        if a in self.CACHE:
            return self.CACHE[a]
        sec = next((s for s in self.P.sections if self.BASE + s.VirtualAddress <= a < self.BASE + s.VirtualAddress + s.SizeOfRawData), None)
        assert sec is not None and sec.Name.rstrip(b'\x00') in (b'.rdata', b'.data') and (a % 2 == 0), hex(a)
        data = self.P.get_data(a - self.BASE, min(8192, self.BASE + sec.VirtualAddress + sec.SizeOfRawData - a))
        end = next((i for i in range(0, len(data) - 1, 2) if data[i:i + 2] == b'\x00\x00'))
        s = data[:end].decode('utf-16le')
        assert all((ord(c) >= 32 or c in '\r\n\t' for c in s)), (hex(a), repr(s))
        self.CACHE[a] = s
        return s

    def value(self, j, reg):
        key = (j, reg)
        if key in self.VCACHE:
            return self.VCACHE[key]
        if key in self.ACTIVE:
            return BOTTOM
        self.ACTIVE.add(key)
        try:
            result = self.inner_value(j, reg)
            if result != BOTTOM:
                self.VCACHE[key] = result
            return result
        finally:
            self.ACTIVE.remove(key)

    def inner_value(self, j, reg):
        queue = [(j, False)]
        seen = set()
        results = []
        while queue:
            pos, bypass = queue.pop()
            while pos > 0:
                if (pos, bypass) in seen:
                    break
                seen.add((pos, bypass))
                if pos in self.PREDS and (not bypass):
                    for pred in self.PREDS[pos]:
                        p = self.INS[pred]
                        if pred and self.INS[pred - 1][2] == 'test' and (self.INS[pred - 1][3] == f'{reg}, {reg}') and (p[2] in ['jne', 'jnz'] and pred + 1 == pos or (p[2] in ['je', 'jz'] and p[3].startswith('0x') and (self.ADDR.get(int(p[3], 16)) == pos))):
                            results.append(0)
                        else:
                            queue.append((pred + 1, True))
                    break
                n = pos - 1
                a, z, m, op = self.INS[n]
                parts = op.split(', ', 1)
                if not bypass and m in ['jne', 'jnz'] and n and (self.INS[n - 1][2] == 'test') and (self.INS[n - 1][3] == f'{reg}, {reg}'):
                    results.append(0)
                    break
                if m in ['ret', 'retf', 'int3'] or (m == 'jmp' and (not bypass)) or (not bypass and self.INS[n][0] + z != self.INS[pos][0]):
                    results.append(None)
                    break
                if m == 'call' and reg in ['eax', 'ecx', 'edx']:
                    results.append(('format', n) if reg == 'eax' and op == '0x100014ec' else None)
                    break
                if parts[0] == reg and m not in ['cmp', 'test', 'push']:
                    if m == 'mov':
                        rhs = parts[1]
                        results.append(int(rhs, 0) if rhs.startswith(('0x', '-')) or rhs.isdigit() else self.value(n, rhs) if rhs in REGS else ('memory', rhs, n))
                    elif m in ['xor', 'sub'] and parts[1] == reg:
                        results.append(0)
                    elif m == 'lea':
                        results.append(('buffer', parts[1], n))
                    elif m == 'or' and parts[1] in ['0xffffffff', '-1']:
                        results.append(-1)
                    else:
                        results.append(None)
                    break
                pos = n
                bypass = False
            else:
                results.append(None)
        known = [v for v in results if v != BOTTOM]
        if known and all((v == known[0] for v in known)):
            return known[0]
        if known and all((v is not None for v in known)):
            return ('variants', tuple(dict.fromkeys(known)))
        return None

    def stack_paths(self, j, count, active=None):
        queue = [(j, (), False)]
        seen = set()
        paths = []
        while queue:
            pos, path, bypass = queue.pop()
            if len(path) == count:
                paths.append(path)
                continue
            if (pos, path, bypass) in seen:
                continue
            seen.add((pos, path, bypass))
            if pos in self.PREDS and (not bypass):
                queue.extend(((pred + 1, path, True) for pred in self.PREDS[pos]))
                continue
            n = pos - 1
            if n < 0 or self.INS[n][2] in ['call', 'ret', 'retf', 'int3'] or (self.INS[n][2] == 'jmp' and (not bypass)) or (not bypass and self.INS[n][0] + self.INS[n][1] != self.INS[pos][0]):
                continue
            queue.append((n, path + (n,) if self.INS[n][2] == 'push' else path, False))
        return list(dict.fromkeys(paths))

    def decode(self, v, where):
        if isinstance(v, int):
            return [self.string(v)]
        if v and v[0] == 'variants':
            return list(dict.fromkeys((s for a in v[1] for s in self.decode(a, where))))
        if v and v[0] == 'format':
            return list(dict.fromkeys(self.FMAP[self.INS[v[1]][0] - self.BASE]))
        raise ValueError((where, v))

    def operand(self, n):
        op = self.INS[n][3]
        return self.value(n, op) if op in REGS else ('memory', op, n) if op.startswith('dword ptr') else int(op, 0)

    def wrapper_values(self, j, sig):
        kind, arity, voice = sig
        result = []
        for path in self.stack_paths(j, arity):
            args = [self.operand(n) for n in path]
            if kind == 'text':
                start = 2 if voice else 1
                speakers = self.decode(args[0], hex(self.INS[j][0] - self.BASE))
                payloads = [self.decode(v, hex(self.INS[j][0] - self.BASE)) for v in args[start:]]
                for vals in product(speakers, *payloads):
                    result.append((vals[0], tuple(vals[1:])))
            elif kind == 'note':
                for val in self.decode(args[0], hex(self.INS[j][0] - self.BASE)):
                    result.append(('', (val,)))
            else:
                for vals in product(*(self.decode(v, hex(self.INS[j][0] - self.BASE)) for v in args)):
                    result.append(('', tuple(vals)))
        return list(dict.fromkeys(result))

    def item_name(self, index):
        assert 0 <= index < 2000, index
        raw = self.P.get_data(3277744 + index * 44, 44)
        end = next((i for i in range(0, len(raw), 2) if raw[i:i + 2] == b'\x00\x00'))
        return raw[:end].decode('utf-16le')

    def calls(self):
        sigs = WRAP | {55109: ('note', 1, False)}
        ledger = []
        for j, x in enumerate(self.INS):
            if x[2] != 'call' or not x[3].startswith('0x'):
                continue
            target = int(x[3], 16) - self.BASE
            if target not in sigs:
                continue
            rva = x[0] - self.BASE
            item = dict(rva=hex(rva), kind=sigs[target][0], helper=hex(target))
            if rva == 3061907:
                vals = []
                for n in range(self.ADDR[self.BASE + 3061694], self.ADDR[self.BASE + 3061792]):
                    y = self.INS[n]
                    if y[2] == 'mov' and y[3].startswith('dword ptr [ebp - ') and (', 0x' in y[3]):
                        vals.append(self.string(int(y[3].split(', ')[1], 16)))
                assert len(vals) == 14
                item['variants'] = [('', vals)]
                item['kind'] = 'choice-table'
            elif rva == 3061926:
                item['variants'] = []
                item['kind'] = 'shared-choice-table'
            else:
                item['variants'] = self.wrapper_values(j, sigs[target])
                assert item['variants'], item
            if rva == 3022022:
                pairs = [('エクレール', ('%s様がご自分のことを', 'どう考えているか、ですわね？', 'では……ちょちょいのちょい！')), ('エクレール', ('%s様の%s様に', '対するお気持ちですわね？', 'では……ちょちょいのちょい！'))]
                assert all((pair in item['variants'] for pair in pairs))
                item['variants'] = pairs
            ledger.append(item)
        assert len(ledger) == 32898, len(ledger)
        return ledger
