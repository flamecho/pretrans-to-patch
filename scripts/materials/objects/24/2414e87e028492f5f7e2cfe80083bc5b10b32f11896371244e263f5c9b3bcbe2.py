raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
root = _ptp_config.value('input_ca0490acfb')
k1 = 'あらあら、お母さんだなんて。'.encode('cp932')
k2 = 'だーれの、こと、か・し・らぁ'.encode('cp932')
for f in sorted(os.listdir(root)):
    d = open(os.path.join(root, f), 'rb').read()
    i = d.find(k1)
    if i < 0:
        continue
    j = d.find(k2, i)
    if j < 0:
        print(f, 'k2 not after k1')
        continue
    print('=== file', f, 'k1@', hex(i), 'k2@', hex(j))
    h = d.rfind(b'\x08', i - 5, i)
    L = struct.unpack_from('<I', d, h + 1)[0]
    end = j + len(k2) + 4
    p = h
    while p < end:
        if d[p] == 8:
            L2 = struct.unpack_from('<I', d, p + 1)[0]
            if 0 < L2 <= 8000 and p + 5 + L2 <= len(d):
                t = d[p + 5:p + 5 + L2].decode('cp932', errors='replace')
                print(f'  STR @{p:#x} len={L2}: {t!r}')
                p += 5 + L2
                continue
        elif d[p:p + 4] == b'\x10\x00\x00\x00':
            p += 4
            continue
        p += 1
    break
