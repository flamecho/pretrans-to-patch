raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
src = _ptp_config.value('input_10be385c6a')
dst = _ptp_config.value('input_2a39562a21')
if not os.path.exists(dst):
    os.link(src, dst)
    print('hardlink created')
else:
    print('exists')
print(os.path.getsize(dst), os.path.getsize(src))
