import struct, re, sys
JP = re.compile(b'(?:[\\x81-\\x9f\\xe0-\\xfc][\\x40-\\x7e\\x80-\\xfc])+')

def read_entry(path, off, size):
    with open(path, 'rb') as f:
        f.seek(off)
        return f.read(size)

def decode(data, limit):
    """brute force parameters; returns list of (desc, out)"""
    res = []
    for flag_msb in (0, 1):
        for lit_is_1 in (0, 1):
            for split in range(6, 14):
                for minlen in (1, 2, 3):
                    lenbits = 16 - split - minlen
                    if lenbits <= 0 or lenbits > 8:
                        continue
                    out = bytearray()
                    i = 0
                    n = len(data)
                    bad = False
                    while i < n:
                        flag = data[i]
                        i += 1
                        bits = [flag >> 7 - k & 1 for k in range(8)] if flag_msb else [flag >> k & 1 for k in range(8)]
                        for bit in bits:
                            if i >= n:
                                break
                            islit = bit == 1 if lit_is_1 else bit == 0
                            if islit:
                                out.append(data[i])
                                i += 1
                            else:
                                if i + 1 >= n:
                                    bad = True
                                    break
                                v = data[i] << 8 | data[i + 1]
                                i += 2
                                ln = (v >> split) + minlen
                                off = v & (1 << split) - 1
                                if off == 0:
                                    bad = True
                                    break
                                st = len(out) - off
                                if st < 0:
                                    bad = True
                                    break
                                for k in range(ln):
                                    out.append(out[st + k])
                            if len(out) > limit * 2:
                                bad = True
                                break
                        if bad:
                            break
                    res.append(('msb=%d lit1=%d off=%d min=%d' % (flag_msb, lit_is_1, split, minlen), bytes(out), bad))
    return res

def score(out):
    r = sum((m.end() - m.start() for m in JP.finditer(out) if m.end() - m.start() >= 6))
    return r / max(1, len(out))
if __name__ == '__main__':
    path, off, size, target = (sys.argv[1], int(sys.argv[2], 0), int(sys.argv[3], 0), int(sys.argv[4], 0))
    data = read_entry(path, off, size)
    print('compressed %d bytes, target output %d' % (len(data), target))
    best = []
    for desc, out, bad in decode(data, target if target else 400000):
        if target and (not bad) and (len(out) == target):
            print('  EXACT MATCH', desc, 'jp=%.2f' % score(out))
        best.append((score(out), len(out), desc, bad))
    best.sort(reverse=True)
    for s, L, d, bad in best[:8]:
        print('  score=%.3f outlen=%d bad=%s  %s' % (s, L, bad, d))
