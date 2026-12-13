raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_258d8d25ef'))
from haruka_extract import decode_text
t = open(_ptp_config.value('input_e14e6b5889'), 'rb').read()
s0 = 50055
n = len(t) // 16
recs = []
for i in range(n):
    b = t[i * 16:(i + 1) * 16].split(b'\x00')[0]
    recs.append(decode_text(b) if b and b[0] & 128 else None)
idx = {}
for i, r in enumerate(recs):
    if r:
        idx.setdefault(r, []).append(i)
for name in ['私', '将臣くん', '九郎さん', 'ヒノエくん', '譲くん', '望美', '春日先輩', '春日', '神子']:
    print(name, '->', idx.get(name, 'NONE')[:12])
