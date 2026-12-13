raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_99339a0b05 as _ptp_config
from pathlib import Path
import sys
import json
import numpy as np
sys.path[:0] = [_ptp_config.value('input_35469639b2'), _ptp_config.value('input_215c1eda7a'), _ptp_config.value('input_cf956a6167')]
from _lib.indexed_uf import decode_glyph
from PIL import Image
ROOT = Path(__file__).parent
sample = '天地世界光明永遠約束'
report = {}
for name in ('advfont.ffu', 'sysfont.ffu'):
    data = (ROOT / 'inputs' / name).read_bytes()
    rows = []
    for c in sample:
        image = decode_glyph(data, c)
        pixels = np.array(image)
        fill = pixels[:, :, 0] * (pixels[:, :, 3] / 255) > 127
        outline = pixels[:, :, 3] > 100

        def bounds(mask):
            yy, xx = np.where(mask)
            return [int(xx.min()), int(yy.min()), int(xx.max() + 1), int(yy.max() + 1)] if len(xx) else None
        rows.append(dict(char=c, size=image.size, fill_bounds=bounds(fill), outer_bounds=bounds(outline), fill_area=float((pixels[:, :, 0] / 255 * pixels[:, :, 3] / 255).sum()), alpha_area=float((pixels[:, :, 3] / 255).sum())))
    report[name] = rows
print(json.dumps(report, ensure_ascii=False, indent=2))
(ROOT / 'original_sample_metrics.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
