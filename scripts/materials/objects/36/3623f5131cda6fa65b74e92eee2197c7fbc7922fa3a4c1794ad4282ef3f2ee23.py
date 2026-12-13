raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, zlib, collections, re, sys
PATH = _ptp_config.value('input_dc7dd1505a')

def parse_cdar(fname):
    f = open(fname, 'rb')
    head = f.read(16)
    if head[:4] != b'CDAR':
        return []
    unk1, count, unk2 = struct.unpack_from('<III', head, 4)
    base = 16 + count * 4
    f.seek(base)
    et = f.read(12 * count)
    out = []
    for i in range(count):
        o, ds, s = struct.unpack_from('<III', et, 12 * i)
        if s == 0:
            continue
        f.seek(o)
        raw = f.read(s)
        if raw[:2] in (b'x\x9c', b'x\x01', b'x\xda'):
            try:
                d = zlib.decompress(raw)
            except Exception:
                d = raw
        else:
            d = raw
        out.append((i, d))
    return out
ents = parse_cdar(PATH)
print('entries', len(ents))

def textscore(b):
    try:
        t = b.decode('cp932')
    except Exception:
        return (0, 0)
    jp = sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
    return (jp, len(t))
hits = []
for idx, d in ents:
    cnt = 0
    samp = []
    for m in re.finditer(b'\\x04', d):
        i = m.start()
        if i + 3 > len(d):
            continue
        ln = struct.unpack_from('<H', d, i + 1)[0]
        if not 2 <= ln <= 3000:
            continue
        e = i + 3 + ln
        if e > len(d) or d[e - 1] != 0:
            continue
        body = d[i + 3:e - 1]
        if b'\x00' in body:
            continue
        jp, tl = textscore(body)
        if jp >= 2:
            cnt += 1
            if len(samp) < 2:
                samp.append(body.decode('cp932', 'replace'))
    if cnt:
        hits.append((cnt, idx, len(d), samp))
hits.sort(reverse=True)
print('entries with 04-u16 text records:', len(hits))
for cnt, idx, dl, samp in hits[:25]:
    print(f'ent#{idx:5d} len={dl:8d} recs={cnt:6d}  {samp}')
print('--- total records:', sum((h[0] for h in hits)))
