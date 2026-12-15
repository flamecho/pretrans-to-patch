"""Measure real source bitmap ink and vector candidates without making a patch."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import json
from pathlib import Path
import sys
import numpy as np
from PIL import ImageFont
WORK = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_4511f46f90'))
from _lib.indexed_uf import decode_glyph
SAMPLE = '天地世界王子公主人心'
ROOT = WORK.parent / 'resources/fonts'
for name, face, sizes in (('advfont.ffu', ROOT / 'source-han-serif/SourceHanSerifSC-Regular.otf', (42, 44, 46, 48)), ('advfont2.ffu', ROOT / 'chill-round-v3.200/ChillRoundFRegular.otf', (42, 44, 46, 48)), ('sysfont.ffu', ROOT / 'source-han-sans/SourceHanSansSC-Medium.otf', (26, 28, 30, 32))):
    data = (WORK / 'font_analysis' / name).read_bytes()
    bounds = []
    densities = []
    for char in SAMPLE:
        pixels = np.asarray(decode_glyph(data, char))
        alpha = pixels[:, :, 3] > 32
        white = alpha & (pixels[:, :, 0] > 128)
        yy, xx = np.where(alpha)
        bounds.append((int(xx.min()), int(yy.min()), int(xx.max() + 1), int(yy.max() + 1)))
        densities.append((int(white.sum()), int(alpha.sum())))
    print(name, 'native mean bbox', np.mean(bounds, axis=0).round(2).tolist(), 'fill/outer area', np.mean(densities, axis=0).round(2).tolist())
    for size in sizes:
        font = ImageFont.truetype(str(face), size)
        b = np.array([font.getbbox(char, anchor='ls') for char in SAMPLE])
        print(face.name, size, 'mean vector bbox', np.mean(b, axis=0).round(2).tolist(), 'range y', b[:, 1].min(), b[:, 3].max())
