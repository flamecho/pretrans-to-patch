raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
d = open(_ptp_config.value('input_36a9565b3b'), 'rb').read()
k = 'すみません、'.encode('cp932')
i = 0
n = 0
while n < 8:
    i = d.find(k, i)
    if i < 0:
        break
    print(f'@{i:#x}:', d[i:i + 50].hex())
    print('   ', d[i:i + 50].decode('cp932', errors='replace')[:40])
    n += 1
    i += 1
