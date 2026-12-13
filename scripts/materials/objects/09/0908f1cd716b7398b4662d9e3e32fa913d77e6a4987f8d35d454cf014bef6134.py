raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys
d = open(sys.argv[1], 'rb').read()
a = int(sys.argv[2], 16)
b = int(sys.argv[3], 16)

def is_lead(c):
    return 129 <= c <= 159 or 224 <= c <= 239

def is_trail(c):
    return 64 <= c <= 126 or 128 <= c <= 252
out = []
i = a
buf = []

def flush():
    if buf:
        out.append(('T', ''.join(buf)))
        buf.clear()
while i < b:
    c = d[i]
    if is_lead(c) and i + 1 < b and is_trail(d[i + 1]):
        buf.append(d[i:i + 2].decode('cp932', 'replace'))
        i += 2
    elif 32 <= c <= 126:
        buf.append(chr(c))
        i += 1
    else:
        flush()
        j = i
        while j < b and (not (is_lead(d[j]) and j + 1 < b and is_trail(d[j + 1]))) and (not 32 <= d[j] <= 126):
            j += 1
        out.append(('B', d[i:j].hex(' ')))
        i = j
flush()
for k, v in out:
    if k == 'T':
        print('TXT |', v)
    else:
        print('BIN |', v)
