raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, re
d = open(sys.argv[1], 'rb').read()
for m in re.finditer(b'[\\x20-\\x7e]{5,}', d):
    s = m.group().decode('latin1')
    print(hex(m.start()), s)
