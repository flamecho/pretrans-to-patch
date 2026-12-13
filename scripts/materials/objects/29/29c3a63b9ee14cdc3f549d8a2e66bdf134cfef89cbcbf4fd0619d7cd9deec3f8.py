raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, struct, sys, collections
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from source_inventory import *
from _lib.dd_utage import parse_book
import UnityPy

def main():
    env = UnityPy.load(str(ROOT / 'romfs_v102/Data/sharedassets1.assets'))
    evidence = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        h = o.parse_monobehaviour_head()
        if not h.m_Script or h.m_Script.deref_parse_as_object().m_ClassName != 'AdvImportBook':
            continue
        b = o.get_raw_data()
        bk = parse_book(b)
        tail = b[bk['end']:]
        if not tail:
            continue
        words = struct.unpack(f'<{len(tail) // 4}I', tail)
        entry = dict(pid=o.path_id, name=bk['name'], len=len(b), parsed=bk['end'], rows=len(bk['sheets'][0]['rows']), n=len(words), head=words[:20], end=words[-20:], min=min(words), max=max(words))
        if o.path_id in (2957, 2962, 3034, 3487):
            entry['before'] = list(struct.unpack('<16I', b[bk['end'] - 64:bk['end']]))
            entry['counts'] = collections.Counter(words).most_common(30)
        evidence.append(entry)
    (ROOT / 'native_ui/tail_integer_evidence.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf8')
    for e in evidence[:8]:
        print(e)
    o = next((o for o in env.objects if o.path_id == 2955))
    b = o.get_raw_data()
    (ROOT / 'native_ui/AdvChapterData.raw').write_bytes(b)
    print('chapterhead', b[:256].hex())
if __name__ == '__main__':
    main()
