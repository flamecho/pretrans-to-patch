# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Read matching Switch v31 constructor literals for Love & Legends."""
import struct, hashlib
from pathlib import Path
import capstone, lz4.block
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG

def read(root):
    source = (root / 'exefs/main').read_bytes()
    if hashlib.sha256(source).hexdigest() != '43acaa965724948b9b41f552e08dc10b6bada974cc9a8e6514a9ba7e9921a1b4':
        raise ValueError('Native build changed')
    flat = bytearray()
    flags = struct.unpack_from('<I', source, 12)[0]
    for i in range(3):
        off, addr, size = struct.unpack_from('<III', source, 16 + i * 16)
        cs = struct.unpack_from('<I', source, 96 + i * 4)[0]
        raw = source[off:off + (cs if flags & 1 << i else size)]
        segment = lz4.block.decompress(raw, uncompressed_size=size) if flags & 1 << i else raw
        if len(segment) != size:
            raise ValueError('NSO segment size')
        if flags & 1 << i + 3 and hashlib.sha256(segment).digest() != source[160 + i * 32:192 + i * 32]:
            raise ValueError('NSO segment digest')
        if len(flat) > addr:
            raise ValueError('NSO overlap')
        flat.extend(b'\x00' * (addr - len(flat)))
        flat.extend(segment)
    data = (root / 'romfs/Data/Managed/Metadata/global-metadata.dat').read_bytes()
    if hashlib.sha256(data).hexdigest() != 'af4f23c4262a42105a758330e9abf54994e30fc15b2eec411c4998d453052539':
        raise ValueError('Metadata build changed')
    if struct.unpack_from('<II', data) != (4205910959, 31):
        raise ValueError('Metadata version')
    pairs = [struct.unpack_from('<II', data, 8 + i * 8) for i in range(20)]
    off, size = pairs[0]
    base, total = pairs[1]
    literals = []
    for pos in range(off, off + size, 8):
        length, index = struct.unpack_from('<II', data, pos)
        if index + length > total:
            raise ValueError('Literal exceeds metadata')
        literals.append(data[base + index:base + index + length].decode('utf8'))
    dis = capstone.Cs(capstone.CS_ARCH_ARM64, capstone.CS_MODE_LITTLE_ENDIAN)
    dis.detail = True

    def loads(start, end):
        regs = {}
        result = []
        for ins in dis.disasm(bytes(flat[start:end]), start):
            ops = ins.operands
            updates = {}
            if ins.mnemonic == 'adrp':
                updates[ops[0].reg] = ops[1].imm
            elif ins.mnemonic == 'mov' and ops[1].type == ARM64_OP_REG and (ops[1].reg in regs):
                updates[ops[0].reg] = regs[ops[1].reg]
            elif ins.mnemonic == 'add' and len(ops) == 3 and (ops[2].type == ARM64_OP_IMM) and (ops[1].reg in regs):
                updates[ops[0].reg] = regs[ops[1].reg] + ops[2].imm
            elif ins.mnemonic == 'ldr' and ops[1].type == ARM64_OP_MEM and ins.reg_name(ops[0].reg).startswith('x'):
                mem = ops[1].mem
                if mem.base in regs and (not mem.index):
                    addr = regs[mem.base] + mem.disp
                    if 0 <= addr <= len(flat) - 8:
                        value = struct.unpack_from('<Q', flat, addr)[0]
                        if value < 1 << 32 and value >> 29 == 5 and value & 1:
                            index = (value & 536870911) >> 1
                            if index >= len(literals):
                                raise ValueError('Invalid literal token')
                            result.append(literals[index])
                        else:
                            updates[ops[0].reg] = value
            _, written = ins.regs_access()
            for reg in written:
                regs.pop(reg, None)
            if ins.mnemonic in {'bl', 'blr'}:
                regs = {r: v for r, v in regs.items() if ins.reg_name(r) in {f'x{i}' for i in range(19, 30)}}
            regs.update(updates)
        return result
    tables = {}
    for name, start, end in [('chapter', 25509376, 25513296), ('characters', 25518544, 25519552), ('script', 25682144, 25745680), ('story', 25798016, 25827888)]:
        tables[name] = loads(start, end)
    return tables
