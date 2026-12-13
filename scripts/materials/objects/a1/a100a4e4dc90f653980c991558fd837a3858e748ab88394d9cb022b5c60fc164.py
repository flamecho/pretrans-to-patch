"""Final emitter v5 for 遥かなる時空の中で Ultimate.

DATA SOURCE FIX: the previous extraction (h1_msgs.pkl) had a non-SJIS-aware main loop,
so kanji trail bytes 0x76/0x7C were mistaken for opcodes and messages were truncated
(1,331,767 bytes).  h1_msgs5.pkl recovers 1,649,310 bytes (+24%).
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import pickle, io, sys
SRC = _ptp_config.value('input_a96b8c2e6c')
OUT = _ptp_config.value('input_8ac95214f5')
NONDIALOG = {8192, 16640, 38928, 40960}
NAMEFORM = {1: '元宮', 2: 'あかね', 3: '元宮あかね', 4: '元宮あかね'}
NAME_DEFAULT = 'あかね'
MACRO = {92: '申', 94: '真', 95: '神', 98: '話', 100: '仕', 109: '確', 111: '思い出', 113: '子', 115: '行', 96: '伝', 99: '若', 112: '恥'}
REPL = {33168: '？', 33169: '！', 33170: '？'}
LOOK_NEXT = {123: {'ク': 'ボ', '当': '本', '気': '元'}, 108: {'た': '私', 'ち': 'こ', 'び': '', 'ざ': '', 'つ': '', '、': '', 'は': ''}, 105: {'泉': '永', '麟': '麒'}, 101: {'し': '申'}}
PARTNER = '【同行者】'
SLOT = '\x01'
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
DROP1 = {0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 32, 90, 91, 97, 102, 114, 120, 121, 125, 127, 128}
DROP2 = set(range(160, 256)) | {253, 254}
VAR1 = {93, 104, 106, 107, 110, 105, 101}

def is_lead(x):
    return 129 <= x <= 159 or 224 <= x <= 252

def load_vtable():
    import struct, sys as _s
    _s.path.insert(0, _ptp_config.value('input_f0cc98f789'))
    from cdarx import CDAR
    c = CDAR(_ptp_config.value('input_a45b51cf76'))
    d = c.data(1110)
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

def decode(b, partner=None):
    out = []
    m = 0
    n = len(b)
    unk = []
    while m < n:
        x = b[m]
        if x == 122:
            out.append(partner if partner else SLOT)
            m += 2 if m + 1 < n else 1
            continue
        if x == 116:
            out.append(partner if partner else SLOT)
            m += 2 if m + 1 < n else 1
            continue
        if x in LOOK_NEXT:
            if m + 1 < n:
                y = b[m + 1]
                if is_lead(y) and m + 2 < n:
                    try:
                        nxt = b[m + 1:m + 3].decode('cp932')
                    except Exception:
                        nxt = None
                    if nxt and nxt in LOOK_NEXT[x]:
                        out.append(LOOK_NEXT[x][nxt])
                        m += 1
                        continue
                else:
                    nxt = TABLE.get(y) or SPECIAL.get(y)
                    if nxt in LOOK_NEXT[x]:
                        out.append(LOOK_NEXT[x][nxt])
                        m += 1
                        continue
            m += 1
            continue
        if x in MACRO:
            out.append(MACRO[x])
            m += 1
            continue
        if x == 126:
            if m + 1 < n:
                idx = b[m + 1]
                out.append(VT[idx] if idx < len(VT) else VAR)
                m += 2
                continue
            out.append(VAR)
            m += 1
            continue
        if x == 103:
            nf = b[m + 1] if m + 1 < n else None
            if nf in NAMEFORM:
                out.append(NAMEFORM[nf])
                m += 2
                continue
            out.append(NAME_DEFAULT)
            m += 1
            continue
        if is_lead(x):
            if m + 1 < n:
                try:
                    pair = b[m:m + 2]
                    out.append(REPL.get(pair[0] << 8 | pair[1]) or pair.decode('cp932'))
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
VT = []
try:
    VT = load_vtable()
except Exception as _e:
    print('VTABLE FAILED', _e)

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
    for k in range(len(lines)):
        if SLOT in lines[k]:
            lines[k] = lines[k].replace(SLOT, PARTNER)
    with io.open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('lines', len(lines), 'chars', sum((len(x) for x in lines)))
    print('dropped table-like msgs:', dropped)
    print('unresolved codes:', sorted((('%02x' % k, v) for k, v in unkall.items())))
    print('  total unresolved occurrences:', sum(unkall.values()))
    print('  lines with 〓:', sum((1 for s in lines if VAR in s)))
if __name__ == '__main__':
    main()
