raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, zlib, collections
PSARC = sys.argv[1]
cmd = sys.argv[2] if len(sys.argv) > 2 else 'names'
f = open(PSARC, 'rb')
h = f.read(32)
toc_size, ent_size, ent_cnt, blk_size, flags = struct.unpack('>IIIII', h[12:32])
f.seek(32)
toc = f.read(toc_size - 32)
ENTS = []
for i in range(ent_cnt):
    e = toc[i * ent_size:(i + 1) * ent_size]
    idx = struct.unpack('>i', e[16:20])[0]
    big = int.from_bytes(e[20:25], 'big')
    off = int.from_bytes(e[25:30], 'big')
    ENTS.append((idx, big, off))
BT_OFF = 32 + ent_cnt * ent_size

def blk(i):
    f.seek(BT_OFF + i * 2)
    return struct.unpack('>H', f.read(2))[0]

def get_entry(i, maxbytes=None):
    idx, size, off = ENTS[i]
    out = bytearray()
    nb = (size + blk_size - 1) // blk_size
    pos = off
    for k in range(nb):
        v = blk(idx + k)
        sz = blk_size if v == 0 else v
        f.seek(pos)
        raw = f.read(sz)
        pos += sz
        if len(raw) >= 2 and raw[0] == 120 and (raw[1] in (218, 156, 1)):
            out += zlib.decompress(raw)
        else:
            out += raw
        if maxbytes and len(out) >= maxbytes:
            break
    return bytes(out)
if cmd == 'names':
    d = get_entry(0)
    open(_ptp_config.value('input_f0db40b4e8'), 'wb').write(d)
    names = [n for n in d.decode('utf-8', 'replace').split('\n') if n.strip()]
    print('names', len(names), 'entries', ent_cnt)
    ext = collections.Counter((n.rsplit('.', 1)[-1].lower() if '.' in n else '(none)' for n in names))
    print(ext.most_common(30))
    print('dirs', collections.Counter((n.split('/')[0] for n in names)).most_common(20))
elif cmd == 'probe':
    a, b = (int(sys.argv[3]), int(sys.argv[4]))
    for i in range(a, b):
        d = get_entry(i, 512)
        print(i, ENTS[i][1], ''.join((chr(c) if 32 <= c < 127 else '.' for c in d[:80])))
elif cmd == 'dump':
    a, b = (int(sys.argv[3]), int(sys.argv[4]))
    prefix = sys.argv[5]
    for i in range(a, b):
        open('%s/%05d.bin' % (prefix, i), 'wb').write(get_entry(i))
