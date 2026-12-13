raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_8b46f7716a'))
from haruka_extract import decode_text
t = open(_ptp_config.value('input_f04489467e'), 'rb').read()
start = 50055
recs = []
off = start
while off + 16 <= len(t):
    b = t[off:off + 16].split(b'\x00')[0]
    recs.append(decode_text(b) if b and b[0] & 128 else None)
    off += 16
print('records from 50055:', len(recs))
idx = {}
for i, r in enumerate(recs):
    if r:
        idx.setdefault(r, []).append(i)
for name in ['私', '将臣くん', '九郎さん', 'ヒノエくん', '譲くん', '望美', '春日先輩', '春日', '神子', '景時さん']:
    print(name, '->', idx.get(name, 'NONE')[:14])
print('row0:', recs[0:24])
