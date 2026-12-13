raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, re
sys.path.insert(0, _ptp_config.value('input_bda04104df'))
import heiligenstadt_extract as H
KW_OPEN = re.compile('\\b(if|for|while|function)\\b')
KW_THEN = re.compile('\\b(then|do)\\b')
KW_END = re.compile('\\bend\\b')
KW_ELSE = re.compile('\\b(else|elseif)\\b')

def blocks(code):
    """返回 [(start_if, pos_else, pos_end)]，针对 isDefaultAdvCharaName 的 if 块"""
    out = []
    for m in re.finditer('if\\s+isDefaultAdvCharaName\\s*\\(\\s*\\)\\s*then', code):
        depth = 1
        i = m.end()
        els = None
        while i < len(code):
            nxt = None
            for mm in (KW_OPEN, KW_END, KW_ELSE):
                pass
            tok = re.compile('\\b(if|for|while|function|then|do|end|else|elseif)\\b').search(code, i)
            if not tok:
                break
            w = tok.group(1)
            if w in ('if', 'for', 'while', 'function'):
                depth += 1
            elif w == 'end':
                depth -= 1
                if depth == 0:
                    out.append((m.start(), tok.start(), els if els is not None else tok.start()))
                    break
            elif w in ('else', 'elseif') and depth == 1 and (els is None):
                els = tok.start()
            i = tok.end()
    return out

def analyze(tas):
    tot_then = tot_else = 0
    diff = []
    same = 0
    for nm, ks in sorted(tas.items()):
        if not re.match('^\\d+_\\d+_0_main$', nm) or 'lua' not in ks:
            continue
        code = H.strip_lua_comments(ks['lua'].decode('utf-8', 'replace'))
        db = H.Dbin(ks['bin'])
        for s, e, en in blocks(code):
            head = code[s:e]
            tail = code[e:en]
            A = [H.norm(v[1]) if v[0] == 'lit' else H.norm(db.text_of(v[1], 2)) for k, v in H.lua_events(head)]
            B = [H.norm(v[1]) if v[0] == 'lit' else H.norm(db.text_of(v[1], 2)) for k, v in H.lua_events(tail)]
            A = [x for x in A if x]
            B = [x for x in B if x]
            tot_then += len(A)
            tot_else += len(B)
            if len(A) == len(B):
                same += 1
                d = [(a, b) for a, b in zip(A, B) if a != b]
                if d:
                    diff.extend(d[:2])
            else:
                diff.append(('LEN', len(A), len(B), A[:2], B[:2]))
    print('默认名分支(then) 行数:', tot_then, '  自定义名分支(else) 行数:', tot_else)
    print('行数相同的分支对:', same)
    print('差异样例:')
    for d in diff[:10]:
        print('   ', d)
if __name__ == '__main__':
    analyze(H.load_textassets('psarc_out/Media/resources.assets'))
