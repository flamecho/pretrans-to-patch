import _ptp_source_config_e4007157ff as _ptp_config
import re, json, sys, os
SRC = _ptp_config.value('input_bd2def852f')

def parse_members(d):
    ents = []
    seen = set()
    for m in re.finditer(b'DEMX', d):
        o = m.start()
        if o < 4:
            continue
        sz = int.from_bytes(d[o + 4:o + 8], 'little')
        off = int.from_bytes(d[o + 8:o + 12], 'little')
        if 0 < off < len(d) and d[off:off + 4] == b'DEMX' and ((off, sz) not in seen):
            seen.add((off, sz))
            ents.append((off, sz))
    ents.sort()
    return ents

def text_of(d, off, sz):
    body = d[off + 8:off + 8 + sz]
    best = None
    for m in re.finditer(b'\\x00([0-9A-F]{1,6}),', body[:3000]):
        T = int(m.group(1), 16)
        ts = m.end()
        if T == 0 or ts + T > len(body):
            continue
        if body[ts:ts + 1] in (b'.', b'\r'):
            best = (T, ts)
    if best is None:
        return None
    T, ts = best
    return body[ts:ts + T]

def main():
    d = open(SRC, 'rb').read()
    ents = parse_members(d)
    out = []
    fails = []
    for i, (off, sz) in enumerate(ents):
        t = text_of(d, off, sz)
        if t is None:
            fails.append((i, off, sz))
            continue
        out.append({'idx': i, 'off': off, 'size': sz, 'raw': t.decode('cp932', 'replace')})
    json.dump(out, open(_ptp_config.value('input_381cd785e0'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('members', len(ents), 'ok', len(out), 'fails', len(fails))
    for f in fails:
        print('FAIL', f)
if __name__ == '__main__':
    main()
