"""
检验假设: event.enc 的记录 = [op][len][text...] 之类带长度前缀的结构。
做法: 先找出所有"干净 SJIS 长串"(>=4 字, 字符都在字库支持集内),
      然后看它前面 1..4 字节是否等于它的长度(字节数或字数)。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, struct, collections, io
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import extract_final2 as E
LEAD = E.LEAD

def clean_runs(e, sup, minlen=4):
    """最大化的连续 2 字节 cp932 串"""
    runs = []
    i = 0
    n = len(e)
    while i < n - 1:
        if LEAD(e[i]) and 64 <= e[i + 1] <= 252 and (e[i + 1] != 127):
            try:
                ch = bytes([e[i], e[i + 1]]).decode('cp932')
            except Exception:
                i += 1
                continue
            if not ch or ch not in sup:
                i += 1
                continue
            j = i
            s = []
            while j < n - 1:
                if LEAD(e[j]) and 64 <= e[j + 1] <= 252 and (e[j + 1] != 127):
                    try:
                        c2 = bytes([e[j], e[j + 1]]).decode('cp932')
                    except Exception:
                        break
                    if not c2 or c2 not in sup:
                        break
                    s.append(c2)
                    j += 2
                else:
                    break
            if len(s) >= minlen:
                runs.append((i, j, ''.join(s)))
            i = j
        else:
            i += 1
    return runs
if __name__ == '__main__':
    base = sys.argv[1]
    sup = E.support_set(base)
    ents = E.entries(base)
    print('entries', len(ents), 'support', len(sup))
    stat = collections.Counter()
    tot = 0
    ex = []
    for ei, e in enumerate(ents):
        for st, en, t in clean_runs(e, sup):
            tot += 1
            nb = en - st
            nc = len(t)
            for back in (1, 2, 3, 4):
                if st - back < 0:
                    continue
                v = e[st - back]
                if back == 1:
                    if v == nb:
                        stat['pre1==nbytes'] += 1
                    if v == nc:
                        stat['pre1==nchars'] += 1
                if back == 2:
                    v16 = struct.unpack('<H', e[st - 2:st])[0]
                    if v16 == nb:
                        stat['pre2le==nbytes'] += 1
                    if v16 == nc:
                        stat['pre2le==nchars'] += 1
            for fwd in (1, 2):
                if en + fwd > len(e):
                    continue
                v = e[en]
                if fwd == 1:
                    if v == nb:
                        stat['post1==nbytes'] += 1
                    if v == nc:
                        stat['post1==nchars'] += 1
            if len(ex) < 8 and nc >= 8:
                ex.append((ei, st, en, t, e[max(0, st - 8):st].hex(), e[en:en + 8].hex()))
    print('clean runs >=4:', tot)
    for k, v in stat.most_common():
        print('  %-18s %6d  (%.1f%%)' % (k, v, 100.0 * v / tot))
    print('--- 样例 (前8B / 后8B) ---')
    for ei, st, en, t, pre, post in ex:
        print('e%-4d %s | %s' % (ei, pre, post))
        print('      ', t)
