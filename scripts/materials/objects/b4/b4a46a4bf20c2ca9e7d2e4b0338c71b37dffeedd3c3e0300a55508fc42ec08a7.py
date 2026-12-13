raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json, struct, sys, collections
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import *
from _lib.dd_utage import parse_book
from probe_ui import strs
import UnityPy

def main():
    env = UnityPy.load(str(ROOT / 'romfs_v102/Data/sharedassets1.assets'))
    obs = {o.path_id: o for o in env.objects}
    out = []
    tails = []
    for o in env.objects:
        if o.type.name != 'MonoBehaviour':
            continue
        h = o.parse_monobehaviour_head()
        if not h.m_Script:
            continue
        cl = h.m_Script.deref_parse_as_object().m_ClassName
        b = o.get_raw_data()
        if cl == 'AdvImportBook':
            bk = parse_book(b)
            tail = b[bk['end']:]
            if tail:
                tails.append(dict(pid=o.path_id, name=bk['name'], size=len(tail), hex=tail[:128].hex(), strings=strs(b)[-15:]))
        elif cl not in ('TextMeshProUGUI', 'UguiLocalize'):
            ss = strs(b)
            if cl in ('AdvChapterData', 'AdvImportScenarios', 'CustomProjectSetting', 'UtageForAddressableAdvEngineStarter') or any((any(('\u3040' <= c <= 'ヿ' for c in x[1])) for x in ss)):
                out.append(dict(pid=o.path_id, cls=cl, len=len(b), strings=ss, hex=b[:256].hex()))
    (ROOT / 'native_ui/contracts.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf8')
    (ROOT / 'native_ui/tails.json').write_text(json.dumps(tails, ensure_ascii=False, indent=2), encoding='utf8')
    print('other objects', [(x['pid'], x['cls'], x['len'], len(x['strings'])) for x in out])
    print('tails', len(tails), 'sizes', collections.Counter((x['size'] for x in tails)).most_common(10))
    for x in tails[:2]:
        print(x)
    for x in out:
        if x['len'] < 5000:
            print(x)
if __name__ == '__main__':
    main()
