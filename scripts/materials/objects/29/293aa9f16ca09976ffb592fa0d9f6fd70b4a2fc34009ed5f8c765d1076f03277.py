"""探查 DD6 / DDE：槽位首现顺序、cp932 序、文内同词形。只读，不改成品。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, sys, struct, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(0, os.path.join(ROOT, _ptp_config.value('input_2d5d91fff8')))
import cpk_v1
import extract as E
CPK = E.CPK
KEEP = E.KEEP

def record_text2(seg):
    """与 extract.record_text 同逻辑，但同时返回码表，供定位私有槽。"""
    if not seg or seg[0] != 65520 or 65535 not in seg:
        return ('', [], [])
    j = seg.index(65535)
    body = []
    i = j + 1
    while i < len(seg):
        x = seg[i]
        if x >= 61440 and x not in KEEP:
            break
        body.append(x)
        i += 1
    tail = seg[i:]
    s = E.decode_seq(body)
    opts = []
    if 65527 in tail and 65532 in tail:
        t = tail[tail.index(65532) + 1:]
        fields, cur = ([], [])
        for x in t:
            if x == 65535:
                fields.append(cur)
                cur = []
            else:
                cur.append(x)
        fields.append(cur)
        for fld in fields:
            while fld and fld[0] == 0:
                fld.pop(0)
            while len(fld) > 1:
                head = E.decode(fld[0]) or ''
                if len(head) == 1 and (not E.is_text_char(head) or head in '仝〆∥々'):
                    fld.pop(0)
                else:
                    break
            if fld:
                opts.append(fld)
    res = []
    for o in opts:
        s2 = E.decode_seq(o).strip()
        if not s2 or E.NOCHAR in s2 or '￣' in s2:
            continue
        kana = sum((1 for c in s2 if 'ぁ' <= c <= 'ヿ'))
        if not (s2.startswith('「') and s2.endswith('」')) and kana < 2:
            continue
        if any((not ('ぁ' <= c <= 'ヿ' or '一' <= c <= '鿿' or c in '「」『』、。…‥ー・！？\u3000〜～') for c in s2)):
            continue
        res.append((s2, [x for x in o if x in E.LV2]))
    return (s.strip(), [x for x in body if x in E.LV2], res)

def lines_with_codes():
    c = cpk_v1.CPK(CPK)
    f = open(CPK, 'rb')
    out = []
    for e in sorted(c.entries, key=lambda x: x['id']):
        if e['id'] in E.SKIP_ENTRY:
            continue
        f.seek(e['offset'])
        b = f.read(e['FileSize'])
        st = [i * 2 for i, x in enumerate(struct.unpack_from('<%dH' % (len(b) // 2), b, 0)) if x == 65520]
        for k, a in enumerate(st):
            z = st[k + 1] if k + 1 < len(st) else len(b)
            seg = list(struct.unpack_from('<%dH' % ((z - a) // 2), b, a))
            t, tc, opts = record_text2(seg)
            if t:
                out.append((t, tc))
            for o, oc in opts:
                out.append((o, oc))
    cut = [i for i, (s, _) in enumerate(out) if s.startswith('【キャスト】')]
    if cut:
        out = out[:cut[0]]
    res = []
    for s, cs in out:
        s = s.replace('[0000]', '').strip()
        if s:
            res.append((s, cs))
    return res

def cp932_ord(ch):
    try:
        return int.from_bytes(ch.encode('cp932'), 'big')
    except Exception:
        return None
if __name__ == '__main__':
    L = lines_with_codes()
    print('lines', len(L))
    first, cnt = ({}, {})
    for i, (s, cs) in enumerate(L):
        for x in cs:
            cnt[x] = cnt.get(x, 0) + 1
            first.setdefault(x, i + 1)
    print('\n=== 槽位：cp932 / 首现行 / 次数 ===')
    for k in sorted(E.LV2):
        ch = E.LV2[k]
        print('0x%04X %-3s cp932=%s first=L%-6s n=%d' % (k, ch or '?', '0x%04X' % cp932_ord(ch) if ch else '-', first.get(k, '-'), cnt.get(k, 0)))
    print('\n=== 首现顺序 ===')
    for k in sorted(E.LV2, key=lambda x: (first.get(x, 10 ** 9), x)):
        print('L%-6s 0x%04X %s' % (first.get(k, '-'), k, E.LV2[k] or '?'))
