"""Static NSO/IL2CPP31 investigation for the exact Captivation build."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import struct
import sys
from continue_intake import W, ROOT, save, progress
import lz4.block
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM

def u32(b, o):
    return struct.unpack_from('<I', b, o)[0]

def u64(b, o):
    return struct.unpack_from('<Q', b, o)[0]

def i32(b, o):
    return struct.unpack_from('<i', b, o)[0]

def image():
    raw = (W / 'source/exefs/main').read_bytes()
    assert raw[:4] == b'NSO0'
    segments = []
    flags = u32(raw, 12)
    for i in range(3):
        off, va, size = struct.unpack_from('<III', raw, 16 + i * 16)
        cs = u32(raw, 96 + i * 4)
        data = lz4.block.decompress(raw[off:off + cs], uncompressed_size=size) if flags & 1 << i else raw[off:off + size]
        assert len(data) == size
        if flags & 1 << i + 3:
            assert hashlib.sha256(data).digest() == raw[160 + i * 32:192 + i * 32]
        segments.append((va, data))
    mem = bytearray(max((va + len(data) for va, data in segments)))
    for va, data in segments:
        mem[va:va + len(data)] = data
    mod = u32(mem, 4)
    assert mem[mod:mod + 4] == b'MOD0'
    dynamic = mod + i32(mem, mod + 4)
    tags = {}
    o = dynamic
    while True:
        tag, value = struct.unpack_from('<QQ', mem, o)
        o += 16
        if not tag:
            break
        tags[tag] = value
    rels = []
    other = {}
    if 7 in tags:
        for r in range(tags[7], tags[7] + tags[8], tags.get(9, 24)):
            dest, info, add = struct.unpack_from('<QQq', mem, r)
            typ = info & 4294967295
            if typ == 1027:
                if dest + 8 <= len(mem):
                    struct.pack_into('<Q', mem, dest, add)
                rels.append((dest, add))
            else:
                other[typ] = other.get(typ, 0) + 1
    return (raw, bytes(mem), segments, dict(dynamic=dynamic, tags={str(k): v for k, v in tags.items()}, relative_relocations=len(rels), other_relocations=other))

class Probe:

    def __init__(self):
        raw, self.mem, segs, self.relocs = image()
        self.text_end = len(segs[0][1]) + segs[0][0]
        self.build_id = raw[64:96].hex().upper()
        self.md = (ROOT / 'Data/Managed/Metadata/global-metadata.dat').read_bytes()
        self.pairs = [struct.unpack_from('<II', self.md, 8 + i * 8) for i in range(31)]
        self.strbase, self.strsize = self.pairs[2]
        self.types = []
        to, ts = self.pairs[19]
        for i in range(ts // 88):
            p = to + i * 88
            vals = struct.unpack_from('<22I', self.md, p)
            self.types.append(dict(index=i, name=self.s(vals[0]), namespace=self.s(vals[1]), fields_start=vals[8], method_start=vals[9], method_count=vals[16] & 65535, field_count=vals[17] & 65535, token=vals[21]))
        self.images = []
        io, iz = self.pairs[20]
        for p in range(io, io + iz, 40):
            v = struct.unpack_from('<10I', self.md, p)
            self.images.append(dict(name=self.s(v[0]), type_start=v[2], type_count=v[3]))
        self.modules = {}
        for img in self.images:
            name = img['name'].encode() + b'\x00'
            addr = self.mem.find(name)
            if addr < 0:
                continue
            refs = []
            needle = struct.pack('<Q', addr)
            pos = 0
            while True:
                pos = self.mem.find(needle, pos)
                if pos < 0:
                    break
                if pos % 8 == 0 and pos + 24 < len(self.mem):
                    count, ptr = struct.unpack_from('<QQ', self.mem, pos + 8)
                    if 0 < count < 100000 and 0 < ptr < len(self.mem) - count * 8:
                        pointers = struct.unpack_from(f'<{count}Q', self.mem, ptr)
                        if all((x == 0 or x < self.text_end for x in pointers)):
                            refs.append(dict(address=pos, method_count=count, pointer_table=ptr))
                pos += 1
            if len(refs) == 1:
                self.modules[img['name']] = refs[0]
        self.methods = []
        mo, ms = self.pairs[5]
        assert ms % 36 == 0
        for index, p in enumerate(range(mo, mo + ms, 36)):
            v = struct.unpack_from('<9I', self.md, p)
            typ = v[1]
            t = self.types[typ]
            img = next((im for im in self.images if im['type_start'] <= typ < im['type_start'] + im['type_count']))
            module = self.modules.get(img['name'])
            token = v[6]
            rva = 0
            if module and 1 <= token & 16777215 <= module['method_count']:
                rva = u64(self.mem, module['pointer_table'] + 8 * ((token & 16777215) - 1))
            self.methods.append(dict(index=index, name=self.s(v[0]), type=t['name'], type_index=typ, namespace=t['namespace'], image=img['name'], token=token, rva=rva, params=v[8] >> 16))
        self.by_rva = {m['rva']: m for m in self.methods if m['rva']}
        self.rvas = sorted(self.by_rva)
        self.dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)

    def s(self, i):
        assert 0 <= i < self.strsize, i
        return self.md[self.strbase + i:self.md.index(b'\x00', self.strbase + i)].decode('utf-8')

    def body(self, m):
        start = m['rva']
        i = bisect_right(self.rvas, start)
        end = self.rvas[i] if i < len(self.rvas) else start + 256
        return self.mem[start:end]

    def dump(self, methods):
        lines = []
        for m in methods:
            if not m['rva']:
                continue
            lines.append('\n' + str(m))
            for ins in self.dis.disasm(self.body(m), m['rva']):
                extra = ''
                if ins.mnemonic in {'bl', 'b'}:
                    try:
                        target = int(ins.op_str[1:], 16)
                        other = self.by_rva.get(target)
                        if other:
                            extra = f" ; {other['type']}.{other['name']} ({other['params']})"
                    except ValueError:
                        pass
                lines.append(f'{ins.address:08x}: {ins.mnemonic:8} {ins.op_str}{extra}')
        return '\n'.join(lines) + '\n'

def main():
    p = Probe()
    save(W / 'native_structure.json', dict(build_id=p.build_id, relocations=p.relocs, modules=p.modules, images=p.images, mapped_methods=sum((bool(m['rva']) for m in p.methods)), method_count=len(p.methods)))
    save(W / 'native_methods.json', p.methods)
    game = [m for m in p.methods if m['image'] == 'Assembly-CSharp.dll']
    (W / 'native_game_methods.txt').write_text('\n'.join((f"{m['index']} {m['rva']:08x} {m['type']}.{m['name']} ({m['params']})" for m in game)), 'utf-8')
    targets = [m for m in p.methods if m['type'] in {'AdvRun', 'LogMain', 'PrologueMain', 'PrologueStart', 'AlbumMain'} or (m['type'] in {'Text', 'RectTransform'} and m['name'] in {'set_fontSize', 'set_text', 'set_sizeDelta', 'get_sizeDelta', 'set_font', 'set_horizontalOverflow'})]
    (W / 'native_layout_trace.txt').write_text(p.dump(targets), 'utf-8')
    print(json.dumps(dict(build_id=p.build_id, module_count=len(p.modules), methods=len(p.methods), mapped=sum((bool(m['rva']) for m in p.methods)), game=len(game), trace_methods=len(targets)), ensure_ascii=False))
    for im in p.images:
        if im['name'] == 'Assembly-CSharp.dll':
            print(im, p.modules.get(im['name']))
    progress('已从当前NSP导出main并校验584个ExeFS哈希块，建立本版本IL2CPP方法映射；正在核对正文/回看尺寸覆盖和界面表消费者，旧补丁与原件保留。')
if __name__ == '__main__':
    main()
