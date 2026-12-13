"""反向核查: 找出含日文正文但完全未出现在成品中的条目"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, re, sys, collections
spec = importlib.util.spec_from_file_location('g', _ptp_config.value('input_1f2629d2a3'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)
OUT = _ptp_config.value('input_798fa52bcf')
BL = open(OUT, encoding='utf-8-sig').read()
BL2 = BL.replace('\n', '\x00')
_CTRL_OK = {9, 10, 27}

def decode_rec(body):
    out = []
    i, n = (0, len(body))
    while i < n:
        c = body[i]
        if c == 27:
            i += 2
            continue
        if c < 32:
            out.append(chr(c))
            i += 1
            continue
        if 129 <= c <= 159 or 224 <= c <= 252:
            out.append(body[i:i + 2].decode('cp932', errors='replace'))
            i += 2
        else:
            out.append(chr(c))
            i += 1
    return ''.join(out)

def recs(d):
    i, n = (0, len(d))
    while True:
        i = d.find(b'\x04', i)
        if i < 0 or i >= n - 3:
            break
        ln = struct.unpack_from('<H', d, i + 1)[0]
        if 2 <= ln <= 4000 and i + 3 + ln <= n and (d[i + 3 + ln - 1] == 0):
            body = d[i + 3:i + 3 + ln - 1]
            if b'\x00' not in body and all((x >= 32 or x in _CTRL_OK for x in body)):
                yield body
            i = i + 3 + ln
            continue
        i += 1

def jp(t):
    return sum((1 for c in t if '\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿'))
missing = []
for lab, d in g.gen(open(g.PATH, 'rb').read(), 'root'):
    jp_total = 0
    gone = []
    for body in recs(d):
        t = decode_rec(body)
        j = jp(t)
        if j >= 6:
            jp_total += j
            t2 = re.sub('[\\u3000]*\\n[\\u3000]*', '', t).replace('\t', '').replace('\n', '')
            if t2 and t2 not in BL2:
                gone.append(t2[:70])
    if jp_total >= 60 and gone:
        missing.append((jp_total, lab, len(gone), gone[:3]))
missing.sort(reverse=True)
print('未进成品的条目(按日文字数):', len(missing))
for tot, lab, n, ex in missing[:25]:
    print(f'  {lab:22s} jp={tot:6d} missing_recs={n}')
    for e in ex:
        print('       ', e)
