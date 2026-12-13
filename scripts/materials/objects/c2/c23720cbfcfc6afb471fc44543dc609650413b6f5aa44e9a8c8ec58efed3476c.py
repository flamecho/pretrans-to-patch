raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import json
from native_font_check import W
from garnet_font import Font
from smooth_palette_v7 import smooth_palette
from probe_reselect_v7 import FACES, SAMPLE, EXTRA
from raster_smooth_v7 import bake_smooth, GlyphClippingError
original = Font((W / 'font_original.uf').read_bytes())
elf = (W / 'EBOOT.elf').read_bytes()
palette = smooth_palette(elf[1062088:1062096])
results = []
for name, path in FACES.items():
    for baseline, outline, offset in [(22, 1.5, 0), (21, 1.5, 0), (21, 1.375, 0), (21, 1.25, 0), (21, 1.5, -0.25), (20, 1.5, -0.25)]:
        failed = []
        for char in dict.fromkeys(SAMPLE + EXTRA):
            width, height, _, _ = original.record(original.index(char))
            try:
                bake_smooth(char, path, width, height, palette, baseline=baseline, outline=outline, x_offset=offset, scale=32)
            except GlyphClippingError as exc:
                failed.append(str(exc))
        result = dict(face=name, size=16, baseline=baseline, outline=outline, x_offset=offset, failures=failed)
        results.append(result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
(W / 'font_fit_probe_v7.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
