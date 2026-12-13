"""Inventory native metadata, serialized UI and Utage cells with stable IDs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_62ffe8f04c as _ptp_config
from pathlib import Path
import collections, hashlib, json, re, sqlite3, struct, sys, zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT
from _lib.dd_utage import parse_book
import UnityPy
DATA = ROOT / 'romfs_v102/Data'
DB = Path(_ptp_config.value('input_35598cf20c'))
JP = re.compile('[\\u3041-\\u30fa\\u3400-\\u9fff]')
SPACE = re.compile('(?:\\\\r\\\\n|\\\\n|\\r\\n|\\n|[\\u3000\\t ])+')
TAG = re.compile('<(?:/?(?:ruby|size|align|color|em|b|i|space|style)(?:=[^<>]+)?|#[0-9a-fA-F]+)>')

def stripped(s):
    return SPACE.sub('', TAG.sub('', s))

def read_db():
    with zipfile.ZipFile(DB) as z:
        member, = [x for x in z.namelist() if x.endswith('.sqlite')]
        raw = z.read(member)
    c = sqlite3.connect(':memory:')
    c.deserialize(raw)
    with c:
        return list(c.execute("select id, source, json_extract(machineTrans,'$.rengong'), origin from artificialtrans order by id"))

def metadata_literals(blob):
    h = struct.unpack_from('<8I', blob)
    assert h[:2] == (4205910959, 39), h
    off, size, count, start, length, entries = h[2:]
    assert size == count * 4 and count == entries + 1
    values = struct.unpack_from(f'<{count}I', blob, off)
    assert values[0] == 0 and values[-1] == length and all((a <= b for a, b in zip(values, values[1:])))
    return [blob[start + a:start + b].decode('utf8') for a, b in zip(values, values[1:])]

def text_at(b, p):
    n, = struct.unpack_from('<I', b, p)
    assert p + 4 + n <= len(b)
    return (b[p + 4:p + 4 + n].decode('utf8'), p, p + 7 + n & ~3)

def scan():
    src = []
    ui = []
    names = []
    classes = collections.Counter()
    headers = collections.Counter()
    selected = ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')
    for file in selected:
        env = UnityPy.load(str(DATA / file))
        for o in env.objects:
            if o.type.name != 'MonoBehaviour':
                continue
            head = o.parse_monobehaviour_head()
            if not head.m_Script:
                continue
            cl = head.m_Script.deref_parse_as_object().m_ClassName
            classes[cl] += 1
            b = o.get_raw_data()
            if cl == 'AdvImportBook':
                book = parse_book(b)
                for s, sh in enumerate(book['sheets']):
                    rh = sh['rows'][0]['cells']
                    headers[tuple(rh)] += 1
                    for row_idx, row in enumerate(sh['rows'][1:], 1):
                        cells = row['cells']
                        fields = dict(zip(rh, cells))
                        txt = fields.get('Text', '')
                        if txt and (not row['comment']) and ('Command' in fields):
                            src.append(dict(pid=o.path_id, book=book['name'], sheet=s, row=row_idx, index=row['index'], cmd=fields['Command'], speaker=fields.get('Arg1', ''), window=fields.get('WindowType', ''), page=fields.get('PageCtrl', ''), source=txt, language_cells={k: v for k, v in fields.items() if k in ('Japanese', 'English', 'Simplified characters', 'Traditional Chinese') and v}))
                        if not 'Command' in fields and any((JP.search(x) for x in cells)) or (any(('Name' in x and len(x) < 70 for x in cells)) and book['name'].startswith(('Subroutine', 'Boot', 'Param'))):
                            names.append(dict(pid=o.path_id, book=book['name'], sheet=s, row=row_idx, headers=rh, fields=cells))
                continue
            if not head.m_GameObject:
                continue
            go = head.m_GameObject.deref_parse_as_object().m_Name
            txts = []
            if cl == 'TextMeshProUGUI':
                t, p, e = text_at(b, 88)
                if t:
                    txts = [(t, p, e)]
                font, mat = struct.unpack_from('<iqiq', b, e + 4)[1::2]
                sz = struct.unpack_from('<f', b, e + 192)[0]
            else:
                font = mat = sz = None
                if cl in {'Image', 'GameObject', 'RectTransform', 'TransitionableImage'}:
                    continue
                for p in range(28, len(b) - 8, 4):
                    n = struct.unpack_from('<I', b, p)[0]
                    if not 3 <= n <= min(3000, len(b) - p - 4):
                        continue
                    try:
                        t, _, e = text_at(b, p)
                    except (UnicodeDecodeError, AssertionError):
                        continue
                    if JP.search(t) and all((x.isprintable() or x in '\r\n\t' for x in t)) and (not any(b[p + 4 + n:e])):
                        txts.append((t, p, e))
            for t, p, e in txts:
                ui.append(dict(file=file, pid=o.path_id, component=cl, object=go, offset=p, end=e, source=t, font=font, mat=mat, size=sz))
    metadata = metadata_literals((DATA / 'Managed/Metadata/global-metadata.dat').read_bytes())
    for name, rows in dict(story=src, ui=ui, name_tables=names, native_jp=[dict(id=i, source=s) for i, s in enumerate(metadata) if JP.search(s)]).items():
        (ROOT / f'{name}.jsonl').write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), encoding='utf8')
        print(name, len(rows), flush=True)
    out = dict(classes=classes.most_common(), headers=[(list(k), v) for k, v in headers.items()], ui_classes=collections.Counter((x['component'] for x in ui)), ui_fonts=collections.Counter((str(x['font']) for x in ui)), metadata_literals=len(metadata))
    (ROOT / 'text_inventory.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
if __name__ == '__main__':
    scan()
