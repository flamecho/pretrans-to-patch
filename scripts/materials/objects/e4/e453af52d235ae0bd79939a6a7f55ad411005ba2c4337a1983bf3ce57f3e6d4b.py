raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct
d = open('story/SCRIPT/104.DAT', 'rb').read()
u = lambda o: struct.unpack_from('<I', d, o)[0]
for tgt in (579848, 579792, 578616):
    hits = []
    b = struct.pack('<I', tgt)
    i = d.find(b)
    while i >= 0 and len(hits) < 8:
        hits.append(hex(i))
        i = d.find(b, i + 1)
    print(hex(tgt), [h for h in hits])
