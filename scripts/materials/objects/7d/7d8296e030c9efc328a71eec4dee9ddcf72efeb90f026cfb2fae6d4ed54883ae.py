# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import struct, zlib, re, sys
SRC = __import__('os').environ.get('PRETRANS_PATH_8ED26076C6E2', 'input/scenario.swf')
OUT = __import__('os').environ.get('PRETRANS_PATH_4CE389B5412F', 'input/[PC-JP]といろ小町 〜紅に染まるそのときまで〜.txt')
PLACEHOLDER = '＄＄＄'
KANJI = re.compile('[ぁ-んァ-ヶ一-龯]')
SPLIT_MONOLOGUES = {('自分で……', '須賀さんに……', '出前……誰にお願いしようか？')}
NAME_OVERRIDE = {'かすみ', '貝洋建設白井'}

def decompress(path):
    data = open(path, 'rb').read()
    sig = data[:3]
    if sig == b'FWS':
        return data[8:]
    if sig == b'CWS':
        return zlib.decompress(data[8:])
    if sig == b'ZWS':
        return lzma.decompress(data[8:])
    return None

def parse_header(d):
    p = 0
    nbits = d[p] >> 3
    p += (nbits * 4 + 5 + 7) // 8
    p += 4
    return p

def tags(d):
    p = parse_header(d)
    n = len(d)
    while p + 2 <= n:
        hdr = struct.unpack_from('<H', d, p)[0]
        typ = hdr >> 6
        ln = hdr & 63
        p += 2
        if ln == 63:
            ln = struct.unpack_from('<I', d, p)[0]
            p += 4
        if p + ln > n:
            break
        yield (typ, d[p:p + ln])
        p += ln

def constpool(operand):
    out = []
    if len(operand) < 2:
        return out
    cnt = struct.unpack_from('<H', operand, 0)[0]
    j = 2
    k = 0
    while k < cnt and j < len(operand):
        e = operand.find(b'\x00', j)
        if e < 0:
            s = operand[j:]
            j = len(operand)
        else:
            s = operand[j:e]
            j = e + 1
        try:
            out.append(s.decode('utf-8'))
        except:
            out.append(None)
        k += 1
    return out

def inline_strings(seg):
    """raw NUL-terminated UTF-8 jp strings inside a push operand (catches custom-format inline strings)"""
    out = []
    for part in seg.split(b'\x00'):
        if len(part) < 2:
            continue
        try:
            s = part.decode('utf-8')
        except:
            continue
        if KANJI.search(s):
            out.append(s)
    return out

def pool_ref_strings(seg, pool):
    """resolve ty=8/ty=9 constant-pool references"""
    out = []
    i = 0
    m = len(seg)
    while i < m:
        ty = seg[i]
        i += 1
        if ty == 8:
            if i < m:
                idx = seg[i]
                i += 1
                if 0 <= idx < len(pool) and pool[idx]:
                    out.append(pool[idx])
        elif ty == 9:
            if i + 2 <= m:
                idx = struct.unpack_from('<H', seg, i)[0]
                i += 2
                if 0 <= idx < len(pool) and pool[idx]:
                    out.append(pool[idx])
        elif ty == 0:
            e = seg.find(b'\x00', i)
            i = e + 1 if e >= 0 else m
        elif ty == 1:
            i += 4
        elif ty == 6:
            i += 8
        elif ty in (4, 5, 7):
            i += 1
        elif ty in (2, 3):
            pass
        else:
            break
    return out

def is_text(s):
    if s is None:
        return None
    if PLACEHOLDER in s:
        return s
    if KANJI.search(s):
        return s
    return None

def clean(s):
    return re.sub('[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]', '', s).replace('\r', '').replace('\n', '')

def main():
    d = decompress(SRC)
    push_ops = []
    for t, b in tags(d):
        if t in (12, 59):
            pool = []
            i = 0
            n = len(b)
            while i < n:
                op = b[i]
                i += 1
                if op & 128:
                    if i + 2 > n:
                        break
                    l = struct.unpack_from('<H', b, i)[0]
                    i += 2
                    operand = b[i:i + l]
                    i += l
                else:
                    operand = b''
                if op == 136:
                    pool = constpool(operand)
                elif op == 150:
                    strs = inline_strings(operand) + pool_ref_strings(operand, pool)
                    seen = set()
                    uniq = []
                    for s in strs:
                        if s not in seen:
                            seen.add(s)
                            uniq.append(s)
                    push_ops.append(uniq)
    name_set = set(NAME_OVERRIDE)
    for strs in push_ops:
        jp = [t for t in (is_text(s) for s in strs) if t]
        if len(jp) == 2:
            name_set.add(clean(jp[1]))
    lines = []
    n_choice = n_mono = n_namedrop = 0
    for strs in push_ops:
        jp = [t for t in (is_text(s) for s in strs) if t]
        if not jp:
            continue
        if len(jp) == 1:
            c = clean(jp[0])
            if c in name_set:
                n_namedrop += 1
                continue
            lines.append(c)
        elif len(jp) == 2:
            dialogue, name = (jp[0], jp[1])
            lines.append('【' + clean(name) + '】「' + clean(dialogue) + '」')
        else:
            key = tuple(jp)
            if key in SPLIT_MONOLOGUES:
                n_mono += 1
                for s in jp:
                    lines.append(clean(s))
                lines.append(clean(''.join(jp)))
            else:
                n_choice += 1
                for s in jp:
                    lines.append(clean(s))
    cleaned = lines
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('\ufeff')
        f.write('\n'.join(cleaned))
        f.write('\n')
    print(f'push-ops total: {len(push_ops)}')
    print(f'output lines: {len(cleaned)}  | choice-ops: {n_choice} | mono-ops: {n_mono} | bare-name dropped: {n_namedrop}')
if __name__ == '__main__':
    main()
