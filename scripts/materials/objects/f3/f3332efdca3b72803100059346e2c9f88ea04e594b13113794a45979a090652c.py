raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
img = Image.open(_ptp_config.value('input_28e234e865'))
img.resize((512, 218), Image.NEAREST).save(_ptp_config.value('input_096e6de5a0'))
from PIL import ImageDraw
crop = img.crop((0, 96, 256, 192)).resize((1024, 384), Image.NEAREST)
dr = ImageDraw.Draw(crop)
for x in range(0, 257, 16):
    dr.line([(x * 4, 0), (x * 4, 384)], fill=70, width=1)
for y in range(0, 97, 16):
    dr.line([(0, y * 4), (1024, y * 4)], fill=70, width=1)
crop.save(_ptp_config.value('input_077ef0e0b8'))
print('ok')
