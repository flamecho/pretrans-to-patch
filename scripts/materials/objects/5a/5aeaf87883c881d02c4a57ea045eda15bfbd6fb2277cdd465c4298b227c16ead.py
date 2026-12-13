raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image, ImageDraw
img = Image.open(_ptp_config.value('input_13b9df9e12'))
y0 = 40
sheet = Image.new('L', (32 * 9 * 6, 4 * 20 * 6), 20)
dr = ImageDraw.Draw(sheet)
for r in range(4):
    for c in range(32):
        k = r * 32 + c
        x0 = k % 64 * 8
        yy = y0 + r * 16
        g = img.crop((x0, yy, x0 + 8, yy + 16)).resize((48, 96), Image.NEAREST)
        sheet.paste(g, (c * 54, r * 120))
        dr.text((c * 54 + 40, r * 120 + 88), str(k % 64), fill=180)
sheet.save(_ptp_config.value('input_333a4553b8'))
print('ok')
