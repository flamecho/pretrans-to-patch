"""STCM2L 结构统计：点击段、文本 op、名札、选项、多 0x4BC 段。"""
import sys, glob, os, collections
import trace as T
WAIT = 1211
TEXT, NAME, OPT, TITLE = (1210, 1212, 1231, 1216)

def clicks(recs):
    cur, out = ([], [])
    for op, ss, params in [(r[1], r[3], r[2]) for r in recs]:
        if op == WAIT:
            out.append(cur)
            cur = []
        else:
            cur.append((op, ss, params))
    if cur:
        out.append(cur)
    return out

def main():
    dirs = sys.argv[1:] or ['cpk/d00/script']
    stat = collections.Counter()
    seq = collections.Counter()
    multi = []
    for d in dirs:
        files = sorted(glob.glob(os.path.join(d, '*')), key=lambda p: int(os.path.basename(p)))
        for f in files:
            recs = T.walk(f)
            if not recs:
                continue
            for ck in clicks(recs):
                ops = [op for op, ss, p in ck]
                stat['clicks'] += 1
                nt = sum((1 for op in ops if op == TEXT))
                nn = sum((1 for op in ops if op == NAME))
                stat['texts'] += nt
                stat['with_name'] += 1 if nn else 0
                stat['multi_name'] += 1 if nn > 1 else 0
                stat['no_text'] += 1 if nt == 0 else 0
                if nn > 1:
                    multi.append((f, ck))
                seq[nt] += 1
    print(dict(stat))
    print('texts per click:', dict(sorted(seq.items())))
    print('multi-name clicks:', len(multi))
    for f, ck in multi[:4]:
        print('---', f)
        for op, ss, p in ck:
            print('   ', hex(op), [s for a, s in ss])
if __name__ == '__main__':
    main()
