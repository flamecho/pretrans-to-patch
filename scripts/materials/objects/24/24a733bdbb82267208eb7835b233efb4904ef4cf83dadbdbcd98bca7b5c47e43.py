"""プリPia 成品提取（第 4 轮：引用编码已定值）

引用编码（定值）:
  funcid = FTBL 数组下标；FTBL 按名排序，第 1 字段 = 名字的 STBL 下标
  <strid>; STR  ⇒  strings[strid]，strid = STBL 下标；串 = STR池[STBL[i]]，池基址 = STR+16
  显示 = pripia_text_out(text, speaker)     （text=arg0, speaker=arg1，'<nf>'/'' = 无名札）
  选项 = pripia_append_select(?, ?, text, ?)（arg2）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import os, re, sys, struct, glob, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pia
HW = {}
for a, b in zip('ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾉﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾙﾚﾛﾜｦﾝ', 'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわをん'):
    HW[a] = b
for a, b in zip('ｧｨｩｪｫｬｭｮｯ', 'ぁぃぅぇぉゃゅょっ'):
    HW[a] = b
for a, b in zip('｡｢｣､･ｰ', '。「」、・ー'):
    HW[a] = b
DAK = {'ﾞ': 1, 'ﾟ': 2}
DAKMAP = {a: b for a, b in [('か', 'が'), ('き', 'ぎ'), ('く', 'ぐ'), ('け', 'げ'), ('こ', 'ご'), ('さ', 'ざ'), ('し', 'じ'), ('す', 'ず'), ('せ', 'ぜ'), ('そ', 'ぞ'), ('た', 'だ'), ('ち', 'ぢ'), ('つ', 'づ'), ('て', 'で'), ('と', 'ど'), ('は', 'ば'), ('ひ', 'び'), ('ふ', 'ぶ'), ('へ', 'べ'), ('ほ', 'ぼ'), ('う', 'ゔ')]}
HDKMAP = {a: b for a, b in [('は', 'ぱ'), ('ひ', 'ぴ'), ('ふ', 'ぷ'), ('へ', 'ぺ'), ('ほ', 'ぽ')]}

def conv(s):
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        nx = s[i + 1] if i + 1 < len(s) else ''
        base = HW.get(c)
        if base and nx in DAK:
            m = DAKMAP if DAK[nx] == 1 else HDKMAP
            if base in m:
                out.append(m[base])
                i += 2
                continue
        out.append(base if base else c)
        i += 1
    return ''.join(out)
TAG = re.compile('<[^<>]{0,10}>')
BRK = re.compile('<a>\\((.)\\)')
NAME_MACRO = [(re.compile('<nl>'), '吉岡'), (re.compile('<nf>'), '美咲')]

def clean(t, hero=''):
    if t is None:
        return None
    for r, v in NAME_MACRO:
        t = r.sub(v, t)
    t = TAG.sub('', t)
    t = BRK.sub(lambda m: m.group(1), t)
    t = t.replace('\n', '').replace('\r', '')
    t = conv(t)
    t = t.strip(' \u3000\t')
    return t

def call_name(nm, f):
    return nm[f] if 0 <= f < len(nm) else None

def extract(fn):
    m = pia.Mod(fn)
    nm = m.names()
    if 'pripia_text_out' not in nm:
        return None
    ti = nm.index('pripia_text_out')
    rows = []
    for off, f, na, args, op in m.calls():
        name = call_name(nm, f)
        if name == 'pripia_text_out' and na == 2 and (len(args) == 2) and (args[0][0] == 's'):
            t = m.S_(args[0][1])
            sp = m.S_(args[1][1]) if args[1][0] == 's' else ''
            if t is None:
                continue
            rows.append((off, 'text', t, sp))
        elif name == 'pripia_append_select' and na >= 3 and (len(args) >= 3) and (args[2][0] == 's'):
            t = m.S_(args[2][1])
            if t is None:
                continue
            rows.append((off, 'opt', t, ''))
    return rows
DEBUG_RE = re.compile('^(オープン|クローズ)\\s*[0-9０-９]+$')

def main():
    fs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dcvm', '*_DCVM.bin')))
    out = []
    stat = collections.Counter()
    per = []
    for fn in fs:
        rows = extract(fn)
        if rows is None:
            continue
        n = 0
        for off, kind, t, sp in rows:
            c = clean(t)
            if not c:
                continue
            if DEBUG_RE.match(c):
                continue
            if kind == 'opt':
                c = c.strip('『』')
                if not c:
                    continue
            out.append(c)
            n += 1
            stat[kind] += 1
        per.append((os.path.basename(fn), n))
    print('modules', len(per), 'lines', len(out), stat)
    return (out, per)
if __name__ == '__main__':
    out, per = main()
    for name, n in per[:5]:
        print(name, n)
