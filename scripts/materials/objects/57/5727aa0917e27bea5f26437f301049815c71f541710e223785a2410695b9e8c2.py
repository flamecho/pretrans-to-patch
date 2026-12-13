"""Small, read-only probes for reported native-consumer defects."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import argparse
import base64
import json
import re
import struct
ROOT = Path(__file__).resolve().parents[1]

def unity():
    import UnityPy
    w = ROOT / _ptp_config.value('input_390fa8dc45')
    c = json.loads((w / 'resources/Data/StreamingAssets/aa/catalog.json').read_text('utf-8-sig'))
    print('CATALOG KEYS', [(k, len(v) if isinstance(v, (str, list, dict)) else v) for k, v in c.items()])
    for key in ('m_ExtraDataString', 'm_BucketDataString', 'm_EntryDataString', 'm_KeyDataString'):
        b = base64.b64decode(c[key])
        (w / (key + '.bin')).write_bytes(b)
        print(key, len(b), 'head', b[:160].hex())
        if key == 'm_ExtraDataString':
            print('EXTRA STRINGS', re.findall(b'[ -~]{10,}', b)[:35])
            q = 0
            while q < len(b):
                start = q
                kind = b[q]
                q += 1
                assert kind == 7, (start, kind)
                n = b[q]
                q += 1
                assembly = b[q:q + n].decode()
                q += n
                n = b[q]
                q += 1
                class_name = b[q:q + n].decode()
                q += n
                n = struct.unpack_from('<I', b, q)[0]
                q += 4
                data = json.loads(b[q:q + n].decode('utf-16-le'))
                q += n
                print('OPTION', start, q, data)
    p = w / 'resources/Data/StreamingAssets/aa/Switch'
    f = next(p.glob('naninovel-textprinters*'))
    env = UnityPy.load(str(f))
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read_typetree()
        except Exception:
            continue
        if 'm_CharacterTable' not in d:
            continue
        print('FONT', d.get('m_Name'), 'POP', d.get('m_AtlasPopulationMode'), 'WIDTH', d.get('m_AtlasWidth'), 'HEIGHT', d.get('m_AtlasHeight'))
        tx = o.assets_file.objects[d['m_AtlasTextures'][0]['m_PathID']]
        td = tx.read_typetree()
        print('TEX', [(k, v) for k, v in td.items() if k not in ('image data', 'm_PlatformBlob')], 'BLOB', td.get('m_PlatformBlob'))
        print('GLYPHS', d['m_GlyphTable'][:2], 'FACE', d['m_FaceInfo'])
    k = ROOT / _ptp_config.value('input_5606ab6631')
    env = UnityPy.load(str(k))
    o, = [o for o in env.objects if o.type.name == 'Font']
    d = o.read_typetree()
    print('KANNAGI FONT', {k: v for k, v in d.items() if k not in ('m_CharacterRects', 'm_KerningValues')})
    print('KANNAGI CHARS', [g for g in d['m_CharacterRects'] if g['index'] in map(ord, '不，。あＡA')])

def fonts():
    for name in ('bws', 'ghp', 'senjou'):
        w = ROOT / (_ptp_config.value('input_b824fce54c') + name)
        for p in (w / 'fonts').rglob('*'):
            if not p.is_file():
                continue
            b = p.read_bytes()
            if b[:2] not in (b'UF', b'FU'):
                continue
            e = '<' if b[:2] == b'UF' else '>'
            print(name, p.relative_to(w), len(b), 'HEADER', struct.unpack_from(e + '8I', b), 'RANGES', (struct.unpack_from(e + 'I', b, 24)[0] - struct.unpack_from(e + 'I', b, 20)[0]) // 12)
            r, t = struct.unpack_from(e + 'II', b, 20)
            if r == 1064:
                prefix = struct.unpack_from(e + '256I', b, 40)
                print('PREFIX AT32', b[32:40].hex(), 'NONZERO', [(i, v) for i, v in enumerate(prefix) if v][:40])
                print('FIRST RANGES', list(struct.iter_unpack(e + 'III', b[r:min(r + 240, t)])))

def native(name):
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM, CS_ARCH_ARM
    w = ROOT / (_ptp_config.value('input_b824fce54c') + name)
    b = (w / 'main.flat').read_bytes()
    nso = (w / 'main').read_bytes()
    sz = struct.unpack_from('<I', nso, 24)[0]
    print('SIZE', len(b), 'TEXT', hex(sz))
    needles = (b'LSDARC', b'FONTDATA', b'SCRDATA', b'FONTMARU', b'FONTMIN', b'UNICODE_SJIS', b'%s.ARC', b'%s.BIN', b'PNG', b'IHDR')
    targets = {}
    for needle in needles:
        starts = [m.start() for m in re.finditer(re.escape(needle), b)]
        print('NEEDLE', needle, [(hex(x), b[x:b.find(b'\x00', x)][:160]) for x in starts])
        for x in starts:
            targets[x] = needle
            targets[b.rfind(b'\x00', max(0, x - 80), x) + 1] = needle
    if name == 'shini':
        return
    cs = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    cs.detail = True
    cs.skipdata = True
    from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_REG
    ins = list(cs.disasm(b[:sz], 0))
    hits = []
    for i, a in enumerate(ins):
        if a.mnemonic == 'adr':
            addr = a.operands[1].imm
            near = [(p, s) for p, s in targets.items() if p <= addr <= p + 12]
            if near:
                hits.append((a.address, addr, near))
        if a.mnemonic != 'adrp':
            continue
        rd = a.operands[0].reg
        page = a.operands[1].imm
        for c in ins[i + 1:i + 8]:
            if c.id == 0:
                break
            if c.mnemonic == 'add' and len(c.operands) == 3 and (c.operands[1].type == ARM64_OP_REG) and (c.operands[1].reg == rd) and (c.operands[2].type == ARM64_OP_IMM):
                addr = page + c.operands[2].imm
                near = [(p, s) for p, s in targets.items() if p <= addr <= p + 12]
                if near:
                    hits.append((c.address, addr, near))
            if c.operands and c.operands[0].type == ARM64_OP_REG and (c.operands[0].reg == rd):
                break
    for addr, target, why in hits:
        print('XREF', hex(addr), hex(target), why)
        for x in cs.disasm(b[max(0, addr - 40):addr + 140], max(0, addr - 40)):
            print(hex(x.address), x.mnemonic, x.op_str)
if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode')
    a = p.parse_args()
    if a.mode == 'unity':
        unity()
    elif a.mode == 'fonts':
        fonts()
    else:
        native(a.mode)
