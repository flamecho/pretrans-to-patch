"""Extract plaintext scenario members from Director cast SCRIPT.cxt.

Each XMED('DEMX') media chunk of a text cast member is a chain of text blocks:
  03 '0002' [8 hex size] [8 hex prev-len] 00 [hex len] ',' <payload len bytes>
followed by a ~1040-byte style trailer.  Payloads are contiguous -> concatenate.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dirparse import parse
SRC = _ptp_config.value('input_5a8c1e227b')
OUTDIR = _ptp_config.value('input_e2458115d1')

def text_records(body):
    out = []
    i = body.find(b'\x030002')
    while i >= 0:
        j = i + 22
        k = body.find(b',', j)
        if k < 0:
            break
        try:
            ln = int(body[j:k], 16)
        except ValueError:
            break
        pay = body[k + 1:k + 1 + ln]
        if len(pay) != ln:
            break
        out.append(pay)
        i = body.find(b'\x030002', k + 1 + ln)
    return b''.join(out)

def main():
    d, codec, ents = parse(SRC)
    tsac = [e for e in ents if e[0] == b'tSAC']
    xmed = [e for e in ents if e[0] == b'DEMX']
    assert len(tsac) == len(xmed) == 129
    os.makedirs(OUTDIR, exist_ok=True)
    idx = []
    total = 0
    for k, (a, b) in enumerate(zip(tsac, xmed)):
        tb = d[a[2] + 8:a[2] + 8 + a[1]]
        m = re.search(b'\\x04(s[0-9]{3})', tb)
        name = m.group(1).decode() if m else 'x%03d' % k
        body = d[b[2] + 8:b[2] + 8 + b[1]]
        txt = text_records(body).replace(b'\x1a', b'')
        open('%s/%s.txt' % (OUTDIR, name), 'wb').write(txt)
        idx.append({'idx': k, 'name': name, 'len': len(txt)})
        total += len(txt)
    json.dump(idx, open(OUTDIR + '/index.json', 'w'), ensure_ascii=False, indent=1)
    print('members', len(idx), 'bytes', total)
main()
