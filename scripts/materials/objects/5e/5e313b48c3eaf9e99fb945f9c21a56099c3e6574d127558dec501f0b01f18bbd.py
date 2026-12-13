import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import sqlite3
import sys
import UnityPy

def kannagi():
    root = Path(_ptp_config.value('input_5d1c81ac7a'))
    with sqlite3.connect(next((root / 'db').glob('*.sqlite'))) as db:
        for needle in ('もそう思うよね', '本当に大丈夫ですから', '姉ちゃんはぶじ', '都様と'):
            print(needle, db.execute('select source,machineTrans,origin from artificialtrans where source like ? or origin like ? limit 2', ('%' + needle + '%', '%' + needle + '%')).fetchall())
        for needle in ('その中にいる', 'おれ、瑞希といっしょに', '理由を聞いてもいい'):
            print(needle, db.execute('select source,machineTrans,origin from artificialtrans where source like ? or origin like ? limit 2', ('%' + needle + '%', '%' + needle + '%')).fetchall())

def kaleido():
    root = Path(_ptp_config.value('input_17d4b93381'))
    env = UnityPy.load(str(root / 'resources/Data/sharedassets0.assets'))
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read_typetree()
        except Exception:
            continue
        name = d.get('m_Name', '')
        if name in ('CharaName', 'Script', 'LocalizationScriptId', 'LocalizationScript', 'TermInfo') or name.startswith('Localization'):
            raw = o.get_raw_data()
            print(o.path_id, name, len(raw), raw[:130].hex())
            (root / (name + '.raw')).write_bytes(raw)
    from UnityPy.helpers.TypeTreeGenerator import TypeTreeGenerator
    gen = TypeTreeGenerator('2022.3.45f1')
    gen.load_il2cpp((root / 'main').read_bytes(), (root / 'global-metadata.dat').read_bytes())
    env.typetree_generator = gen
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        try:
            d = o.read_typetree()
        except Exception:
            continue
        if d.get('m_Name') in ('Script', 'CharaName', 'LocalizationScriptId', 'LocalizationScript', 'LocalizationCharacterName', 'LocalizationKeyword'):
            print('generated', o.path_id, d.get('m_Name'), list(d), str(d)[:1100])
            (root / (d['m_Name'] + '.json')).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding='utf-8')

def catalog():
    import re
    import struct
    root = Path(_ptp_config.value('input_17d4b93381'))
    print('main header', (root / 'main').read_bytes()[:32].hex())
    d = (root / 'Data/StreamingAssets/aa/catalog.bin').read_bytes()
    for m in re.finditer(b'[A-Za-z0-9_ ()/.:-]{4,}', d):
        s = m[0].decode()
        if any((x in s.lower() for x in ('localized', 'localiz', 'stringtable', 'ja)', 'ja-jp', 'scriptid', 'chara', 'csv', 'master', 'data_', 'text_ja', 'japanese', 'table'))):
            if len(s) < 180:
                print(m.start(), repr(s))

def kanfont():
    e = UnityPy.load(_ptp_config.value('input_2e9d57c17c'))
    for o in e.objects:
        if o.type.name != 'Font':
            continue
        f = o.read_typetree()
        t = o.assets_file.objects[f['m_Texture']['m_PathID']]
        im = t.read().image
        print('font', f['m_Name'], len(f['m_CharacterRects']), im.size, im.mode)
        print('font asset file', o.assets_file.name)
        print('sample', f['m_CharacterRects'][100])

def metaliterals():
    import struct
    import re
    root = Path(_ptp_config.value('input_17d4b93381'))
    d = (root / 'global-metadata.dat').read_bytes()
    h = struct.unpack_from('<40I', d)
    print('header', h[:16])
    lo, ls, count, so, ss = h[2:7]
    offsets = struct.unpack_from(f'<{count}I', d, lo)
    rows = []
    for index, (start, end) in enumerate(zip(offsets, offsets[1:])):
        try:
            s = d[so + start:so + end].decode('utf-8')
        except UnicodeError:
            continue
        if re.search('[\u3040-ヿ一-鿿]', s):
            rows.append({'index': index, 'offset': so + start, 'text': s})
    print('JP literals', len(rows))
    for x in rows[:24]:
        print(x)
    (root / 'metadata_jp_literals.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')

def metalookup():
    import struct
    import re
    from collections import Counter
    root = Path(_ptp_config.value('input_17d4b93381'))
    d = (root / 'global-metadata.dat').read_bytes()
    h = struct.unpack_from('<12I', d)
    offsets = struct.unpack_from(f'<{h[4]}I', d, h[2])
    strings = [d[h[5] + a:h[5] + b].decode('utf-8') for a, b in zip(offsets, offsets[1:])]
    mem = (root / 'main.mem').read_bytes()
    for needle in ('EV29_0000', 'EV29_0001', '03_1701', 'ティルケット。もう起きて大丈夫なのか', '日付――１０月２９日', '未来を視たわけではありません'):
        matches = [(i, s) for i, s in enumerate(strings) if needle in s]
        print('NEEDLE', needle, len(matches))
        for i, s in matches[:3]:
            print('LITERAL', i, repr(s))
            for val in (2684354560 | i, 2684354561 | i << 1):
                locs = [m.start() for m in re.finditer(re.escape(struct.pack('<I', val)), mem)]
                print(hex(val), [hex(a) for a in locs[:10]], len(locs))
    (root / 'metadata_literals.json').write_text(json.dumps(strings, ensure_ascii=False), encoding='utf-8')

def coderefs():
    import struct
    from array import array
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    root = Path(_ptp_config.value('input_17d4b93381'))
    mem = (root / 'main.mem').read_bytes()
    words = array('I')
    words.frombytes(mem[:87943096])
    targets = {116890000, 116904288, 116886912}
    found = []
    for i, w in enumerate(words):
        if w & 2667577344 != 2415919104:
            continue
        imm = (w >> 5 & 524287) * 4 + (w >> 29 & 3)
        if imm & 1 << 20:
            imm -= 1 << 21
        addr = (i * 4 & ~4095) + (imm << 12)
        if addr not in {a & ~4095 for a in targets}:
            continue
        reg = w & 31
        for j in range(i + 1, min(i + 8, len(words))):
            v = words[j]
            if v & 4290772992 == 4181721088 and v >> 5 & 31 == reg:
                dest = addr + (v >> 10 & 4095) * 8
                if dest in targets:
                    found.append((i * 4, j * 4, dest))
            if v & 4278190080 == 2432696320 and v >> 5 & 31 == reg:
                dest = addr + (v >> 10 & 4095)
                if dest in targets:
                    found.append((i * 4, j * 4, dest))
    print('references', [(hex(a), hex(b), hex(c)) for a, b, c in found])
    dis = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    for a, b, c in found[:8]:
        print('TARGET', hex(c))
        for op in dis.disasm(mem[max(0, a - 48):a + 100], max(0, a - 48)):
            print(hex(op.address), op.mnemonic, op.op_str)

def nativearray():
    import struct
    import re
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
    root = Path(_ptp_config.value('input_17d4b93381'))
    mem = (root / 'main.mem').read_bytes()
    strings = json.loads((root / 'metadata_literals.json').read_text('utf-8'))
    registers = {}
    last = None
    values = []
    for op in Cs(CS_ARCH_ARM64, CS_MODE_ARM).disasm(mem[34115188:34296192], 34115188):
        p = op.op_str.split(', ')
        if op.mnemonic == 'adrp':
            registers[p[0]] = int(p[1].lstrip('#'), 0)
        elif op.mnemonic == 'ldr':
            m = re.fullmatch('(x\\d+), \\[(x\\d+)(?:, #(0x[0-9a-f]+|\\d+))?\\]', op.op_str)
            if not m:
                continue
            dst, base, off = m.groups()
            a = registers.get(base)
            if isinstance(a, int) and 0 <= a + int(off or '0', 0) <= len(mem) - 8:
                val = struct.unpack_from('<Q', mem, a + int(off or '0', 0))[0]
                registers[dst] = val
                if dst == 'x1' and val & 18446744073172680705 == 2684354561:
                    idx = (val & 536870911) >> 1
                    values.append((hex(op.address), idx, strings[idx]))
            else:
                registers.pop(dst, None)
        elif op.mnemonic == 'add':
            if len(p) == 3 and p[2].startswith('#'):
                src = registers.get(p[1])
                registers[p[0]] = src + int(p[2][1:], 0) if isinstance(src, int) else None
        elif op.mnemonic == 'bl':
            for i in range(19):
                registers.pop(f'x{i}', None)
    print('values', len(values))
    for x in values[:30]:
        print(x)
    (root / 'native_ev29_values.json').write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding='utf-8')

def kaleidoseq():
    from collections import Counter
    root = Path(_ptp_config.value('input_17d4b93381'))
    counts = Counter()
    examples = {}
    for fn in sorted((root / 'verified_scripts').glob('*.bundle')):
        e = UnityPy.load(str(fn))
        for o in e.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            d = o.read_typetree()
            R = {r['rid']: r for r in d['references']['RefIds']}
            for ref in d['lines']:
                r = R[ref['rid']]
                cls = r['type']['class']
                data = r['data']
                if cls == 'CommandScriptLine':
                    r = R[data['command']['rid']]
                    cls = r['type']['class']
                    data = r['data']
                counts[cls] += 1
                if cls not in examples:
                    examples[cls] = {'script': d['m_Name'], 'data': data}
    print('classes', counts)
    for cls, v in examples.items():
        if any((k in cls.lower() for k in ('select', 'name', 'character', 'msg', 'novel', 'text', 'label', 'input'))):
            print(cls, v['script'], {k: a.get('value', a) if isinstance(a, dict) else a for k, a in v['data'].items() if k not in ('Wait', 'ConditionalExpression')})
    (root / 'command_examples.json').write_text(json.dumps(examples, ensure_ascii=False, indent=2), encoding='utf-8')

def volonte():
    from collections import Counter
    root = Path(_ptp_config.value('input_8ecfc2e9ef'))
    for fn in root.glob('*.bundle'):
        if 'scripts_' not in fn.name and 'textprinters_' not in fn.name:
            continue
        e = UnityPy.load(str(fn))
        print(fn.name, Counter((o.type.name for o in e.objects)))
        for o in e.objects:
            if o.type.name not in ('MonoBehaviour', 'Font', 'TextAsset'):
                continue
            try:
                d = o.read_typetree()
            except Exception as ex:
                print(type(ex).__name__)
                break
            if o.type.name == 'MonoBehaviour':
                print('obj', o.path_id, list(d), str(d)[:1600])
                break
    cat = json.loads(Path(_ptp_config.value('input_a8f5a1375e')).read_text('utf-8'))
    print('internalids', [(i, s) for i, s in enumerate(cat['m_InternalIds']) if 'script' in s.lower() or 'font' in s.lower()][:20])
    e = UnityPy.load(str(next(root.glob('naninovel-scripts*'))))
    for o in e.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        d = o.read_typetree()
        print('TEXTMAP', d['m_Name'], str(d['textMap'])[:1600])
        refs = {r['rid']: r for r in d['references']['RefIds']}
        for r in refs.values():
            if r['type']['class'] in ('PrintText', 'AddChoice'):
                print('TEXTCOMMAND', r['type']['class'], str(r['data'])[:1600])
                break
        break
    import zipfile
    p = next(Path(_ptp_config.value('input_12d7ebac55')).glob('*魔女と亡霊*.zip'))
    with zipfile.ZipFile(p) as z:
        name = next((n for n in z.namelist() if n.endswith('.sqlite')))
        db = sqlite3.connect(':memory:')
        db.deserialize(z.read(name))
        print('DB', db.execute('select count(*) from artificialtrans').fetchone(), db.execute('select source,machineTrans,origin from artificialtrans limit 5').fetchall())

def volontefonts():
    from collections import Counter
    root = Path(_ptp_config.value('input_8ecfc2e9ef'))
    for fn in root.glob('*.bundle'):
        if not any((s in fn.name for s in ('textprinters_', 'ui_', 'choicehandlers_'))):
            continue
        e = UnityPy.load(str(fn))
        print(fn.name)
        for o in e.objects:
            if o.type.name == 'Font':
                d = o.read_typetree()
                print('FONT', o.path_id, d['m_Name'], len(d['m_FontData']), len(d['m_CharacterRects']), d['m_FontSize'])
            elif o.type.name == 'MonoBehaviour':
                try:
                    d = o.read_typetree()
                except Exception:
                    continue
                if 'm_CharacterTable' in d:
                    print('TMP', o.path_id, d['m_Name'], {k: d[k] for k in d if 'Atlas' in k or 'FontFile' in k}, 'char', len(d['m_CharacterTable']), 'face', d.get('m_FaceInfo'))
                    print('GLYPH_SAMPLE', d['m_GlyphTable'][:2], d['m_CharacterTable'][:2])
    e = UnityPy.load(str(next(root.glob('naninovel-scripts*'))))
    n = Counter()
    examples = []
    for o in e.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        d = o.read_typetree()
        for s in d['textMap']['idToText']['values']:
            if '<' in s or '{' in s:
                n['marked'] += 1
                if len(examples) < 12:
                    examples.append(s)
    print('MARKUP', n, examples)

def kaleidomissing():
    from collections import Counter, defaultdict
    from sins_kaleido_extract import text_tables
    root = Path(_ptp_config.value('input_17d4b93381'))
    s = json.loads((root / 'extraction_summary.json').read_text('utf-8'))
    m = defaultdict(set)
    for pc, rs in text_tables(root):
        for k, jp, en in rs:
            m[k].add(jp)
    print(Counter(((r['class'], r.get('key', '').count(',')) for r in s['unresolved'])))
    for rec in s['unresolved'][:10]:
        print(rec)
        for key in rec.get('key', '').split(','):
            print(key, m.get(key))
    print('simple missing', [(r['script'], r.get('key'), r.get('values')) for r in s['unresolved'] if ',' not in r.get('key', '')][:12])
    for fn in (root / 'verified_scripts').glob('*.bundle'):
        e = UnityPy.load(str(fn))
        for o in e.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            d = o.read_typetree()
            if d['m_Name'] not in ('EV36_01', 'EV00_01'):
                continue
            refs = {r['rid']: r for r in d['references']['RefIds']}
            for ix, lr in enumerate(d['lines']):
                r = refs[lr['rid']]
                if r['type']['class'] == 'CommandScriptLine':
                    r = refs[r['data']['command']['rid']]
                if r['type']['class'] == 'CMsg' and r['data']['Text']['value'].split(',')[1] in ('01', 'EV01_0244'):
                    print('SPECIAL', d['m_Name'], ix, r['data']['Text'])
                    for x in d['lines'][max(0, ix - 8):ix + 8]:
                        q = refs[x['rid']]
                        print(q['type']['class'], str(q['data'])[:500])
if __name__ == '__main__':
    globals()[sys.argv[1]]()
