from __future__ import annotations
import collections
import dataclasses
import importlib.util
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '_pydeps'))
import UnityPy
from fontTools.ttLib import TTFont
from PIL import ImageFont

def main():
    media = ROOT / 'extract/cache/psarc/Media'
    summaries = []
    for path in media.iterdir():
        if path.suffix not in {'.assets', ''} or path.name.endswith('.resS'):
            continue
        env = UnityPy.load(str(path))
        count = collections.Counter((o.type.name for o in env.objects))
        gameobjects, scripts, fonts, textassets = ({}, {}, [], [])
        monos = []
        for obj in env.objects:
            if obj.type.name == 'GameObject':
                t = obj.read_typetree()
                gameobjects[obj.path_id] = t.get('m_Name')
            elif obj.type.name == 'MonoScript':
                t = obj.read_typetree()
                scripts[obj.path_id] = {k: t.get(k) for k in ['m_Name', 'm_ClassName', 'm_Namespace', 'm_AssemblyName']}
            elif obj.type.name == 'Font':
                t = obj.read_typetree()
                fonts.append({'id': obj.path_id, 'name': t.get('m_Name'), 'size': t.get('m_FontSize'), 'count': len(t.get('m_CharacterRects', [])), 'samples': [x for x in t.get('m_CharacterRects', []) if x['index'] in map(ord, '東京山手恋愛，。？！')], 'metrics': {k: v for k, v in t.items() if k not in {'m_CharacterRects', 'm_KerningValues', 'm_FontData'}}})
            elif obj.type.name == 'TextAsset':
                t = obj.read()
                s = t.m_Script.encode('utf-8', 'surrogateescape') if isinstance(t.m_Script, str) else t.m_Script
                textassets.append({'id': obj.path_id, 'name': t.m_Name, 'bytes': len(s), 'head_hex': s[:18].hex()})
            elif obj.type.name == 'MonoBehaviour':
                monos.append(obj)
        matches = []
        for obj in monos:
            try:
                t = obj.read_typetree()
            except Exception as exc:
                matches.append({'id': obj.path_id, 'error': str(exc)[:160]})
                continue
            encoded = json.dumps(t, ensure_ascii=False)
            if any((x in encoded.lower() for x in ['font', 'text', 'message', 'humming'])):
                go = t.get('m_GameObject', {}).get('m_PathID')
                script = t.get('m_Script', {}).get('m_PathID')
                matches.append({'id': obj.path_id, 'game_object': gameobjects.get(go), 'script': scripts.get(script), 'tree': t})
        summary = {'file': path.name, 'counts': dict(count), 'fonts': fonts, 'textassets': textassets, 'scripts': scripts, 'font_text_components': matches}
        summaries.append(summary)
        print(path.name, dict(count), 'text/font components', len(matches))
    out = ROOT / 'extract/font_consumers_inventory.json'
    out.write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding='utf-8')
    for item in summaries:
        for font in item['fonts']:
            print(json.dumps({'file': item['file'], 'font': font}, ensure_ascii=False))
    probe = ROOT / 'candidates/genjyuu/GenJyuuGothic-Medium.ttf'
    face = TTFont(probe)
    raster = ImageFont.truetype(str(probe), 22)
    print('GenJyuu verified', len(face.getBestCmap()), raster.getbbox('東京山手恋愛，。？！'))
    print('OUTPUT', out)
if __name__ == '__main__':
    main()
