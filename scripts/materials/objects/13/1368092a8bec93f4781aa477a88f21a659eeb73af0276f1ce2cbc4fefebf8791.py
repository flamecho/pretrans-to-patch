raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_63f4ba1fb4'))
from malie_extract import parse_exec
P = parse_exec(open('dump/mem.bin', 'rb').read()[4926552:])
vIdx, STRT, VD = (P['vIdx'], P['STRT'], P['VM_DATA'])
S = [STRT[o:o + l].decode('utf-16-le', 'replace') for o, l in vIdx]
for kw in ['【', '用語', '辞典', '事典', '豆知識', '解説']:
    h = [k for k, s in enumerate(S) if kw in s]
    print(kw, len(h), [S[k][:60] for k in h[:2]])
d = VD.decode('utf-16-le', 'replace')
print('VM_DATA utf16 len', len(d))
for kw in ['用語', '辞典', '【']:
    h = [m for m in range(len(d)) if d.startswith(kw, m)]
    print('VD', kw, len(h), [d[m:m + 40] for m in h[:2]])
