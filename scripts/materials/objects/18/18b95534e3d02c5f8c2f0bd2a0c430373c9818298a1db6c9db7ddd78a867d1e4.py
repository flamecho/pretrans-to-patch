raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
root = _ptp_config.value('input_ff10e15ac3')
k1 = 'いっぱい隠してそうだけど。'.encode('cp932')
k2 = 'ちゃん。'.encode('cp932')
for f in sorted(os.listdir(root)):
    d = open(os.path.join(root, f), 'rb').read()
    i = d.find(k1)
    if i >= 0:
        j = d.find(k2, i)
        lo = max(0, i - 20)
        hi = min(len(d), j + len(k2) + 10)
        p = lo
        print('=== file', f)
        while p < hi:
            if d[p] == 8:
                L = struct.unpack_from('<I', d, p + 1)[0]
                t = d[p + 5:p + 5 + L].decode('cp932', errors='replace')
                print(f'  STR {t!r}')
                p += 5 + L
            elif d[p:p + 4] == b'\x10\x00\x00\x00':
                p += 4
            else:
                p += 1
        break
