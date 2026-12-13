"""归因: 新增的 〓 来自哪些操作数"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import importlib.util, struct, collections
spec = importlib.util.spec_from_file_location('m', _ptp_config.value('input_ec19ddbb9b'))
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)

def blocks(gap):
    """返回 gap 内每个 INS 块的 (opcode, value) 列表"""
    out = []
    pos = 0
    while True:
        k = gap.find(E.INS, pos)
        if k < 0:
            break
        p = k + len(E.INS)
        parts = []
        while p < len(gap):
            op = gap[p]
            if op == 2 and p + 5 <= len(gap):
                parts.append((2, struct.unpack_from('<I', gap, p + 1)[0]))
                p += 5
            elif op == 30 and p + 5 <= len(gap):
                parts.append((30, struct.unpack_from('<I', gap, p + 1)[0]))
                p += 5
            elif op == 7 and p + 3 <= len(gap):
                parts.append((7, struct.unpack_from('<H', gap, p + 1)[0]))
                p += 3
            elif op == 13:
                p += 1
            else:
                break
        out.append(parts)
        pos = p if p > k else k + 1
    return out
stat = collections.Counter()
unres1e = collections.Counter()
unres02 = collections.Counter()
ex1e = {}
for lab, b in E.load(_ptp_config.value('input_2de375da47')):
    recs = E.find_records(b)
    for i, (s, e, t) in enumerate(recs):
        gap = b[recs[i - 1][1]:s] if i > 0 else b[:s]
        if E.INS not in gap:
            continue
        for parts in blocks(gap):
            vals = [(op, v) for op, v in parts if op in (2, 30) and v not in E.INS_CONSTS]
            has07 = any((op == 7 for op, v in parts))
            if not vals and (not has07):
                stat['空块(旧版静默丢)'] += 1
                continue
            if len(vals) == 1 and (not has07) and (vals[0][1] in E.VAR_TEXT):
                stat['名字(02)'] += vals[0][0] == 2
                stat['名字(1e)'] += vals[0][0] == 30
                continue
            if len(vals) == 1 and (not has07) and (vals[0][1] in E.VAR_LABEL):
                stat['语义标签'] += 1
                continue
            stat['占位〓'] += 1
            for op, v in vals:
                if op == 30:
                    unres1e[v] += 1
                    ex1e.setdefault(v, (lab, t[:50]))
                else:
                    unres02[v] += 1
            if has07:
                stat['含07单独计'] += 0
print('块级统计:', dict(stat))
print()
print('== 占位块里的 1e 值 top20 ==')
for v, n in unres1e.most_common(20):
    print(f'  0x{v:08x} x{n}   例: {ex1e[v]}')
print()
print('== 占位块里的 02 值 top20 ==')
for v, n in unres02.most_common(20):
    print(f'  0x{v:08x} x{n}')
