raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
root = _ptp_config.value('input_fec6eaac24')
k1 = 'いっぱい隠してそうだけど。'.encode('cp932')
k2 = 'ちゃん。'.encode('cp932')
for f in sorted(os.listdir(root)):
    d = open(os.path.join(root, f), 'rb').read()
    i = d.find(k1)
    if i >= 0:
        j = d.find(k2, i)
        seg = d[i + len(k1):j]
        print('file', f, 'between-bytes:', len(seg))
        print('hex:', seg.hex())
        print('raw:', repr(seg.decode('cp932', errors='replace')))
        break
