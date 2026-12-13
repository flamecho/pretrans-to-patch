raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
b = open(_ptp_config.value('input_05cba6664f'), 'rb').read()
print('size', len(b))
print('head 128B:', b[:128].hex())
ss = re.findall(b'[ -~]{6,}', b[:500000])
print('ascii strings (first 30):', [x.decode() for x in ss[:30]])
z = 0
i = 0
while True:
    i = b.find(b'x\xda', i)
    if i < 0:
        break
    z += 1
    i += 1
print('78da count:', z)
print('ESE count:', b.count(b'ESE'), '| .nbd:', b.count(b'.nbd'), '| .msg:', b.count(b'.msg'))
