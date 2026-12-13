"""追踪输出中「相邻重复行 / 称呼变体行」的来源：
   是否为连续 node（N, N+1）互斥变体对。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, glob, os
sys.path.insert(0, 'tools')
import stcm2l_extract as E
files = sorted(glob.glob('_sw/out/STORY_01/SCRIPT/*.DAT')) + sorted(glob.glob('_sw/out/STORY_02/SCRIPT/*.DAT'))
labels = E.collect_labels(files)

def tok_traced(path):
    """token + 源 offset/node（复刻 tokenize 的判定顺序）。"""
    toks = []
    in_tut = False
    for o, L, s, node, msgstart, delta, is_choice in E.scan_strings(path):
        if E.RE_TUTORIAL.match(s):
            in_tut = True
            toks.append(('open', None, None, o, None))
            continue
        if is_choice:
            if E.RE_TEXTY.search(s) and (not E.is_noise(s)):
                toks.append(('text', s, True, o, node))
                toks.append(('open', None, None, o, None))
            continue
        if in_tut:
            if E.RE_TUTORIAL_END.search(s):
                in_tut = False
            if E.RE_TEXTY.search(s) and (not E.is_noise(s)) and (not (E.looks_like_name(s) and s in labels)):
                is_new = node is not None or msgstart or (delta is not None and delta >= 4)
                toks.append(('text', s, is_new, o, node))
            continue
        if E.RE_BOUNDARY_RES.match(s) or E.RE_TACHIE.match(s) or s in E.MSG_MARKERS:
            toks.append(('open', None, None, o, None))
            continue
        if 'sss' in s or E.RE_PLACEHOLDER.fullmatch(s):
            continue
        if not E.RE_TEXTY.search(s) or E.is_noise(s):
            continue
        if E.looks_like_name(s) and (not E.is_dialog(s)):
            if s in labels:
                toks.append(('name', s, None, o, None))
                continue
        is_new = node is not None or msgstart or (delta is not None and delta >= 4)
        toks.append(('text', s, is_new, o, node))
    return toks

def build_traced(toks):
    lines = []
    srcs = []
    first = [None]
    buf = []

    def flush():
        if buf:
            lines.append(''.join(buf))
            srcs.append(first[0])
            buf.clear()
    for kind, s, is_new, o, node in toks:
        if kind == 'open':
            flush()
            continue
        if kind == 'name':
            if buf:
                if ''.join(buf).count('「') > ''.join(buf).count('」'):
                    buf.append(s)
                    continue
                flush()
            continue
        if buf:
            if is_new:
                flush()
            elif E._brackets_closed(''.join(buf)):
                flush()
            elif E._is_standalone_title(s, ''.join(buf)):
                flush()
        if not buf and E._is_standalone_title(s):
            lines.append(s)
            srcs.append(None)
            continue
        if not buf:
            first[0] = (o, node)
        buf.append(s)
    flush()
    return ([E._sub_placeholder(x) for x in lines], srcs)
stat = {'dup': 0, 'dup_consec': 0, 'dup_other': 0, 'near': 0, 'near_consec': 0, 'near_other': 0}
samples_other = []
for fn in files:
    lines, srcs = build_traced(tok_traced(fn))
    for i in range(len(lines) - 1):
        a, b = (lines[i], lines[i + 1])
        sa, sb = (srcs[i], srcs[i + 1])
        consec = sa and sb and (sa[1] is not None) and (sb[1] is not None) and (sb[1] == sa[1] + 1)
        if a == b:
            stat['dup'] += 1
            if consec:
                stat['dup_consec'] += 1
            else:
                stat['dup_other'] += 1
                if len(samples_other) < 8:
                    samples_other.append((os.path.basename(fn), sa, sb, a[:56]))
        import difflib
        if a != b and abs(len(a) - len(b)) < 16 and (difflib.SequenceMatcher(None, a, b).ratio() > 0.8):
            stat['near'] += 1
            if consec:
                stat['near_consec'] += 1
            else:
                stat['near_other'] += 1
print('相邻完全重复行:', stat['dup'], ' 其中连续node变体对:', stat['dup_consec'], ' 其他来源:', stat['dup_other'])
print('相邻近似重复行:', stat['near'], ' 其中连续node变体对:', stat['near_consec'], ' 其他来源:', stat['near_other'])
print()
print('「其他来源」的重复样本:')
for x in samples_other:
    print('   %-9s %s %s  %s' % (x[0], x[1], x[2], x[3]))
