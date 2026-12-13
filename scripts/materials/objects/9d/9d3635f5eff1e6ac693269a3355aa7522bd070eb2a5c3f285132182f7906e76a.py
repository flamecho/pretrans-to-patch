raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct
body = open(_ptp_config.value('input_ff9f809efd'), 'rb').read()
nbits = body[0] >> 3
pos = (5 + 4 * nbits + 7) // 8 + 4
end = len(body)
tags = []
while pos < end:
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

def parse_actions(buf, depth=0):
    i = 0
    out = []
    while i < len(buf):
        op = buf[i]
        if op == 0:
            break
        if op < 128:
            if op == 150:
                i += 1
                n = len(buf)
                while i < n and buf[i] != 0:
                    t = buf[i]
                    i += 1
                    if t == 0:
                        j = buf.index(b'\x00', i)
                        out.append(('str', buf[i:j].decode('utf-8', 'replace')))
                        i = j + 1
                    elif t == 1:
                        out.append(('f', struct.unpack('<f', buf[i:i + 4])[0]))
                        i += 4
                    elif t == 2:
                        out.append(('null', None))
                    elif t == 3:
                        out.append(('undef', None))
                    elif t == 4:
                        out.append(('reg', buf[i]))
                        i += 1
                    elif t == 5:
                        out.append(('bool', buf[i]))
                        i += 1
                    elif t == 6:
                        out.append(('dbl', struct.unpack('<d', buf[i:i + 8])[0]))
                        i += 8
                    elif t == 7:
                        out.append(('int', struct.unpack('<i', buf[i:i + 4])[0]))
                        i += 4
                    elif t == 8:
                        out.append(('c8', buf[i]))
                        i += 1
                    elif t == 9:
                        out.append(('c16', struct.unpack('<h', buf[i:i + 2])[0]))
                        i += 2
                    else:
                        out.append(('unk', t))
                        break
                continue
            elif op == 136:
                i += 1
                cnt = struct.unpack('<H', buf[i:i + 2])[0]
                i += 2
                for _ in range(cnt):
                    j = buf.index(b'\x00', i)
                    out.append(('cp', buf[i:j].decode('utf-8', 'replace')))
                    i = j + 1
                continue
            else:
                i += 1
        else:
            i += 1
    return out
allcp = []
for idx, (code, p, ln) in enumerate(tags):
    if code in (12, 59):
        a = parse_actions(body[p:p + ln])
        if a:
            allcp.append((idx, code, a))
print('doaction with strings:', len(allcp))
tot = 0
for idx, code, a in allcp[:5]:
    print('tag', idx, code, 'items', len(a), 'first:', [x[1] for x in a[:6]])
print('total strings', sum((len(a) for _, _, a in allcp)))
import json
with open(_ptp_config.value('input_fd2b21e1bc'), 'w', encoding='utf-8') as f:
    for idx, code, a in allcp:
        f.write(f'=== tag {idx} code {code} n={len(a)}\n')
        for k, v in a:
            if k in ('str', 'cp'):
                f.write(repr(v) + '\n')
print('done')
