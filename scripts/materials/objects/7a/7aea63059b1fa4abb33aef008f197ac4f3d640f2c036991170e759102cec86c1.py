"""分析：相邻消息对的「称呼归一化相似度」分布，用于安全地识别 A/B 变体对。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, glob, os, re, difflib
sys.path.insert(0, 'tools')
import stcm2l_extract as E
files = sorted(glob.glob('_sw/out/STORY_01/SCRIPT/*.DAT')) + sorted(glob.glob('_sw/out/STORY_02/SCRIPT/*.DAT'))
labels = E.collect_labels(files)
APPELL = re.compile('(?:王女殿下|姫さま|ユーリア|王女|ユーリ|#Name\\[1\\]|#Name\\[2\\]|お前|彼女|あの人|そっち)(?:さま|様|さん|ちゃん|殿下)?')

def norm(s):
    s = APPELL.sub('\x01', s)
    s = re.sub('[\\s\\u3000]', '', s)
    return s

def messages(path):
    """返回 [(node, text)]：按 is_new / open 切消息（镜像 build_lines 的主要边界）。"""
    toks = E.tokenize(path, labels)
    ms = []
    cur = None
    for kind, s, is_new in toks:
        if kind == 'open':
            if cur:
                ms.append(cur)
                cur = None
            continue
        if kind == 'name':
            continue
        if is_new and cur:
            ms.append(cur)
            cur = None
        if cur is None:
            cur = [None, s]
        else:
            cur[1] += s
    if cur:
        ms.append(cur)
    return ms

def node_of(path, text_first):
    """查该消息首片段对应的 node（用 scan_strings 反查）。"""
    for o, L, s, node, msgstart, delta, ch in E.scan_strings(path):
        if s == text_first:
            return node
    return None
hist = {}
rows = []
for fn in files:
    recs = E.scan_strings(fn)
    toks = E.tokenize(fn, labels)
    idx = 0
    cur_node = None
    cur_text = None
    ms = []
    for kind, s, is_new in toks:
        if kind == 'open':
            if cur_text:
                ms.append((cur_node, cur_text))
                cur_text = None
                cur_node = None
            continue
        if kind == 'name':
            continue
        if is_new and cur_text:
            ms.append((cur_node, cur_text))
            cur_text = None
            cur_node = None
        if cur_text is None:
            n = None
            for r in recs:
                if r[2] == s:
                    n = r[3]
                    break
            cur_node = n
            cur_text = s
        else:
            cur_text += s
    if cur_text:
        ms.append((cur_node, cur_text))
    for (n1, t1), (n2, t2) in zip(ms, ms[1:]):
        consec = n1 is not None and n2 is not None and (n2 == n1 + 1 or n2 == 0)
        r = difflib.SequenceMatcher(None, norm(t1), norm(t2)).ratio()
        key = round(r * 10) / 10
        hist[key] = hist.get(key, 0) + 1
        if consec and r >= 0.6:
            rows.append((os.path.basename(fn), n1, n2, r, t1[:40], t2[:40]))
print('=== 归一化相似度直方图（全部相邻消息对）===')
for k in sorted(hist):
    print('   %.1f : %d' % (k, hist[k]))
rows.sort(key=lambda x: x[3])
print()
print('=== 连续node 且 相似度>=0.6 的对：共 %d ===' % len(rows))
print('--- 相似度最低的 25 条（人工检查是否误判）---')
for x in rows[:25]:
    print('  %.3f %-9s %-7s|%-7s\n        A: %s\n        B: %s' % (x[3], x[0], x[1], x[2], x[4], x[5]))
