raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from project import *
from fontTools.ttLib import TTFont
from PIL import ImageFont
import UnityPy
import io
from collections import Counter
preview = WORK / 'font_preview'
preview.mkdir(exist_ok=True)
env = UnityPy.load(str(WORK / 'unpacked/romfs/Data/StreamingAssets/prefab/advui.jp'))
objects = {o.path_id: o for o in env.objects}
fonts = {}
for obj in env.objects:
    if obj.type.name != 'Font':
        continue
    tree = obj.read_typetree()
    blob = bytes(tree['m_FontData'])
    font = TTFont(io.BytesIO(blob))
    path = preview / (tree['m_Name'] + ('.otf' if blob[:4] == b'OTTO' else '.ttf'))
    path.write_bytes(blob)
    fonts[obj.path_id] = tree['m_Name']
    print('FONT', tree['m_Name'], len(blob), font.sfntVersion, font['head'].unitsPerEm, font['OS/2'].usWeightClass, 'hhea', font['hhea'].ascent, font['hhea'].descent, 'typo', font['OS/2'].sTypoAscender, font['OS/2'].sTypoDescender)
    print('SAMPLE', [(c, c in font.getBestCmap().values()) for c in ()], [c for c in '永国心月花雨空魔法学' if ord(c) not in font.getBestCmap()])
print('VISIBLE REFERENCES')
components = json.loads((WORK / 'ui_components.json').read_text(encoding='utf-8'))
for row in components:
    if not row['font']:
        continue
    print(row['file'].split('/')[-1], row['game_object'], repr(row['current']), fonts.get(row['font']['m_Font']['m_PathID']), row['font']['m_FontSize'], 'style', row['font']['m_FontStyle'])
effects = []
for file in sorted((WORK / 'unpacked/romfs/Data/StreamingAssets/prefab').glob('*.jp')):
    current = UnityPy.load(str(file))
    current_objs = {o.path_id: o for o in current.objects}
    for obj in current.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        try:
            tree = obj.read_typetree()
        except Exception:
            continue
        if 'm_EffectColor' in tree or 'm_EffectDistance' in tree:
            go = current_objs[tree['m_GameObject']['m_PathID']].read_typetree()
            effects.append(dict(file=file.name, id=obj.path_id, go=go['m_Name'], tree=tree))
save(preview / 'source_effects.json', effects)
print('EFFECTS', len(effects), Counter((x['file'] for x in effects)))
log(_ptp_config.value('text_data_f15260a11c'))
