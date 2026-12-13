raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, struct
p = sys.argv[1]
f = open(p, 'rb')
h = f.read(32)
toc_size, ent_size, ent_cnt, blk_size, flags = struct.unpack('>IIIII', h[12:32])
f.seek(32)
toc = f.read(toc_size - 32)
ents = []
total_blocks = 0
for i in range(ent_cnt):
    e = toc[i * ent_size:(i + 1) * ent_size]
    idx = struct.unpack('>i', e[16:20])[0]
    big = int.from_bytes(e[20:25], 'big')
    off = int.from_bytes(e[25:30], 'big')
    nb = (big + blk_size - 1) // blk_size
    total_blocks += nb
    ents.append((idx, big, off, nb))
bt = 2 * total_blocks
names_off = ent_cnt * ent_size + bt
print('blocks', total_blocks, 'bt bytes', bt, 'names_off(in toc)', names_off, 'toc-32', toc_size - 32)
blob = toc[names_off:]
print('names blob first 16', blob[:16].hex())
names = [x.decode('utf-8', 'replace') for x in blob.split(b'\x00')]
names = [n for n in names if n]
print('names', len(names))
for n in names[:10]:
    print('  ', n)
import collections
exts = collections.Counter((n.rsplit('.', 1)[-1].lower() if '.' in n else '(none)' for n in names))
print(exts.most_common(25))
