raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json
import UnityPy
w = Path(__file__).resolve().parents[1] / _ptp_config.value('input_1bff7dacb3')
rows = []
for path in (w / 'resources/Data/StreamingAssets/aa/Switch').glob('*.bundle'):
    if '/naninovel-scripts' in path.as_posix():
        continue
    env = UnityPy.load(str(path))
    objects = {o.path_id: o for o in env.objects}
    trees = {}
    for o in env.objects:
        if o.type.name in ('MonoBehaviour', 'GameObject', 'RectTransform'):
            try:
                trees[o.path_id] = o.read_typetree()
            except Exception:
                continue
    names = {pid: d['m_Name'] for pid, d in trees.items() if 'm_Name' in d}
    for pid, d in trees.items():
        if 'm_CharacterTable' in d:
            print('FONT', path.name, pid, d['m_Name'], 'material', d.get('material'), 'fallback', d.get('m_FallbackFontAssetTable'), 'weights', d.get('m_FontWeightTable'))
        if 'm_text' not in d:
            continue
        go = d['m_GameObject']['m_PathID']
        g = trees[go]
        rect = None
        for comp in g.get('m_Component', []):
            target = comp['component']['m_PathID']
            t = trees.get(target, {})
            if 'm_SizeDelta' in t:
                rect = dict(t)
                rect['object_id'] = target
        row = {'file': path.name, 'id': pid, 'go': g['m_Name'], 'text': d['m_text'], 'font': d.get('m_fontAsset'), 'font_name': names.get(d.get('m_fontAsset', {}).get('m_PathID')), 'properties': {k: v for k, v in d.items() if any((s.lower() in k.lower() for s in ('fontSize', 'Wrapping', 'Overflow', 'margin', 'autoSizing', 'textAlignment', 'lineSpacing', 'maxVisibleLines', 'fontWeight')))}, 'rect': rect}
        chain = []
        current = rect
        seen = set()
        while current:
            own_go = trees.get(current['m_GameObject']['m_PathID'], {})
            chain.append({'name': own_go.get('m_Name'), 'size': current['m_SizeDelta'], 'anchor_min': current['m_AnchorMin'], 'anchor_max': current['m_AnchorMax']})
            father = current['m_Father']['m_PathID']
            if father in seen:
                break
            seen.add(father)
            current = trees.get(father)
            if current and 'm_SizeDelta' not in current:
                break
        row['hierarchy'] = chain
        rows.append(row)
        print('TMP', json.dumps(row, ensure_ascii=False), flush=True)
(w / 'repair_tmp_inventory.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
