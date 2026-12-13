raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
im = Image.open(_ptp_config.value('input_171b0335ce'))
crop = im.crop((0, 0, 160, 160)).resize((640, 640), Image.NEAREST)
crop.save(_ptp_config.value('input_bdb6e2e45a'))
crop2 = im.crop((0, 400, 160, 560)).resize((640, 640), Image.NEAREST)
crop2.save(_ptp_config.value('input_dae4acdf64'))
print('saved')
