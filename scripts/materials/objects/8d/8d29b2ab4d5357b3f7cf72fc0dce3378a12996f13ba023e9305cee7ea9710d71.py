raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import UnityPy
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_a31496dfdb')
allrows = []
for p in (w / 'Data/StreamingAssets/prefab').glob('*.jp'):
    e = UnityPy.load(str(p))
    trees = {}
    for o in e.objects:
        if o.type.name in ('MonoBehaviour', 'GameObject', 'RectTransform', 'TextAsset'):
            try:
                trees[o.path_id] = o.read_typetree()
            except Exception:
                continue
    for o in e.objects:
        d = trees.get(o.path_id)
        if not d:
            continue
        if o.type.name == 'TextAsset':
            print('TA', p.name, o.path_id, d['m_Name'], repr(d['m_Script'][:100]))
        font = d.get('m_FontData')
        if isinstance(font, dict):
            go = trees[d['m_GameObject']['m_PathID']]
            rects = []
            for comp in go['m_Component']:
                t = trees.get(comp['component']['m_PathID'], {})
                if 'm_SizeDelta' in t:
                    rects.append(t)
            row = {'file': p.name, 'object': o.path_id, 'go': go['m_Name'], 'font_data': font, 'text': d.get('m_Text'), 'rects': rects}
            allrows.append(row)
            print('TEXT', json.dumps(row, ensure_ascii=False))
        if any((k in d for k in ('nameList', 'NameList', 'names', 'Names'))):
            print('NAMETREE', p.name, o.path_id, d)
        raw = o.get_raw_data()
        if any((x.encode('utf-8') in raw for x in ('クライド', 'アリア'))):
            print('NAMES', p.name, o.path_id, o.type.name, len(raw), list(d))
out = w.parents[1] / 'repair_text_components.json'
out.write_text(json.dumps(allrows, ensure_ascii=False, indent=2), encoding='utf-8')
print('COUNT', len(allrows), 'OUTPUT', out)
