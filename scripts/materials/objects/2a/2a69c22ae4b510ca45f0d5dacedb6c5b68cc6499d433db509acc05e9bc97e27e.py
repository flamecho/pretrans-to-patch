# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified PC IL2CPP v29 native story registration, with complete array stores."""
import hashlib, json, re, struct
MAIN_HASH = '69db9ae8388a1f2bf0667a08916ac29be24c35f235312cde0bfec4f597a31a92'
META_HASH = 'e89fdb502721eafb6d6b072ed3518c72ad6a3563c7835c4aabf4a4e588cf7d2d'
PROFILE = {'StaticScript': ('ssssi', 461), 'StaticStoryList': ('s' * 20, 67), 'StaticOpenInfo': ('sssssssi', 461), 'StaticCharaName': ('ss', 7), 'StaticBranchList': ('ss', 24), 'StaticEnding': ('s' * 12, 8)}

def native(root):
    import pefile, capstone
    data = (root / 'astoriafateskiss_Data/il2cpp_data/Metadata/global-metadata.dat').read_bytes()
    binary = (root / 'GameAssembly.dll').read_bytes()
    if hashlib.sha256(binary).hexdigest() != MAIN_HASH or hashlib.sha256(data).hexdigest() != META_HASH:
        raise ValueError('Native build changed: reassess tables, getters and display behavior')
    if struct.unpack_from('<2I', data) != (4205910959, 29):
        raise ValueError('Metadata version')
    pairs = [struct.unpack_from('<2I', data, 8 + 8 * i) for i in range(31)]
    sb, ss = pairs[2]

    def string(i):
        return data[sb + i:data.index(b'\x00', sb + i, sb + ss)].decode('utf-8')
    mo, ms = pairs[5]
    methods = []
    if ms % 32:
        raise ValueError('Method stride')
    for i in range(ms // 32):
        p = mo + 32 * i
        methods.append((string(struct.unpack_from('<I', data, p)[0]), struct.unpack_from('<I', data, p + 20)[0]))
    io, isz = pairs[20]
    images = []
    for i in range(isz // 40):
        p = io + 40 * i
        images.append((string(struct.unpack_from('<I', data, p)[0]), *struct.unpack_from('<2I', data, p + 8)))
    app = next((x for x in images if x[0] == 'Assembly-CSharp.dll'))
    pe = pefile.PE(data=binary, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    nameoff = binary.find(b'Assembly-CSharp.dll\x00')
    nameptr = base + pe.get_rva_from_offset(nameoff)
    candidates = []
    for match in re.finditer(re.escape(struct.pack('<Q', nameptr)), binary):
        count, ptr = struct.unpack_from('<2Q', binary, match.start() + 8)
        if 1000 < count < 100000 and base <= ptr < base + pe.OPTIONAL_HEADER.SizeOfImage:
            candidates.append((count, ptr))
    if len(candidates) != 1:
        raise ValueError('Code generation module ambiguity')
    count, ptr = candidates[0]
    addresses = struct.unpack_from('<' + 'Q' * count, binary, pe.get_offset_from_rva(ptr - base))
    to, ts = pairs[19]
    types = {}
    for i in range(app[1], app[1] + app[2]):
        p = to + 88 * i
        name = string(struct.unpack_from('<I', data, p)[0])
        start = struct.unpack_from('<I', data, p + 36)[0]
        n = struct.unpack_from('<H', data, p + 64)[0]
        if name in PROFILE:
            types[name] = {method: addresses[(token & 16777215) - 1] for method, token in methods[start:start + n]}
    lo, ls = pairs[0]
    lb, lbs = pairs[1]
    lits = []
    for i in range(ls // 8):
        size, off = struct.unpack_from('<2I', data, lo + 8 * i)
        if off + size > lbs:
            raise ValueError('Metadata literal range')
        lits.append(data[lb + off:lb + off + size].decode('utf-8'))
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True

    def regname(r):
        name = md.reg_name(r)
        if name in ['eax', 'ebx', 'ecx', 'edx', 'esi', 'edi', 'ebp', 'esp']:
            return 'r' + name[1:]
        return re.sub('^(r\\d+)d$', '\\1', name)
    tables = {}
    for name, (expected_schema, expected_count) in PROFILE.items():
        address = types[name]['.ctor']
        end = min((a for a in addresses if a > address))
        regs = {}
        stores = {}
        schema = None
        size = None

        def write(idx, val):
            if idx in stores:
                raise ValueError('Duplicate array assignment')
            stores[idx] = val
        for ins in md.disasm(pe.get_data(address - base, end - address), address):
            if ins.mnemonic == 'call':
                target = ins.operands[0].imm if ins.operands[0].type == capstone.x86.X86_OP_IMM else 0
                if target == 6445296128:
                    if size is not None:
                        raise ValueError('Unexpected additional string array')
                    size = regs.get('rdx')
                    if not isinstance(size, int):
                        raise ValueError('Unresolved array capacity')
                elif target == 6442466304:
                    idx, val = (regs.get('rdx'), regs.get('r8'))
                    if not isinstance(idx, int) or not isinstance(val, str):
                        raise ValueError('Unresolved array assignment')
                    write(idx, val)
                for r in ['rax', 'rcx', 'rdx', 'r8', 'r9', 'r10', 'r11']:
                    regs.pop(r, None)
                continue
            if ins.mnemonic == 'xor' and len(ins.operands) == 2 and (ins.operands[0].type == capstone.x86.X86_OP_REG) and (ins.operands[0].reg == ins.operands[1].reg):
                regs[regname(ins.operands[0].reg)] = 0
                continue
            if ins.mnemonic == 'lea' and ins.operands[0].type == capstone.x86.X86_OP_REG:
                regs.pop(regname(ins.operands[0].reg), None)
                continue
            if ins.mnemonic != 'mov' or len(ins.operands) != 2:
                continue
            a, b = ins.operands
            if a.type == capstone.x86.X86_OP_REG:
                r = regname(a.reg)
                regs.pop(r, None)
                if b.type == capstone.x86.X86_OP_IMM:
                    regs[r] = b.imm
                elif b.type == capstone.x86.X86_OP_REG:
                    if regname(b.reg) in regs:
                        regs[r] = regs[regname(b.reg)]
                elif b.type == capstone.x86.X86_OP_MEM and b.mem.base == capstone.x86.X86_REG_RIP:
                    v = struct.unpack_from('<Q', binary, pe.get_offset_from_rva(ins.address + ins.size + b.mem.disp - base))[0]
                    if v >> 29 == 5 and v & 1:
                        regs[r] = lits[(v & 536870911) >> 1]
            elif a.type == capstone.x86.X86_OP_MEM and b.type == capstone.x86.X86_OP_REG:
                val = regs.get(regname(b.reg))
                if not isinstance(val, str):
                    continue
                if a.mem.disp == 48 and re.fullmatch('[si]+', val) and (size is None):
                    schema = val
                elif size is not None and a.mem.disp >= 32 and (not a.mem.index) and (md.reg_name(a.mem.base) in ['rax', 'rbx']):
                    if (a.mem.disp - 32) % 8:
                        raise ValueError('Unaligned array store')
                    write((a.mem.disp - 32) // 8, val)
        if size is None or set(stores) != set(range(size)):
            raise ValueError('Incomplete native string array')
        stride = expected_schema.count('s')
        if schema != expected_schema or size != stride * expected_count:
            raise ValueError('Native table profile changed')
        tables[name] = {'schema': schema, 'rows': [[stores[i + j] for j in range(stride)] for i in range(0, size, stride)], 'address': address}
    return tables
