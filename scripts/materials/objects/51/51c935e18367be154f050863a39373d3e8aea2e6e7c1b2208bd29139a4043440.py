raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections, json, re, struct, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import *
import UnityPy
from _lib.dd_utage import parse_book

def strs(b):
    out = []
    for p in range(28, len(b) - 4, 4):
        n, = struct.unpack_from('<I', b, p)
        if 0 < n <= min(5000, len(b) - p - 4):
            try:
                s = b[p + 4:p + 4 + n].decode('utf8')
            except UnicodeError:
                continue
            if all((c.isprintable() or c in '\r\n\t' for c in s)) and (not any(b[p + 4 + n:p + 7 + n & ~3])):
                out.append([p, s])
    return out

def main():
    out = []
    books = []
    texts = []
    for f in ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets'):
        env = UnityPy.load(str(ROOT / 'romfs_v102/Data' / f))
        obs = {o.path_id: o for o in env.objects}
        for o in env.objects:
            if o.type.name == 'TextAsset':
                d = o.read()
                texts.append(dict(file=f, pid=o.path_id, name=d.m_Name, text=d.m_Script))
            if o.type.name != 'MonoBehaviour':
                continue
            h = o.parse_monobehaviour_head()
            if not h.m_Script:
                continue
            cl = h.m_Script.deref_parse_as_object().m_ClassName
            go = h.m_GameObject.deref_parse_as_object().m_Name if h.m_GameObject else ''
            b = o.get_raw_data()
            if cl == 'AdvImportBook':
                bk = parse_book(b)
                if not bk['name'].startswith(('S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8', 'S9')):
                    books.append(dict(pid=o.path_id, book=bk['name'], sheets=bk['sheets'], end=bk['end'], length=len(b)))
                continue
            if cl in ('UguiLocalize', 'LanguageManager') or any((x in cl.lower() for x in ('inputname', 'localiz', 'system', 'param', 'character', 'config', 'name'))):
                out.append(dict(file=f, pid=o.path_id, cls=cl, go=go, len=len(b), strings=strs(b), hex=b.hex() if cl in ('UguiLocalize', 'LanguageManager') else ''))
    for name, data in [('components', out), ('nonstory_books', books), ('textassets', texts)]:
        (ROOT / 'native_ui' / f'{name}.json').write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8')
    print('components', len(out), 'textassets', len(texts), 'books', len(books))
    print('classes', collections.Counter((x['cls'] for x in out)))
    print('texts', [(x['file'], x['pid'], x['name'], len(x['text'])) for x in texts])
    print('books', [(x['pid'], x['book']) for x in books])
    for x in out:
        if x['cls'] == 'LanguageManager':
            print(x)
if __name__ == '__main__':
    main()
