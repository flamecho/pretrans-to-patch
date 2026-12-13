"""プリPia 成品构建（第 5 轮：引用编码复核 + 独立重建）
约定（已定值）:
  call  = push <argc>; push <FTBL 索引>; 0x0b
  str   = push <STBL 下标>; 0x37     （串 = STR池[STBL[i]]，池基址 STR+16）
  显示  = pripia_text_out(text, name)；选项 = pripia_append_select(i, k, text, v)
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, re, sys, glob, collections, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vm2
HW = {a: b for a, b in zip('ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜｦﾝ', 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん')}
for a, b in zip('ｧｨｩｪｫｬｭｮｯ', 'ぁぃぅぇぉゃゅょっ'):
    HW[a] = b
for a, b in zip('｡｢｣､･ｰ', '。「」、・ー'):
    HW[a] = b
DAKMAP = dict(zip('かきくけこさしすせそたちつてとはひふへほう', 'がぎぐげござじずぜぞだぢづでどばびぶべぼゔ'))
HDKMAP = dict(zip('はひふへほ', 'ぱぴぷぺぽ'))

def conv(s):
    out = []
    i = 0
    n = len(s)
    while i < n:
        c = s[i]
        nx = s[i + 1] if i + 1 < n else ''
        base = HW.get(c)
        if base and nx in ('ﾞ', 'ﾟ'):
            m = DAKMAP if nx == 'ﾞ' else HDKMAP
            if base in m:
                out.append(m[base])
                i += 2
                continue
        out.append(base if base else c)
        i += 1
    return ''.join(out)
TAG = re.compile('<[^<>\\n]{0,10}>')
BRK = re.compile('<a>\\((.)\\)')
NAME = [(re.compile('<nl>'), '吉岡'), (re.compile('<nf>'), '美咲')]

def clean(t):
    if t is None:
        return ''
    for r, v in NAME:
        t = r.sub(v, t)
    t = TAG.sub('', t)
    t = BRK.sub(lambda m: m.group(1), t)
    t = t.replace('\r', '').replace('\n', '')
    t = conv(t).strip(' \u3000\t')
    return t

def sim(M):
    """返回 [(off, name, argc, args)]，args 元素 ('i',v) / ('s',stblIdx) / ('?',None)"""
    ins = M['ins']
    names = [vm2.stbl_str(M, a) for a, k, c in M['ftb']]
    st = []
    ev = []
    for off, op, opv in ins:
        if op in (48, 49, 50, 51, 52):
            st.append(('i', int.from_bytes(opv, 'little')))
        elif op == 55:
            v = st.pop() if st else ('?', None)
            st.append(('s', v[1]))
        elif op in (10, 11, 71):
            f = st.pop()[1] if st else None
            na = st.pop()[1] if st else None
            if isinstance(na, int) and 0 <= na <= 10 and isinstance(f, int) and (0 <= f < len(names)):
                args = st[-na:] if na else []
                ev.append((off, names[f], na, args))
                del st[len(st) - na:]
                st.append(('?', None))
        else:
            st.append(('?', None))
    return ev
DEBUG_RE = re.compile('^(オープン|クローズ)\\s*[0-9０-９]+$')

def main():
    fs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dcvm', '*_DCVM.bin')))
    out = []
    stat = collections.Counter()
    per = []
    skipped = []
    seen = {}
    collapsed = []
    for fn in fs:
        M = vm2.load(fn)
        nm = [vm2.stbl_str(M, a) for a, k, c in M['ftb']]
        if 'pripia_text_out' not in nm:
            continue
        n = 0
        mine = []
        for off, name, na, args in sim(M):
            if name == 'pripia_text_out' and na == 2 and (len(args) == 2) and (args[0][0] == 's'):
                t = M['stb'] and vm2.stbl_str(M, args[0][1])
                c = clean(t)
                if not c or DEBUG_RE.match(c):
                    skipped.append((os.path.basename(fn), off, c))
                    continue
                mine.append(c)
                stat['text'] += 1
            elif name == 'pripia_append_select' and na == 4 and (len(args) == 4) and (args[2][0] == 's'):
                c = clean(vm2.stbl_str(M, args[2][1])).strip('『』')
                if not c:
                    continue
                mine.append(c)
                stat['opt'] += 1
        n = len(mine)
        key = hashlib.md5('\n'.join(mine).encode()).hexdigest()
        if mine and key in seen:
            collapsed.append((os.path.basename(fn), n, seen[key]))
            continue
        if mine:
            seen[key] = os.path.basename(fn)
        out.extend(mine)
        per.append((os.path.basename(fn), n))
    print('mods', len(per), 'lines', len(out), dict(stat), 'skipped', len(skipped), 'collapsed', len(collapsed), 'collapse_lines', sum((c[1] for c in collapsed)))
    return (out, per, skipped, collapsed)
if __name__ == '__main__':
    out, per, sk, col = main()
    dst = sys.argv[1] if len(sys.argv) > 1 else 'out_puripia.txt'
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write('\n'.join(out) + '\n')
    print('wrote', dst)
