raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import json
from PIL import Image, ImageDraw
freq = json.load(open(_ptp_config.value('input_c176370188')))
img = Image.open(_ptp_config.value('input_2f41c59ef1'))
top = freq[:40]
out = Image.new('L', (10 * 100, 4 * 130), 15)
dr = ImageDraw.Draw(out)
for i, (h, n) in enumerate(top):
    code = int(h, 16)
    lead, trail = (code >> 8, code & 255)
    slot = (lead - 129) * 256 + trail
    r, c = divmod(slot, 64)
    g = img.crop((c * 8, r * 8, c * 8 + 8, r * 8 + 8)).resize((90, 90), Image.NEAREST)
    out.paste(g, (i % 10 * 100, i // 10 * 130))
    dr.text((i % 10 * 100 + 2, i // 10 * 130 + 92), h, fill=200)
out.save(_ptp_config.value('input_6fbcaea05a'))
print('ok')
