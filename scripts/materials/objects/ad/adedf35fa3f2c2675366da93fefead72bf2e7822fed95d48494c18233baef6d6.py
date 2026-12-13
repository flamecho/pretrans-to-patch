raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import importlib.util, json, sys
from pathlib import Path
old = Path(_ptp_config.value('input_ed132b36f5'))
sys.path.insert(0, str(old))
from project import *
uf = font_helper('uf_font')
decode = font_helper('indexed_uf').decode_glyph
from PIL import ImageFont
profiles = load(old / 'font_preview_v2/preview_proof.json')['profiles']
result = {}
for p in profiles:
    name = p['name']
    result[name] = []
    for char in '中口0123456789ＡAＢBW!%.,':
        row = {'char': char}
        for label, folder in [('original', old / 'font_analysis'), ('v101', old / 'fonts_full')]:
            blob = (folder / name).read_bytes()
            f = uf.read_font(blob)
            g = f.glyphs[f.mapping[uf.utf8key(char)]]
            img = decode(blob, char)
            row[label] = {'cell': list(g[:2]), 'alpha_bbox': img.getchannel('A').point(lambda a: 255 if a >= 128 else 0).getbbox()}
        face = ImageFont.truetype(p['font'], round(p['raster_size'] * 16))
        row['full_em_advance'] = face.getlength(char) / 16
        result[name].append(row)
    print(name)
    for r in result[name]:
        print(r)
save(Path(_ptp_config.value('input_6f658549c7')) / 'font_diagnosis.json', result)
progress('用户截图确认v1.0.1名札数字过小，旧版字体视觉核验相关结论失效；正在隔离修正数字栅格字号并复核全文软换行。')
