raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from project import *
from a64_refs import refs
from capstone import *
import struct
im = (WORK / 'main.flat').read_bytes()
sz = struct.unpack_from('<I', (WORK / 'main').read_bytes(), 24)[0]
xr = refs(im, sz)
dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
for term in ('dbExChapter', 'dbExMmsHint', 'dbLibMusic', 'dbDictionary', 'dbExStatus', 'strDebug', 'strTest'):
    for m in re.finditer(term.encode(), im):
        pos = im.rfind(b'\x00', 0, m.start()) + 1
        end = im.find(b'\x00', m.start())
        sites = [k for k, v in xr.items() if pos <= v <= m.start()]
        module, = struct.unpack_from('<I', im, 4)
        dynamic = module + struct.unpack_from('<i', im, module + 4)[0]
        tags = {}
        for tag, val in struct.iter_unpack('<QQ', im[dynamic:dynamic + 384]):
            if not tag:
                break
            tags[tag] = val
        relocation = [(a, k, v) for a, k, v in struct.iter_unpack('<QQq', im[tags[7]:tags[7] + tags[8]]) if v == pos]
        ptrs = [m.start() for m in re.finditer(re.escape(struct.pack('<Q', pos)), im)]
        refs2 = [(hex(k), hex(v)) for k, v in xr.items() if v in {a for a, _, _ in relocation} | set(ptrs)]
        print(term, hex(pos), im[pos:end], [hex(x) for x in sites], 'reloc', [(hex(a), k, hex(v)) for a, k, v in relocation], 'ptrs', [hex(x) for x in ptrs], 'indirect', refs2)
        for site in sites:
            for ins in dis.disasm(im[site - 24:site + 100], site - 24):
                print(hex(ins.address), ins.mnemonic, ins.op_str)
