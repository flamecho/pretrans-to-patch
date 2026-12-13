raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, collections, re, sys
sys.path.insert(0, 'tools')
import pcube_extract as P
diff = []
tot_seg = collections.Counter()
for f in sorted(glob.glob(_ptp_config.value('input_8417272b6b'))):
    d, ins = P.load(f)
    segs = []
    cur = []

    def end_seg():
        if cur:
            t = P.clean(''.join(cur))
            if t.strip():
                segs.append(t)
            del cur[:]
    for p, ic, op, np_, ln in ins:
        if op in P.TEXT_OPS:
            s = P.rec(d, p, 0, ln)
            if s:
                cur.append(s)
        elif op == P.GOTO_OP:
            end_seg()
        elif op == P.WAIT_OP:
            end_seg()
            tot_seg[len(segs)] += 1
            if len(segs) > 1:
                uniq = []
                for s in segs:
                    if s not in uniq:
                        uniq.append(s)
                if len(uniq) > 1:
                    diff.append((f, uniq))
            segs = []
    end_seg()
print('click seg-count', tot_seg.most_common(6))
print('genuine multi-variant clicks', len(diff))
for f, u in diff[:10]:
    print(f.split('\\')[-1], [x[:45] for x in u])
