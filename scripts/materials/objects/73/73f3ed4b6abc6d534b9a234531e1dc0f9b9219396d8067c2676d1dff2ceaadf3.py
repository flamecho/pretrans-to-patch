"""Inspect native text consumers in the verified v65536 Program NCA."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_right
from collections import defaultdict
import ctypes
from hashlib import sha256
import json
from pathlib import Path
import re
import struct as s
import sys
from switch_source import WORK
sys.path.append(str(WORK.parent / 'resources/toolchains/python/capstone-5.0.9/retained-20261210'))
import capstone as cs

def nso_image(path):
    source = path.read_bytes()
    if source[:4] != b'NSO0' or s.unpack_from('<I', source, 12)[0] != 191:
        raise ValueError('unverified NSO variant')
    library = ctypes.CDLL(str(WORK / 'zbic/decode.dll'))
    library.decode_bic.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t)
    library.decode_bic.restype = ctypes.c_size_t
    library.decode_error.argtypes = (ctypes.c_size_t,)
    library.decode_error.restype = ctypes.c_char_p
    segments = []
    for i in range(3):
        offset, vaddr, plain_size = s.unpack_from('<III', source, 16 + 16 * i)
        stored, = s.unpack_from('<I', source, 96 + 4 * i)
        packed = source[offset:offset + stored]
        if len(packed) != stored or packed[:4] != b'ZBIC':
            raise ValueError('invalid ZBIC segment extent')
        buffer = ctypes.create_string_buffer(plain_size)
        result = library.decode_bic(buffer, plain_size, packed, stored)
        if result != plain_size:
            raise ValueError(library.decode_error(result).decode('ascii'))
        plain = buffer.raw
        if sha256(plain).digest() != source[160 + 32 * i:192 + 32 * i]:
            raise ValueError('NSO segment digest mismatch')
        segments.append((vaddr, plain))
    image = bytearray(segments[-1][0] + len(segments[-1][1]))
    for vaddr, plain in segments:
        image[vaddr:vaddr + len(plain)] = plain
    return (image, segments)

class Metadata:

    def __init__(self, source):
        self.raw = data = source.read_bytes()
        if s.unpack_from('<II', data) != (4205910959, 39):
            raise ValueError('expected IL2CPP metadata version 39')
        tables = [s.unpack_from('<III', data, i) for i in range(8, 380, 12)]
        lit, lit_size, lit_count = tables[0]
        blob, blob_size, _ = tables[1]
        self.strings_at, self.strings_size, _ = tables[2]
        methods, methods_size, method_count = tables[5]
        types, types_size, type_count = tables[19]
        images, images_size, image_count = tables[20]
        if (lit_size, methods_size, types_size, images_size) != (4 * lit_count, 30 * method_count, 76 * type_count, 36 * image_count):
            raise ValueError('unexpected metadata index widths')
        self.images = {}
        self.methods = defaultdict(list)
        self.types = [tuple(map(self.string, s.unpack_from('<II', data, types + i * 76))) for i in range(type_count)]
        for i in range(image_count):
            n, _, first, count = s.unpack_from('<IIHI', data, images + i * 36)
            if count:
                self.images[self.string(n)] = (first, first + count)
        for i in range(method_count):
            at = methods + i * 30
            name, owner = s.unpack_from('<IH', data, at)
            token, _, _, _, argc = s.unpack_from('<I4H', data, at + 18)
            if not (token >> 24 == 6 and owner < type_count):
                raise ValueError('bad metadata method owner or token')
            self.methods[owner].append((self.string(name), token & 16777215, argc))
        ends = s.unpack_from(f'<{lit_count}I', data, lit)
        if not (list(ends) == sorted(ends) and ends[-1] == blob_size):
            raise ValueError('invalid string literal index')
        self.literals = [data[blob + a:blob + b].decode('utf-8') for a, b in zip(ends, ends[1:])]

    def string(self, index):
        if not 0 <= index < self.strings_size:
            raise ValueError('bad metadata string pointer')
        start = self.strings_at + index
        return self.raw[start:self.raw.index(0, start, self.strings_at + self.strings_size)].decode('utf-8')

def methods_in_image(image, segments, metadata):
    ro_address, ro = segments[1]
    data_address, data = segments[2]
    names = defaultdict(list)
    controls = []
    for module, (first, end) in metadata.images.items():
        expected = max((token for i in range(first, end) for _, token, _ in metadata.methods.get(i, ())), default=0)
        if expected == 0:
            continue
        marker = module.encode('utf-8') + b'\x00'
        candidates = []
        for occurrence in re.finditer(re.escape(marker), ro):
            name_ptr = occurrence.start() + ro_address
            for cross in re.finditer(re.escape(s.pack('<Q', name_ptr)), data):
                if cross.start() % 8:
                    continue
                _, count, table = s.unpack_from('<3Q', data, cross.start())
                if count == expected and data_address <= table < data_address + len(data) - count * 8:
                    candidates.append((table, cross.start() + data_address))
        if len(set(candidates)) != 1:
            if module in ('Assembly-CSharp.dll', 'mscorlib.dll'):
                print('unresolved module', module, expected, candidates)
            continue
        table, where = candidates[0]
        controls.append((module, where, table, expected))
        for i in range(first, end):
            typ, namespace = metadata.types[i]
            for name, token, argc in metadata.methods.get(i, ()):
                address, = s.unpack_from('<Q', image, table + (token - 1) * 8)
                if address:
                    names[address].append(f"{(namespace + '.' if namespace else '')}{typ}.{name}/{argc}")
    return (dict(names), controls)

def main():
    image, segments = nso_image(WORK / 'update.nso')
    metadata = Metadata(WORK / 'update/Data/Managed/Metadata/global-metadata.dat')
    names, modules = methods_in_image(image, segments, metadata)
    for module in modules:
        if module[0] in ('Assembly-CSharp.dll', 'mscorlib.dll'):
            print(module)
    selectors = re.compile(sys.argv[1] if len(sys.argv) > 1 else 'Novel|TalkWait|ChoiceJump|Reword|InputName|SetTalk|CharaName')
    addresses = sorted((address for address in names if address < len(segments[0][1])))
    dis = cs.Cs(cs.CS_ARCH_ARM64, cs.CS_MODE_ARM)
    dis.detail = True
    max_extent = int(sys.argv[2]) if len(sys.argv) > 2 else 3200
    out = []
    for addr in addresses:
        label = ' '.join(names[addr])
        if not selectors.search(label):
            continue
        stop = bisect_right(addresses, addr)
        end = min(addr + max_extent, addresses[stop] if stop < len(addresses) else len(segments[0][1]))
        print(f'{addr:#x} {label} ({end - addr:#x} bytes)')
        dump = [f'\n{addr:#x} {label}\n']
        page = {}
        for ins in dis.disasm(bytes(image[addr:end]), addr):
            info = ''
            args = ins.operands
            if ins.mnemonic in ('bl', 'b') and args[0].type == cs.arm64.ARM64_OP_IMM:
                info = ' | '.join(names.get(args[0].imm, []))
            if ins.mnemonic == 'adrp':
                page[args[0].reg] = args[1].imm
            if ins.mnemonic == 'ldr' and len(args) == 2 and (args[1].type == cs.arm64.ARM64_OP_MEM):
                mem = args[1].mem
                if mem.base in page and mem.index == 0:
                    pos = page[mem.base] + mem.disp
                    if 0 <= pos <= len(image) - 8:
                        v, = s.unpack_from('<Q', image, pos)
                        lit = v >> 1 & (1 << 29) - 1
                        if v >> 29 == 5 and v & 1 and (lit < len(metadata.literals)):
                            info = f'literal {lit} {metadata.literals[lit]!r}'
                if args[0].reg in page:
                    del page[args[0].reg]
            if ins.mnemonic == 'ret':
                page.clear()
            dump.append(f'{ins.address:09x} {ins.mnemonic:10} {ins.op_str:28} {info}\n')
        out.extend(dump)
    (WORK / 'native_evidence.txt').write_text(''.join(out), encoding='utf-8')
    (WORK / 'native_methods.json').write_text(json.dumps({f'{k:#x}': v for k, v in names.items()}, ensure_ascii=False), encoding='utf-8')
if __name__ == '__main__':
    main()
