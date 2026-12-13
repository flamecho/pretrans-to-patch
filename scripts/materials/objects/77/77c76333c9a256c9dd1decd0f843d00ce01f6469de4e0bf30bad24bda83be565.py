raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_f7933b3e49'))
d = open(_ptp_config.value('input_092c05bd5a'), 'rb').read()
print('size', len(d))
k = 'おい、'.encode('cp932')
i = 0
occ = []
while True:
    i = d.find(k, i)
    if i < 0:
        break
    occ.append(i)
    i += 1
print('おい、 occurrences:', len(occ))
for pos in occ[:8]:
    print(f'@{pos:#x}:', d[pos:pos + 40].hex())
    print('   ', d[pos:pos + 40].decode('cp932', errors='replace'))
