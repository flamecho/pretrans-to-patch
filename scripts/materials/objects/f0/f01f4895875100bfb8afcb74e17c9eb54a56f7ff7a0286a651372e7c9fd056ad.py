raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
EXE = _ptp_config.value('input_e5c9ef07d0')
d = open(EXE, 'rb').read()
PRO = [b'U\x8b\xec', b'U\x89\xe5', b'\x83\xec', b'SVW', b'\xe8', b'\xc3']
regions = {'text': d[4096:4096 + 524288], 'data9': d[2158592:2158592 + 524288], 'rsrc': d[802816:802816 + 262144]}
for rn, blob in regions.items():
    print(f'### {rn}')
    for p in PRO[:3] + [b'\xc3']:
        print(f'   raw {p.hex()}: {blob.count(p)}')
    best = []
    for k in range(1, 256):
        x = bytes((b ^ k for b in blob))
        c = x.count(b'U\x8b\xec')
        best.append((c, k, 'xor'))
        a = bytes((b + k & 255 for b in blob))
        best.append((a.count(b'U\x8b\xec'), k, 'add'))
        s = bytes((b - k & 255 for b in blob))
        best.append((s.count(b'U\x8b\xec'), k, 'sub'))
    best.sort(reverse=True)
    print('   best prologue after transform:', best[:5])
print('done')
