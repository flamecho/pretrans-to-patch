# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Decode the verified v39 x64 IL2CPP constant table constructors."""
from pathlib import Path
import json
import re
import struct

def metadata(path):
    raw = Path(path).read_bytes()
    assert struct.unpack_from('<II', raw) == (4205910959, 39)
    sections = [struct.unpack_from('<III', raw, 8 + 12 * i) for i in range(31)]
    for off, size, count in sections:
        assert off + size <= len(raw)
    sb, ss, _ = sections[2]

    def string(n):
        assert 0 <= n < ss
        return raw[sb + n:raw.index(b'\x00', sb + n, sb + ss)].decode('utf-8')
    to, ts, tc = sections[19]
    mo, ms, mc = sections[5]
    assert ts == tc * 76 and ms == mc * 30
    methods = []
    for i in range(mc):
        a = struct.unpack_from('<IHHIIHIHHHH', raw, mo + 30 * i)
        methods.append({'name': string(a[0]), 'token': a[6]})
    types = {}
    for i in range(tc):
        p = to + 76 * i
        n = struct.unpack_from('<I', raw, p)[0]
        start = struct.unpack_from('<I', raw, p + 24)[0]
        count = struct.unpack_from('<H', raw, p + 52)[0]
        name = string(n)
        if name.startswith('Static') or name in ('InputNameScene', 'CMsg', 'PrintText'):
            types[name] = methods[start:start + count]
    lo, ls, lc = sections[0]
    lb, lbs, _ = sections[1]
    assert ls == lc * 4
    offsets = list(struct.unpack_from('<' + 'I' * lc, raw, lo))
    assert offsets[0] == 0 and offsets[-1] == lbs
    literals = [raw[lb + a:lb + b].decode('utf-8') for a, b in zip(offsets, offsets[1:])]
    return (types, literals)

def read_tables(game):
    import capstone
    import pefile
    game = Path(game)
    types, literals = metadata(game / 'samurailoveballad_Data/il2cpp_data/Metadata/global-metadata.dat')
    pe = pefile.PE(str(game / 'GameAssembly.dll'), fast_load=True)
    raw = pe.__data__
    base = pe.OPTIONAL_HEADER.ImageBase

    def word(address):
        return struct.unpack_from('<Q', raw, pe.get_offset_from_rva(address - base))[0]
    nameoff = raw.find(b'Assembly-CSharp.dll\x00')
    assert nameoff >= 0
    nameptr = base + pe.get_rva_from_offset(nameoff)
    candidates = []
    for m in re.finditer(re.escape(struct.pack('<Q', nameptr)), raw):
        count, ptr = struct.unpack_from('<QQ', raw, m.start() + 8)
        if 1000 < count < 100000 and base <= ptr < base + pe.OPTIONAL_HEADER.SizeOfImage:
            candidates.append((count, ptr))
    assert len(candidates) == 1
    count, ptr = candidates[0]
    addresses = struct.unpack_from('<' + 'Q' * count, raw, pe.get_offset_from_rva(ptr - base))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    tables = {}
    for name in ['StaticChapterJa', 'StaticScriptJa', 'StaticStoryList', 'StaticOpenInfo', 'StaticLetter', 'StaticCharaName']:
        token = next((x['token'] for x in types[name] if x['name'] == '.ctor'))
        address = addresses[(token & 16777215) - 1]
        end = min((a for a in addresses if a > address))
        offset = pe.get_offset_from_rva(address - base)
        registers = {}
        stores = {}
        schema = None
        owners = {'rcx'}
        array_size = None

        def regname(reg):
            n = md.reg_name(reg)
            if n in ('eax', 'ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp', 'esp'):
                return 'r' + n[1:]
            return re.sub('^(r\\d+)d$', '\\1', n)
        for ins in md.disasm(raw[offset:offset + end - address], address):
            if ins.mnemonic == 'call':
                target = ins.operands[0].imm
                if target == 6445166128:
                    assert array_size is None
                    array_size = registers.get('rdx')
                    assert isinstance(array_size, int)
                if target == 6442462288:
                    index, value = (registers.get('rdx'), registers.get('r8'))
                    assert isinstance(index, int) and isinstance(value, str)
                    assert index not in stores
                    stores[index] = value
                for reg in ('rax', 'rcx', 'rdx', 'r8', 'r9', 'r10', 'r11'):
                    registers.pop(reg, None)
                    owners.discard(reg)
                continue
            if ins.mnemonic == 'lea' and ins.operands[0].type == capstone.x86.X86_OP_REG:
                reg = regname(ins.operands[0].reg)
                registers.pop(reg, None)
                owners.discard(reg)
                continue
            if ins.mnemonic != 'mov' or len(ins.operands) != 2:
                continue
            a, b = ins.operands
            if a.type == capstone.x86.X86_OP_REG:
                reg = regname(a.reg)
                registers.pop(reg, None)
                owners.discard(reg)
                if b.type == capstone.x86.X86_OP_MEM and b.mem.base == capstone.x86.X86_REG_RIP:
                    v = word(ins.address + ins.size + b.mem.disp)
                    if v >> 29 == 5 and v & 1:
                        index = (v & 536870911) >> 1
                        assert index < len(literals)
                        registers[reg] = literals[index]
                elif b.type == capstone.x86.X86_OP_REG:
                    source = regname(b.reg)
                    if source in registers:
                        registers[reg] = registers[source]
                    if source in owners:
                        owners.add(reg)
                elif b.type == capstone.x86.X86_OP_IMM:
                    registers[reg] = b.imm
            elif a.type == capstone.x86.X86_OP_MEM and b.type == capstone.x86.X86_OP_REG:
                value = registers.get(regname(b.reg))
                if not isinstance(value, str):
                    continue
                if a.mem.disp == 48 and re.fullmatch('[si]+', value):
                    assert schema is None
                    schema = value
                elif ins.reg_name(a.mem.base) not in owners | {'rsp', 'rip'} and a.mem.disp >= 32:
                    assert not a.mem.index and (a.mem.disp - 32) % 8 == 0
                    index = (a.mem.disp - 32) // 8
                    assert index not in stores, (name, index)
                    stores[index] = value
        assert schema is not None, (name, 'missing table schema')
        assert set(stores) == set(range(array_size)), (name, 'string array not fully consumed', len(stores), array_size)
        stride = schema.count('s')
        assert stride and len(stores) % stride == 0, (name, schema, len(stores))
        rows = [[stores[i + j] for j in range(stride)] for i in range(0, len(stores), stride)]
        tables[name] = {'schema': schema, 'strings': rows, 'constructor': hex(address)}
    return tables
