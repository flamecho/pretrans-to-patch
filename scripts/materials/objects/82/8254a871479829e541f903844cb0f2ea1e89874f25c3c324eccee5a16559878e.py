raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_896f4d7b13'), 'rb').read()
print('size', len(d))
print('head 64:', d[:64].hex())
print('ascii:', ''.join((chr(b) if 32 <= b < 127 else '.' for b in d[:64])))
import re
m = re.findall(b'[\\x82\\x88\\x89\\x8a][\\x40-\\xfc][\\x82\\x88][\\x40-\\xfc]', d[:200000])
print('sjis-ish pairs in first 200k:', len(m))
print(d[48:112].hex())
