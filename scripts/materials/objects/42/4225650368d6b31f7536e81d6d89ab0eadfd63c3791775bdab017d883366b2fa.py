raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0a3046901b as _ptp_config
from pathlib import Path
from PIL import Image, ImageFont, ImageDraw
import numpy as np, json
w = Path(_ptp_config.value('input_4e431019cc'))
f = w.parent / 'resources/fonts'
d = f / 'Kamigami_NS_candidates_20261206'
fonts = [('原版 FOT-Skip Std M', next((w / 'preview/fonts').glob('original_Data_data.unity3d_*.ttf'))), ('霞鹜新晰黑', f / 'Kamigami_NS_candidates_20261205/LxgwNeoXiHei/LXGWNeoXiHei.ttf'), ('IBM Plex SC Light', d / 'IBMPlexSansSC/IBMPlexSansSC-Light.ttf'), ('IBM Plex SC Regular', d / 'IBMPlexSansSC/IBMPlexSansSC-Regular.ttf'), ('IBM Plex SC Text', d / 'IBMPlexSansSC/IBMPlexSansSC-Text.ttf'), ('未来荧黑 Light', d / 'GlowSans/release/GlowSansSC-Normal-Light.otf'), ('未来荧黑 Book', d / 'GlowSans/release/GlowSansSC-Normal-Book.otf'), ('未来荧黑 Regular', d / 'GlowSans/release/GlowSansSC-Normal-Regular.otf'), ('思源黑体 Light', f / 'source-han-sans/SourceHanSansSC-Light.otf'), ('寒蝉团圆体 Regular', f / 'chill-round-v3.200/ChillRoundFRegular.otf')]
out = w / 'preview/reselection_20261206'
out.mkdir(exist_ok=True)
im = Image.new('RGB', (1300, len(fonts) * 116 + 35), '#faf8f3')
draw = ImageDraw.Draw(im)
lab = ImageFont.truetype(str(f / 'source-han-sans/SourceHanSansSC-Regular.otf'), 19)
rows = []
for i, (name, path) in enumerate(fonts):
    y = i * 116 + 5
    draw.text((20, y), name, font=lab, fill='black')
    font = ImageFont.truetype(str(path), 48)
    draw.text((20, y + 80), '春夏秋冬花月星空物語，。？！……——', font=font, anchor='ls', fill='black')
    vals = []
    for ch in '春夏秋冬花月星空物語':
        m, _ = font.getmask2(ch, mode='L', anchor='ls')
        a = np.array(m).reshape(m.size[1], m.size[0])
        ys, xs = np.where(a >= 128)
        vals.append({'ch': ch, 'ink_w': int(xs.max() - xs.min() + 1), 'ink_h': int(ys.max() - ys.min() + 1), 'black_pixels': int((a >= 128).sum()), 'advance': font.getlength(ch)})
    rows.append({'name': name, 'path': str(path), 'glyph_metrics': vals})
im.save(out / 'internal_candidate_screening.png')
(out / 'internal_metrics.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
print(im.size)
