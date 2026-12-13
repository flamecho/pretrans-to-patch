raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, re
path = _ptp_config.value('input_b0d722b9eb')
head = open(path, 'rb').read(16)
unk1, count, unk2 = struct.unpack_from('<III', head, 4)
base = 16 + count * 4
et = open(path, 'rb').read(base + 12 * count)
ents = [struct.unpack_from('<III', et, base + 12 * i) for i in range(count)]
f = open(path, 'rb')

def dump(i, n=512, hexlen=256):
    o, ds, s = ents[i]
    f.seek(o)
    blob = f.read(min(n, s))
    print(f'=== entry {i} offset={o:#x} size={s} ===')
    for k in range(0, min(hexlen, len(blob)), 16):
        chunk = blob[k:k + 16]
        hexs = ' '.join((f'{b:02x}' for b in chunk))
        asc = ''.join((chr(b) if 32 <= b < 127 else '.' for b in chunk))
        print(f'{k:06x}  {hexs:<47}  {asc}')
    try:
        dec = blob.decode('cp932', 'replace')
        dec = ''.join((c if c.isprintable() else c if c == '\n' else '.' for c in dec))
        print('DEC:', dec[:300])
    except Exception as e:
        print('decode err', e)
if __name__ == '__main__':
    for a in sys.argv[1:]:
        dump(int(a))
