raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image, ImageDraw
img = Image.open(_ptp_config.value('input_1cb68df54d'))
crop = img.crop((0, 144, 128, 208)).resize((1024, 512), Image.NEAREST)
dr = ImageDraw.Draw(crop)
for x in range(0, 129, 8):
    dr.line([(x * 8, 0), (x * 8, 512)], fill=70, width=1)
crop.save(_ptp_config.value('input_9e0f3f9c5a'))
print('ok')
