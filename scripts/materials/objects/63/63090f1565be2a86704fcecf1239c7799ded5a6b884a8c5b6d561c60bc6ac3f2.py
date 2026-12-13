raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from PIL import Image
img = Image.open(_ptp_config.value('input_bd139c1a14'))
img.crop((0, 0, 128, 32)).resize((1024, 256), Image.NEAREST).save(_ptp_config.value('input_66f1cea226'))
print('ok')
