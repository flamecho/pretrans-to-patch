"""Read actual original Unity font data and its directly serialized consumers."""
import _ptp_source_config_acd9fb83ee as _ptp_config
from collections import Counter
from io import BytesIO
import hashlib
import json
from pathlib import Path
import sys
W = Path(__file__).resolve().parent
S = Path(_ptp_config.value('input_d20ef536f9'))
sys.path[:0] = [str(W / 'deps'), str(S / 'cp313-win_amd64'), str(S / 'py3-none-any')]
import UnityPy
from fontTools.ttLib import TTFont

def main():
    root = W / 'source/romfs'
    folder = root / 'Data/StreamingAssets/prefab'
    paths = sorted((p for p in folder.iterdir() if p.suffix == '.jp' or p.name == 'logo'))
    paths += [p for p in [root / 'Data/resources.assets', root / 'Data/sharedassets0.assets', root / 'Data/globalgamemanagers.assets', root / 'Data/level0'] if p.is_file()]
    fonts, texts, effects, failures, summary = ([], [], [], [], [])
    for p in paths:
        rel = p.relative_to(root).as_posix()
        env = UnityPy.load(str(p))
        counts = Counter((o.type.name for o in env.objects))
        objects = {}
        for o in env.objects:
            if o.type.name not in ('Font', 'MonoBehaviour', 'GameObject', 'RectTransform'):
                continue
            try:
                tree = o.read_typetree()
            except Exception as e:
                failures.append(dict(member=rel, path_id=o.path_id, type=o.type.name, error=str(e)))
                continue
            key = (o.assets_file.name, o.path_id)
            objects[key] = (o, tree)
            if o.type.name == 'Font':
                raw = bytes(tree.get('m_FontData', []))
                digest = hashlib.sha256(raw).hexdigest()
                dest = W / 'font_sources/original' / f'{digest}.ttf'
                dest.parent.mkdir(parents=True, exist_ok=True)
                if not dest.exists():
                    dest.write_bytes(raw)
                tt = TTFont(BytesIO(raw)) if raw else None
                names = {str(i): tt['name'].getDebugName(i) for i in [1, 2, 4, 6]} if tt else {}
                row = dict(member=rel, serialized_file=o.assets_file.name, path_id=o.path_id, name=tree.get('m_Name'), bytes=len(raw), sha256=digest, extracted=str(dest), names=names, native_size=tree.get('m_FontSize'), default_style=tree.get('m_DefaultStyle'), dynamic_data=bool(raw), native_character_rects=len(tree.get('m_CharacterRects', [])), cmap_characters=len(tt.getBestCmap()) if tt else 0, weight=tt['OS/2'].usWeightClass if tt and 'OS/2' in tt else None)
                fonts.append(row)
            elif o.type.name == 'MonoBehaviour' and 'm_Text' in tree:
                texts.append(dict(member=rel, serialized_file=o.assets_file.name, path_id=o.path_id, game_object=tree.get('m_GameObject'), script=tree.get('m_Script'), text=tree['m_Text'], font_data=tree.get('m_FontData'), font=tree.get('m_fontAsset'), material=tree.get('m_Material'), color=tree.get('m_Color'), raycast=tree.get('m_RaycastTarget')))
            elif o.type.name == 'MonoBehaviour' and 'm_EffectDistance' in tree:
                effects.append(dict(member=rel, serialized_file=o.assets_file.name, path_id=o.path_id, game_object=tree.get('m_GameObject'), script=tree.get('m_Script'), color=tree.get('m_EffectColor'), distance=tree.get('m_EffectDistance'), use_graphic_alpha=tree.get('m_UseGraphicAlpha')))
        for row in [x for x in texts if x['member'] == rel]:
            go = row.get('game_object') or {}
            pair = objects.get((row['serialized_file'], go.get('m_PathID')))
            if pair:
                row['game_object_name'] = pair[1].get('m_Name')
                for c in pair[1].get('m_Component', []):
                    ref = c.get('component', {})
                    component = objects.get((row['serialized_file'], ref.get('m_PathID')))
                    if component and component[0].type.name == 'RectTransform':
                        row['rect_transform'] = {k: component[1].get(k) for k in ['m_AnchorMin', 'm_AnchorMax', 'm_AnchoredPosition', 'm_SizeDelta', 'm_Pivot', 'm_LocalScale']}
        summary.append(dict(member=rel, types=dict(counts)))
        print(rel, 'fonts', sum((x['member'] == rel for x in fonts)), 'texts', sum((x['member'] == rel for x in texts)), flush=True)
    report = dict(fonts=fonts, texts=texts, effects=effects, parse_failures=failures, files=summary)
    (W / 'original_font_and_ui_inventory.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    unique = {x['sha256']: x for x in fonts}
    print('UNIQUE FONTS', json.dumps(list(unique.values()), ensure_ascii=False, indent=2))
    print('TEXT CONSUMERS', len(texts), 'EFFECTS', len(effects), 'PARSE FAILURES', len(failures))
if __name__ == '__main__':
    main()
