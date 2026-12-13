"""维新人名/私有槽探针：严格切正文（遇参数码即停）"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, re, collections
sys.path.insert(0, 'tools')
sys.path.insert(0, _ptp_config.value('input_84165d2068'))
import cpk_v1
import extract as B
CPK = _ptp_config.value('input_b93e603e45')
KEEP = {65534, 65510, 65511, 65357, 65356}
kana = re.compile('[\\u3041-\\u309f\\u30a1-\\u30ff]')

def bodies():
    c = cpk_v1.CPK(CPK)
    f = open(CPK, 'rb')
    for e in sorted(c.entries, key=lambda x: x['id']):
        f.seek(e['offset'])
        b = f.read(e['FileSize'])
        n = len(b) // 2
        v = struct.unpack_from('<%dH' % n, b, 0)
        st = [i for i, x in enumerate(v) if x == 65520]
        for ri, a in enumerate(st):
            end = st[ri + 1] if ri + 1 < len(st) else n
            seg = list(v[a:end])
            if 65535 not in seg:
                continue
            j = seg.index(65535)
            body = []
            i = j + 1
            while i < len(seg):
                x = seg[i]
                if x >= 61440 and x not in KEEP:
                    break
                body.append(x)
                i += 1
            yield (e['id'], ri, seg[:j], body)
if __name__ == '__main__':
    tot = 0
    lv = collections.Counter()
    ctx = {}
    for eid, ri, name, body in bodies():
        chs = []
        for x in body:
            if x >= 61440:
                chs.append('')
                continue
            chs.append(B.decode(x) or '')
        s = ''.join(chs)
        if len(kana.findall(s)) < 6:
            continue
        tot += 1
        for idx, x in enumerate(body):
            if x >= 3572 and x < 61440:
                lv[x] += 1
                ctx.setdefault(x, s[max(0, idx - 14):idx + 14])
    print('records with kana:', tot, 'LV2 distinct', len(lv), 'occurrences', sum(lv.values()))
    for k, v in lv.most_common():
        print(hex(k), v, repr(ctx[k]))
