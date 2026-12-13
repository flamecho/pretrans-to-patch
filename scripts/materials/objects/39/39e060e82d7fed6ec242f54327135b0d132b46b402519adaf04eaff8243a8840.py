"""对照: 各名字槽的实际上下文 (判断 0x329007e7 是「名」还是「姓名」)"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, collections
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_ba78e5af46'))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
SLOT = {30081338: '姓', 32112979: '名', 100270728: '愛称', 494273902: '想い出姓', 496305543: '想い出名', 705496764: '想い出愛称', 848300007: '対話中通用名'}
cnt = collections.Counter()
ex = collections.defaultdict(list)
for lab, b in E.load(_ptp_config.value('input_413c7597f5')):
    recs = E.find_records(b)
    for i, (s, e, t) in enumerate(recs):
        gap = b[recs[i - 1][1]:s] if i > 0 else b[:s]
        if E.INS not in gap:
            continue
        for v in E.parse_inserts(gap)[0]:
            pass
        pos = 0
        while True:
            k = gap.find(E.INS, pos)
            if k < 0:
                break
            p = k + len(E.INS)
            vals = []
            while p < len(gap):
                op = gap[p]
                if op in (2, 30) and p + 5 <= len(gap):
                    v = struct.unpack_from('<I', gap, p + 1)[0]
                    if v not in E.INS_CONSTS:
                        vals.append(v)
                    p += 5
                elif op == 7 and p + 3 <= len(gap):
                    vals.append(None)
                    p += 3
                elif op == 13:
                    p += 1
                else:
                    break
            if len(vals) == 1 and vals[0] in SLOT:
                key = SLOT[vals[0]]
                cnt[key] += 1
                if len(ex[key]) < 6:
                    pre = recs[i - 1][2] if i > 0 else ''
                    ex[key].append((pre.replace('\n', '/')[-28:], t.replace('\n', '/')[:40]))
            pos = p if p > k else k + 1
print('名字槽使用统计:', dict(cnt))
for k, v in ex.items():
    print(f'== {k}')
    for a, b2 in v:
        print(f'   前:{a!r}  后:{b2!r}')
