raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, sys, os
sys.path.insert(0, _ptp_config.value('input_0d336d7bec'))
from malie_dec import read_decrypt
KEY = 11
GAME = _ptp_config.value('input_99c09a8376')
data = open(GAME, 'rb').read()
print('size', len(data))
hdr = read_decrypt(data, KEY, 0, 16)
sig, e1count, e2count, unk = struct.unpack_from('<4sIII', hdr, 0)
print('sig', sig, 'entry1', e1count, 'entry2', e2count, 'unk', unk)
assert sig == b'LIBP'
base = 0
base += 16
e1raw = read_decrypt(data, KEY, base, e1count * 32)
base += e1count * 32
e2raw = read_decrypt(data, KEY, base, e2count * 4)
base += e2count * 4
base = base + 1023 & ~1023
print('data base_offset', base)
E1 = []
for i in range(e1count):
    nm = e1raw[i * 32:i * 32 + 20]
    flags, offidx, length = struct.unpack_from('<III', e1raw, i * 32 + 20)
    name = nm.split(b'\x00')[0].decode('cp932', 'replace')
    E1.append((name, flags, offidx, length))
E2 = list(struct.unpack_from('<%dI' % e2count, e2raw, 0))
FILE_FLAG = 65536
results = []

def walk(prefix, start, count, depth=0):
    for i in range(count):
        name, flags, offidx, length = E1[start + i]
        full = prefix + '/' + name if prefix else name
        if flags & FILE_FLAG:
            off = base + E2[offidx] * 1024
            results.append((full, off, length))
        else:
            walk(full, offidx, length, depth + 1)
name0, flags0, offidx0, len0 = E1[0]
print('entry0:', name0, hex(flags0), offidx0, len0)
walk('', 0, 1)
results.sort(key=lambda r: r[0])
print('total files:', len(results))
tot = sum((r[2] for r in results))
print('total size:', tot)
exts = {}
for f, o, l in results:
    e = os.path.splitext(f)[1].lower()
    exts[e] = exts.get(e, 0) + 1
print('exts:', sorted(exts.items(), key=lambda x: -x[1]))
with open(_ptp_config.value('input_794578c8a4'), 'w', encoding='utf-8') as fo:
    for f, o, l in results:
        fo.write(f'{l:>10}  {o:>10}  {f}\n')
print('wrote game_list.txt')
for f, o, l in results[:60]:
    print(f'{l:>9}  {f}')
