"""定位 BELIEVER! 正文里的主角名载体（一次性探查，限量输出）。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, collections
H = open(_ptp_config.value('input_781700f767'), 'rb').read()
magic, ver, count, u1, u2, nameoff, dataoff = struct.unpack_from('<5I12x2I8x', H, 0)
names, o = ([], nameoff)
for k in range(count):
    e = H.find(b'\x00', o)
    names.append(H[o:e].decode('latin1'))
    o = e + 1
ents = [(names[k],) + struct.unpack_from('<3I4x', H, 48 + k * 16) for k in range(count)]
ioff = ents[0][2]
end0 = min((x[2] for x in ents if x[2] > ioff))
reg = H[ioff:end0][68:]
cs, i = ([], 0)
while i < len(reg):
    b = reg[i]
    l = 4 if b >= 240 else 3 if b >= 224 else 2 if b >= 192 else 0 if b == 0 else 1
    if l == 0:
        j = i
        while j < len(reg) and reg[j] == 0:
            j += 1
        i = j
        continue
    try:
        cs.append(reg[i:i + l].decode('utf-8'))
    except Exception:
        cs.append(None)
    i += l + (3 - l % 3) % 3
print(f'charset entries={len(cs)}  HESL entries={len(ents)}')
IDX = {}
for k, c in enumerate(cs):
    if c:
        IDX.setdefault(c, k)

def dec(seg, mark=True):
    out = ''
    for k in range(0, len(seg) - 1, 2):
        c = seg[k] | seg[k + 1] << 8
        if c == 0:
            continue
        if c < 128:
            out += chr(c) if 32 <= c < 127 else f'⟦{c:02x}⟧' if mark else ''
        elif c in (44, 32768):
            out += '/' if mark else ''
        elif 32768 <= c < 36864:
            idx = c - 32768 - 6
            out += cs[idx] if 0 <= idx < len(cs) and cs[idx] else f'⟨{c:04x}⟩'
        else:
            out += f'⟦{c:04x}⟧' if mark else ''
    return out

def s_end(sub, s):
    k = s
    while k + 1 < len(sub) and sub[k] | sub[k + 1] << 8 != 0:
        k += 2
    return k
NAMES, TXT, codes = ([], [], collections.Counter())
offs = sorted((x[2] for x in ents))
for nm, chk, ioff, dsz in ents:
    if nm.endswith('.csb'):
        continue
    nxt = [x for x in offs if x > ioff]
    end = nxt[0] if nxt else len(H)
    sub = H[ioff:end]
    q = 64
    while q + 8 <= len(sub) - 4:
        if sub[q:q + 4] == b'\x1a\x00\x00\x80':
            s = q + 8
            e = s_end(sub, s)
            if 0 < e - s < 400:
                NAMES.append((nm, dec(sub[s:e])))
            q = e + 2
            continue
        if sub[q:q + 4] == b'\x1b\x00\x00\x80':
            if sub[q + 8] | sub[q + 9] << 8 >= 32768:
                s = q + 8
            elif struct.unpack_from('<I', sub, q + 4)[0] == 0:
                s = q + 12
            else:
                q += 8
                continue
            e = s_end(sub, s)
            seg = sub[s:e]
            for k in range(0, len(seg) - 1, 2):
                c = seg[k] | seg[k + 1] << 8
                if c and (c < 32 or c == 35 or c in (65532, 65535) or (33 <= c <= 36) or (c == 29)):
                    codes[c] += 1
            TXT.append((nm, seg))
            q = e + 2
            continue
        q += 2
print(f'\n== NAME(op 0x1a) 串：共 {len(NAMES)} 个 ==')
cnt = collections.Counter((n for _, n in NAMES))
print(f'去重 {len(cnt)} 种')
for n, c in cnt.most_common(25):
    print(f'  {c:>4}× {n}')
print(f'\n== TEXT 串内「被丢弃码」统计（共 {len(TXT)} 串） ==')
for c, n in codes.most_common(20):
    print(f'  ⟦{c:04x}⟧ {n}')
