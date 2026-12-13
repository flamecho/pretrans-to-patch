raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
from dirparse import parse
d, codec, ents = parse(sys.argv[1])
for i, e in enumerate(ents):
    if e[0] in (b'tSAC', b'DEMX', b'*SAC', b'FCRD', b'SREV', b'fniC'):
        print(i, e[0].decode('latin1'), e[1], hex(e[2]))
