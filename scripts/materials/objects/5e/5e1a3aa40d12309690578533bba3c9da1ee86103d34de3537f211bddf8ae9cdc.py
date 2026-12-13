raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import re
HDR = re.compile(b'\\x03[0-9A-F]{20}\\x00[0-9A-F]{3},')
p = _ptp_config.value('input_54a89e4264')
d = open(p, 'rb').read()
d2 = HDR.sub(b'', d)
lines = [l.decode('cp932', 'replace') for l in d2.split(b'\r') if l and l[0:1] in (b'.', b'*') and (not re.search(b'[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', l))]
blocks = []
cur = []
for l in lines:
    if l.lower().startswith('.init') and cur:
        blocks.append(cur)
        cur = [l]
    else:
        cur.append(l)
if cur:
    blocks.append(cur)
for i, b in enumerate(blocks):
    mes = [x for x in b if x.lower().startswith('.mes ')]
    ses = [x for x in b if x.lower().startswith('.se ')]
    print(i + 1, 'mes', len(mes), 'se', ses[:2])
    print('   first:', mes[0][:70] if mes else '')
    print('   last :', mes[-1][:70] if mes else '')
