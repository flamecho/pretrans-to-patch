raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re
sys.path.insert(0, _ptp_config.value('input_b0f214b930'))
from haruka_extract import decode_text
d = open(_ptp_config.value('input_59efa571b9'), 'rb').read()
k = 'クリスマスは、どうしようか'.encode('cp932')
i = d.find(k)
lo = max(0, i - 100)
hi = min(len(d), i + 60)
print('クリスマス ctx hex:', d[lo:hi].hex())
print('dec:', decode_text(d[lo:hi]))
print()
k2 = 'この場は任せた'.encode('cp932')
j = d.find(k2)
lo = max(0, j - 100)
hi = min(len(d), j + 40)
print('任せた ctx hex:', d[lo:hi].hex())
print('dec:', decode_text(d[lo:hi]))
print()
s = open(_ptp_config.value('input_5823d156c2'), encoding='utf-8-sig').read()
lines = s.splitlines()
w = [l for l in lines if re.search('望美[、はをが]望美', l)]
for l in w[:6]:
    print('weird:', repr(l[:70]))
