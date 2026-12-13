raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys
d = open(_ptp_config.value('input_c3a76e0581'), 'rb').read()
for w in ['クリスマスケーキ', 'ちょうどよかった']:
    k = w.encode('cp932')
    i = d.find(k)
    print('===', w, '@', hex(i) if i >= 0 else 'NOT FOUND')
    if i >= 0:
        lo = max(0, i - 160)
        hi = min(len(d), i + 80)
        print('dec:', d[lo:hi].decode('cp932', errors='replace').replace('\n', '⏎'))
t = open(_ptp_config.value('input_53ad11f366'), 'rb').read()
print()
print('=== tab_4004 size', len(t), 'records(16B):', len(t) // 16)
sys.path.insert(0, _ptp_config.value('input_756353684f'))
from haruka_extract import decode_text
s0 = 50103
for i in range(-3, 10):
    off = s0 + i * 16
    b = t[off:off + 16].split(b'\x00')[0]
    print(f'off {off} rel {i}: {decode_text(b)!r}' if b else f'off {off} rel {i}: (empty)')
k1 = '春日先輩'.encode('cp932')
i = t.find(k1)
while i >= 0:
    if i > 0 and t[i - 1] == 0:
        print(f'春日先輩 standalone @ {i} (rel to s0: {(i - s0) / 16})')
    i = t.find(k1, i + 1)
k2 = '望美'.encode('cp932')
i = t.find(k2)
n = 0
while i >= 0 and n < 12:
    if i > 0 and t[i - 1] == 0 and (t[i + len(k2)] == 0):
        rel = (i - s0) / 16
        print(f'望美 standalone @ {i} rel {rel}')
        n += 1
    i = t.find(k2, i + 1)
