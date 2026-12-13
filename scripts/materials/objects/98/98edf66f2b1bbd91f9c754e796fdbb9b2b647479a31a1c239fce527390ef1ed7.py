raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
from pathlib import Path
import sys, json
sys.path.insert(0, _ptp_config.value('input_6b6d84be37'))
import native_font_preview as n
from PIL import Image, ImageDraw
manifest = json.loads((n.REPORT / 'approved-candidate-preview-manifest.json').read_text('utf-8'))
p = next((p for p in manifest['profiles'] if p['id'] == 'name'))
g = p['raster']
raw = n.raster(n.SHARED / p['font'], 88, g['em'], g['x'], g['baseline'], 0, [255, 255, 255])
rows = n.read_rows(n.WORK / 'original_KERNING_NAME.BIN')
dec = n.decode_from_atlas((n.WORK / 'preview_FONT_NAME.DDS').read_bytes(), p, rows)
out = Image.new('RGB', (880, 540), (38, 42, 48))
draw = ImageDraw.Draw(out)
for i, c in enumerate('心日水花'):
    for y, img in ((0, raw[c][0]), (270, dec[c])):
        im = img.resize((264, 264), Image.Resampling.NEAREST)
        out.paste(im, (i * 220, y), im)
out.save(n.WORK / 'raw-vs-dds-diagnostic.png')
print('raw candidate alpha values', sorted(set(raw['日'][0].getchannel('A').getdata()))[:50])
