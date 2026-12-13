raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, struct
root = _ptp_config.value('input_6d38df43a6')
magics = {b'GXT\x00': 'GXT', b'PGF\x00': 'PGF', b'PGF2': 'PGF2', b'FONT': 'FONT', b'\x89PNG': 'PNG', b'\xff\xd8\xff': 'JPG', b'CRID': 'CRID', b'CRIL': 'CRIL', b'\x00\x00\x01\x00': 'ICO', b'BM': 'BMP', b'RIFF': 'RIFF', b'PK\x03\x04': 'ZIP', b'\x1f\x8b': 'GZ', b'x\x9c': 'ZLIB', b'@GF': '?GF'}
hits = []
sizes = []
for dp, dn, fn in os.walk(root):
    for f in fn:
        p = os.path.join(dp, f)
        try:
            sz = os.path.getsize(p)
        except:
            continue
        sizes.append((sz, f, p))
        if sz < 4:
            continue
        with open(p, 'rb') as o:
            head = o.read(16)
        for m, name in magics.items():
            if head.startswith(m):
                hits.append((name, f, p, sz))
                break
print('=== magic hits ===')
for h in sorted(hits, key=lambda x: x[0]):
    print(h)
print('=== top 25 biggest files ===')
for sz, f, p in sorted(sizes, reverse=True)[:25]:
    print(sz, f, p)
