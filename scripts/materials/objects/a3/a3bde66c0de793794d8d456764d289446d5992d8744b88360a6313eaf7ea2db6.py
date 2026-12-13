raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image, ImageDraw
img = Image.open(_ptp_config.value('input_8de9eff8e3'))
print('atlas size:', img.size)
crop = img.crop((0, 0, 256, 32))
crop = crop.resize((256 * 6, 32 * 6), Image.NEAREST)
d = ImageDraw.Draw(crop)
for k in range(33):
    x = k * 8 * 6
    d.line([(x, 0), (x, 32 * 6)], fill=128)
    d.text((x + 2, 2), str(k), fill=255)
crop.save(_ptp_config.value('input_cc39f97a8c'))
crop2 = img.crop((0, 32, 256, 64)).resize((256 * 6, 32 * 6), Image.NEAREST)
d2 = ImageDraw.Draw(crop2)
for k in range(33):
    x = k * 8 * 6
    d2.line([(x, 0), (x, 32 * 6)], fill=128)
    d2.text((x + 2, 2), str(k + 32), fill=255)
crop2.save(_ptp_config.value('input_b861ba5bcf'))
print('saved')
