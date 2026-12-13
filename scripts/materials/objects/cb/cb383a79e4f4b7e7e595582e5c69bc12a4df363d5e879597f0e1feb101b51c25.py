"""Strict AdvImportBook decoder including per-sheet macro expansion cache."""
import struct

class Reader:

    def __init__(self, raw):
        self.raw = raw
        self.pos = 0
        self.strings = []

    def u32(self):
        value, = struct.unpack_from('<I', self.raw, self.pos)
        self.pos += 4
        return value

    def string(self):
        start = self.pos
        n = self.u32()
        end = self.pos + n
        assert end <= len(self.raw)
        value = self.raw[self.pos:end].decode('utf8')
        self.pos = end + 3 & ~3
        assert not any(self.raw[end:self.pos])
        self.strings.append(dict(start=start, end=self.pos, value=value))
        return value

    def cells(self):
        n = self.u32()
        assert n < 1000
        return [self.string() for _ in range(n)]

def parse(raw):
    r = Reader(raw)
    header = [r.u32() for _ in range(7)]
    name = r.string()
    ver = r.u32()
    nsheet = r.u32()
    assert nsheet < 1000
    sheets = []
    for i in range(nsheet):
        n = r.u32()
        assert n < 100000
        rows = []
        for j in range(n):
            index = r.u32()
            cells = r.cells()
            empty = r.u32()
            comment = r.u32()
            rows.append(dict(index=index, cells=cells, empty=empty, comment=comment))
        sn = r.string()
        stype = r.u32()
        textlen = r.u32()
        hrow = r.u32()
        ni = r.u32()
        assert ni < 100000
        indices = [r.u32() for _ in range(ni)]
        nc = r.u32()
        assert nc == ni, (name, nc, ni)
        cache = [r.cells() for _ in range(nc)]
        sheets.append(dict(name=sn, type=stype, text_length=textlen, header_row=hrow, rows=rows, indices=indices, cache=cache))
    assert r.pos == len(raw), (name, r.pos, len(raw))
    return dict(name=name, ver=ver, sheets=sheets, strings=r.strings)
if __name__ == '__main__':
    from pathlib import Path
    import sys, json, collections
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from source_inventory import *
    import UnityPy
    env = UnityPy.load(str(root / 'romfs_v102/Data/sharedassets1.assets'))
    entries = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        h = o.parse_monobehaviour_head()
        if not h.m_Script or h.m_Script.deref_parse_as_object().m_ClassName != 'AdvImportBook':
            continue
        b = parse(o.get_raw_data())
        cmd = collections.Counter()
        text = []
        for si, s in enumerate(b['sheets']):
            headers = s['rows'][s['header_row']]['cells']
            for j, c in enumerate(s['cache']):
                fields = dict(zip(headers, c))
                cmd[fields.get('Command', '')] += 1
                if fields.get('Text') or fields.get('Japanese'):
                    text.append(dict(sheet=si, row=j, fields=fields))
        entries.append(dict(pid=o.path_id, name=b['name'], sheets=len(b['sheets']), cache_commands=dict(cmd), cache_text=text, decoded_to_eof=True))
    (root / 'native_ui/book_cache_contract.json').write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding='utf8')
    print('all', len(entries), 'cache text', sum((len(x['cache_text']) for x in entries)))
    print('cache commands', collections.Counter({c: sum((x['cache_commands'].get(c, 0) for x in entries)) for x in entries for c in x['cache_commands']}))
