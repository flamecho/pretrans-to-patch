raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys
exec(open('extract_h6.py').read().replace("if __name__ == '__main__':\n    main()", ''))
c = CDAR('romfs/DATA_ORG.BIN')
hashes = struct.unpack_from(f'<{c.count}I', c.d, 16)
print('count', c.count, 'base', hex(c.base))
for e in (305, 464, 37, 181, 92, 153, 157, 169, 33, 502, 274, 221, 137):
    print(f'entry {e}: hash={hashes[e]:#010x}  off={hex(c.entries[e][0])} size={c.entries[e][2]}')
print()
print('first 20 hashes:', [hex(h) for h in hashes[:20]])
