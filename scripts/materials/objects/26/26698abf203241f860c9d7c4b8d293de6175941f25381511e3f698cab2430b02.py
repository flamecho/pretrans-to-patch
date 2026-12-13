raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
root = _ptp_config.value('input_71e9cb729d')
k1 = 'いっぱい隠してそうだけど。'.encode('cp932')
k2 = 'ちゃん。'.encode('cp932')
for f in sorted(os.listdir(root)):
    d = open(os.path.join(root, f), 'rb').read()
    i = d.find(k1)
    if i >= 0:
        h = d.rfind(b'\x08', i - 5, i)
        L = struct.unpack_from('<I', d, h + 1)[0]
        print('rec header at', hex(h), 'len', L, 'text:', repr(d[h + 5:h + 5 + L].decode('cp932', errors='replace')))
        end = h + 5 + L
        j = d.find(k2, i)
        seg = d[end:j + len(k2)]
        print('between+chan hex:', seg.hex())
        print('between+chan raw:', repr(seg.decode('cp932', errors='replace')))
        break
