"""把最终输出的每一行回溯到 entry + 字节区间, 便于 hex 取证"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, json, struct, collections, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_final2 as E

def runs_all(base, maxgap=20, minchr=3, kth=0.45):
    lm = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lm3.json'), encoding='utf-8'))
    lm_bi = dict(lm['bi'])
    kallow, _, _ = E.kana_hitrate(base, lm_bi, kth)
    sup = E.support_set(base)
    ents = E.entries(base)
    R = [E.build_tokens(E.tokenize(e, kallow)) for e in ents]
    return (ents, R, sup, kallow)

def tokruns_entry(e, kallow, sup):
    return E.build_tokens(E.tokenize(e, kallow))
if __name__ == '__main__':
    base = sys.argv[1]
    want = sys.argv[2]
    ents, R, sup, kallow = runs_all(base)
    hit = []
    for ei, runs in enumerate(R):
        for st, en, t in runs:
            if want in t:
                hit.append((ei, st, en, t))
    print('num entries', len(ents), 'hits', len(hit))
    for ei, st, en, t in hit[:10]:
        print('entry %d  [%d,%d)  len_entry=%d' % (ei, st, en, len(ents[ei])))
        print('   text:', t)
        print('   raw :', ' '.join(('%02x' % b for b in ents[ei][max(0, st - 24):min(len(ents[ei]), en + 24)])))
        print()
    if len(sys.argv) > 3:
        with io.open(sys.argv[3], 'w', encoding='utf-8') as f:
            for ei, runs in enumerate(R):
                for st, en, t in runs:
                    f.write('%d\t%d\t%d\t%s\n' % (ei, st, en, t))
        print('dumped', sys.argv[3])
