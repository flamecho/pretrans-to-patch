raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
from PIL import Image, ImageDraw
freq = json.load(open(_ptp_config.value('input_09965917ad')))
img = Image.open(_ptp_config.value('input_0079d9bbc8'))
top = freq[:10]
out = Image.new('L', (5 * 220, 2 * 220), 15)
dr = ImageDraw.Draw(out)
for i, (h, n) in enumerate(top[:10]):
    code = int(h, 16)
    slot = (code >> 8 - 129) * 256 if False else ((code >> 8) - 129) * 256 + (code & 255)
    r, c = divmod(slot, 64)
    g = img.crop((max(0, c * 8 - 8), r * 8, c * 8 + 16, r * 8 + 8)).resize((210, 84), Image.NEAREST)
    out.paste(g, (i % 5 * 220, i // 5 * 220))
    dr.text((i % 5 * 220 + 4, i // 5 * 220 + 86), f'{h} slot{slot} row{r} col{c}', fill=220)
out.save(_ptp_config.value('input_f9e4a0671c'))
print('ok')
