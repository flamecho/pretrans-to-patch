raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image, ImageDraw
img = Image.open(_ptp_config.value('input_ec06136395'))
for b in range(6):
    crop = img.crop((0, b * 8, 512, (b + 1) * 8)).resize((512 * 2, 8 * 6), Image.NEAREST)
    d = ImageDraw.Draw(crop)
    for x in range(0, 513, 16):
        d.line([(x * 2, 0), (x * 2, 48)], fill=90, width=1)
    d.text((4, 40), f'band {b} (y{b * 8}-{b * 8 + 8})', fill=255)
    crop.save(f"{_ptp_config.value('input_eb97fd4844')}{b}.png")
print('ok')
