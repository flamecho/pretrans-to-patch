raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_e504efb620'), 'rb').read()
nbits = body[0] >> 3
pos = (5 + 4 * nbits + 7) // 8 + 4
tags = []
while pos < len(body):
    cl = struct.unpack('<H', body[pos:pos + 2])[0]
    code = cl >> 6
    ln = cl & 63
    pos += 2
    if ln == 63:
        ln = struct.unpack('<I', body[pos:pos + 4])[0]
        pos += 4
    tags.append((code, pos, ln))
    pos += ln
    if code == 0:
        break
FIXED = {**{k: 0 for k in list(range(0, 15)) + list(range(16, 22)) + [23, 24, 28, 29, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 48, 49, 50, 51, 52, 53, 54, 55, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 158]}, 129: 2, 135: 1, 138: 3, 141: 1, 153: 2, 154: 1, 157: 2, 159: 2}

def walk(buf):
    i = 0
    out = []
    err = None
    n = len(buf)

    def strz(i):
        j = buf.find(b'\x00', i)
        if j < 0:
            raise ValueError(f'unterminated at {i}')
        return (buf[i:j], j + 1)
    try:
        while i < n:
            op = buf[i]
            i += 1
            if op == 0:
                break
            if op in FIXED:
                i += FIXED[op]
                continue
            if op == 150:
                blen = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2
                endp = i + blen
                if endp > n:
                    raise ValueError('push overrun')
                while i < endp:
                    t = buf[i]
                    i += 1
                    if t == 0:
                        s, i = strz(i)
                        out.append(('str', s))
                    elif t == 1:
                        i += 4
                    elif t in (2, 3):
                        pass
                    elif t == 4:
                        i += 1
                    elif t == 5:
                        i += 1
                    elif t == 6:
                        i += 8
                    elif t == 7:
                        i += 4
                    elif t == 8:
                        i += 1
                    elif t == 9:
                        i += 2
                    else:
                        raise ValueError(f'badtype {t} at {i}')
                continue
            if op == 136:
                cnt = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2
                for _ in range(cnt):
                    s, i = strz(i)
                    out.append(('cp', s))
                continue
            if op == 139 or op == 140:
                s, i = strz(i)
                out.append(('target', s))
                continue
            if op == 131:
                s, i = strz(i)
                out.append(('url', s))
                s, i = strz(i)
                out.append(('target', s))
                continue
            if op == 142:
                s, i = strz(i)
                out.append(('fn', s))
                npar = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2 + npar
                sz = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2 + sz
                continue
            if op in (143, 155):
                s, i = strz(i)
                out.append(('fn', s))
                npar = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2
                for _ in range(npar):
                    s, i = strz(i)
                    i += 1
                sz = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2 + sz
                continue
            if op == 148:
                sz = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2 + sz
                continue
            if op == 45:
                s, i = strz(i)
                out.append(('fs', s))
                continue
            err = f'unknown op {op:#x} at {i - 1}'
            break
    except Exception as e:
        err = str(e)
    return (out, err)
res = []
for idx, (code, p, ln) in enumerate(tags):
    if code in (12, 59):
        a, e = walk(body[p:p + ln])
        res.append((idx, code, ln, a, e))
ok = [r for r in res if r[3]]
print('tags', len(res), 'with strings', len(ok), 'total strings', sum((len(r[3]) for r in ok)))
print('errs', sum((1 for r in res if r[4])), [(r[0], r[4]) for r in res if r[4]][:5])
for idx, code, ln, a, e in ok[:3]:
    print(idx, ln, len(a), [x[1][:40] for x in a[:5]])
with open(_ptp_config.value('input_b26affaaf1'), 'w', encoding='utf-8') as f:
    for idx, code, ln, a, e in res:
        f.write(f'=== tag {idx} code {code} len {ln} n={len(a)} err={e}\n')
        for k, v in a:
            f.write(f'{k}\t' + v.decode('utf-8', 'replace') + '\n')
