raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image, ImageDraw
img = Image.open(_ptp_config.value('input_afd7e2d6bc'))
for r in range(4):
    crop = img.crop((0, r * 8, 512, (r + 1) * 8)).resize((512 * 3, 8 * 3), Image.NEAREST)
    crop.save(f"{_ptp_config.value('input_db45689826')}{r}.png")
print('ok')
