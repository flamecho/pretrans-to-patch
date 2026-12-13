"""Final emitter for 遥かなる時空の中で Ultimate text (v2)."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, io
SRC = _ptp_config.value('input_41432b59be')
VTAB = _ptp_config.value('input_9512f823b9')
OUT = _ptp_config.value('input_1c4dec7e29')
NONDIALOG = {8192, 16640, 38928, 40960}
PROTAGONIST = '元宮あかね'
VAR = '〓'
pos = {}
for hi in list(range(129, 160)) + list(range(224, 235)):
    for lo in range(64, 253):
        if lo == 127:
            continue
        try:
            ch = bytes([hi, lo]).decode('cp932')
        except Exception:
            continue
        if len(ch) != 1:
            continue
        try:
            b = ch.encode('iso2022_jp')
        except Exception:
            continue
        i = b.find(b'\x1b$B')
        if i < 0:
            continue
        body = b[i + 3:]
        r = body[0] - 32
        c = body[1] - 32
        if not (1 <= r <= 94 and 1 <= c <= 94):
            continue
        pos[(r - 1) * 94 + (c - 1)] = ch
GP = {p + 1: c for p, c in pos.items()}
OFF = {14: 270, 15: 271, 16: 272, 17: 273, 18: 274}
for c in range(19, 32):
    OFF[c] = 274
for c in range(33, 87):
    OFF[c] = 273
OFF[87] = 274
OFF[88] = 276
OFF[89] = 276
TABLE = {c: GP.get(c + o) for c, o in OFF.items()}
SPECIAL = {5: '～', 6: '、', 12: 'ー', 13: '…'}
DROP1 = {0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127}
DROP2 = set(range(160, 256)) | {253, 254}
VAR1 = {92, 93, 94, 95, 96, 98, 99, 100, 101, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 115, 116, 117, 122, 123, 128}

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def load_vtable():
    import struct, sys as _s
    _s.path.insert(0, _ptp_config.value('input_68f300e7ba'))
    from cdarx import CDAR
    c = CDAR(_ptp_config.value('input_6743a375bf'))
    d = c.data(1110)
    N = struct.unpack_from('<H', d, 0)[0]
    offs = []
    i = 2
    while i + 1 < len(d):
        v = struct.unpack_from('<H', d, i)[0]
        if offs and v <= offs[-1]:
            break
        offs.append(v)
        i += 2

    def head(seg):
        cut = seg.find(b'\n')
        if cut < 0:
            cut = len(seg)
        return decode(seg[:cut])[0]
    terms = []
    for k in range(len(offs) - 1):
        terms.append(head(d[offs[k]:offs[k + 1]]))
    terms.append(head(d[offs[-1]:].rstrip(b'\x00')))
    return terms

def decode(b):
    out = []
    m = 0
    n = len(b)
    unk = []
    while m < n:
        x = b[m]
        if x == 126:
            if m + 1 < n:
                idx = b[m + 1]
                out.append(VT[idx] if idx < len(VT) else VAR)
                m += 2
                continue
            out.append(VAR)
            m += 1
            continue
        if x == 103 and m + 1 < n and (b[m + 1] == 2):
            out.append(PROTAGONIST)
            m += 2
            continue
        if x == 103:
            out.append(VAR)
            m += 1
            continue
        if is_lead(x):
            if m + 1 < n:
                try:
                    out.append(b[m:m + 2].decode('cp932'))
                    m += 2
                    continue
                except Exception:
                    pass
            m += 1
            continue
        if x in DROP1:
            m += 1
            continue
        if x in SPECIAL:
            out.append(SPECIAL[x])
            m += 1
            continue
        if x in TABLE and TABLE[x]:
            out.append(TABLE[x])
            m += 1
            continue
        if x in VAR1:
            out.append(VAR)
            m += 1
            continue
        if x in DROP2:
            m += 1
            continue
        unk.append(x)
        out.append('▩')
        m += 1
    return (''.join(out), unk)
try:
    VT = load_vtable()
except Exception as _e:
    print('VTABLE LOAD FAILED:', _e)
    VT = []

def main():
    msgs = pickle.load(open(SRC, 'rb'))
    lines = []
    unkall = {}
    dropped = 0
    for mid, b in msgs:
        if mid in NONDIALOG:
            continue
        m = 0
        hi = 0
        while m < len(b):
            x = b[m]
            if is_lead(x):
                m += 2
                continue
            if x >= 160:
                hi += 1
            m += 1
        if hi >= 3:
            dropped += 1
            continue
        s, unk = decode(b)
        s = s.strip()
        if not s:
            continue
        for u in unk:
            unkall[u] = unkall.get(u, 0) + 1
        lines.append(s)
    with io.open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('lines', len(lines), ' chars', sum((len(x) for x in lines)))
    print('table-like msgs dropped:', dropped)
    print('unknown codes:', sorted((('%02x' % k, v) for k, v in unkall.items())))
    print('--- first 20 ---')
    for s in lines[:20]:
        print(s)
    print('--- first 20 with 〓/▩ ---')
    k = 0
    for s in lines:
        if VAR in s or '▩' in s:
            print(s)
            k += 1
            if k >= 20:
                break
    print('--- index samples (middle/end) ---')
    for i in (len(lines) // 2, len(lines) // 2 + 1, len(lines) - 5, len(lines) - 3):
        print('[%d] %s' % (i, lines[i]))
if __name__ == '__main__':
    main()
