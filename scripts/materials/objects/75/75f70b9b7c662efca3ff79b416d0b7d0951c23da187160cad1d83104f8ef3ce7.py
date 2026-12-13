raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os

def cut(iso, lba, size, out):
    with open(iso, 'rb') as f, open(out, 'wb') as o:
        f.seek(lba * 2048)
        left = size
        while left > 0:
            b = f.read(min(1 << 22, left))
            if not b:
                break
            o.write(b)
            left -= len(b)
    print(out, os.path.getsize(out))
cut(_ptp_config.value('input_e47005cb15'), 242512, 374471504, _ptp_config.value('input_d65aaaf895'))
cut(_ptp_config.value('input_3702b8ffbd'), 54512, 196405376, _ptp_config.value('input_324d9e35da'))
