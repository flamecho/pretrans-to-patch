raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, re, sys
D = _ptp_config.value('input_e8f2639551')
d = open(D, 'rb').read()
p = 96
ents = []
while p + 20 <= len(d):
    nm = d[p:p + 4]
    ln, o = struct.unpack('<II', d[p + 4:p + 12])
    if not all((32 <= c < 127 for c in nm)):
        break
    ents.append((nm.decode(), ln, o))
    p += 20
cast = [e for e in ents if e[0] == 'tSAC']
med = [e for e in ents if e[0] == 'DEMX']

def name_of(i):
    body = d[cast[i][2]:cast[i][2] + cast[i][1]]
    m = re.search(b'\\x21(.)([\\x20-\\x7e]{3,20})', body)
    return m.group(2).decode() if m else '?'

def text_of(i):
    l, o = (med[i][1], med[i][2])
    body = d[o:o + l]
    out = []
    for m in re.finditer(b'\\x03' + b'0002' + b'[0-9A-F]{16}', body):
        q = m.end()
        if body[q:q + 1] != b'\x00':
            continue
        c = body.index(b',', q + 1)
        ln = int(body[q + 1:c], 16)
        out.append(body[c + 1:c + 1 + ln])
    return b''.join(out)
if __name__ == '__main__':
    i = int(sys.argv[1])
    t = text_of(i)
    print('member', i, name_of(i), 'bytes', len(t))
    sys.stdout.write(t.decode('cp932', errors='replace'))
