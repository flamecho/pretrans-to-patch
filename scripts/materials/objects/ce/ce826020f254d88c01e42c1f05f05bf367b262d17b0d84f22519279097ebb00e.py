"""熱血異能部活譚 Trigger Kiss (PSV PCSG00410) 全文本提取
链路: NoNpDrm zip -> data/STORY.cpk (CRI CPK) -> SCRIPT/*.DAT (STCM2L) -> 指令流
指令 = [u32 ic][u32 op][u32 np][u32 len] + np*[p0,p1,p2] + data ; 代码起点 = "CODE_START_" + 12
文本 = op 0x3620C(+Δ) np=1, p0 = 内联记录 [0][L/4][1][L][cp932]
名札 = 0x360EC(+Δ) np=2 (p0=说话人id, p1=名字) -> 丢
点击/换框 = builtin 0x1F4
选项 = builtin 0x3A5 np=7 (p1,p2=文本, p5=label, p6=通常/叫び/心の声)
CG 双写 = 0x3AB10(+Δ) np=8 (两组变体, 取组1)
"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, glob, re, os, sys, collections
TEXT0, NAME0, DBL0 = (221708, 221420, 240400)
EXTRA_TEXT = {241112}
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
SYSMSG = 'のシステムボイスを開放しました。'
GLYPH = {'①': '', '②': '！', '③': '！', '④': '…', '⑤': '、', '⑥': '。', '⑪': '「', '⑫': '」', '⑬': 'ー', '⑮': '（', '⑯': '）', '⑳': '・', 'Ⅰ': 'っ', 'Ⅱ': 'ゃ', 'Ⅲ': 'ゅ', 'Ⅳ': 'ょ', 'Ⅴ': 'ャ', 'Ⅵ': 'ッ', 'Ⅶ': 'ュ', 'Ⅷ': 'ョ', 'ⅶ': '〔未解析〕', 'ⅰ': 'ァ', 'ⅱ': 'ィ', 'ⅲ': 'ゥ', 'ⅳ': 'ェ', 'ⅴ': 'ォ'}
NAME_MAP = _ptp_config.value('name_map_2cab72f677')

def U(d, o):
    return struct.unpack_from('<I', d, o)[0]

def walk(d):
    i = d.find(b'CODE_START_')
    if i < 0:
        return []
    o = i + 12
    out = []
    while o + 16 <= len(d):
        ic, op, np_, ln = (U(d, o), U(d, o + 4), U(d, o + 8), U(d, o + 12))
        if ln < 16 or o + ln > len(d) or np_ > 16:
            break
        out.append((o, ic, op, np_, ln, [U(d, o + 16 + 12 * j) for j in range(np_)]))
        o += ln
    return out

def rec(d, p):
    if not 0 <= p < len(d) - 16:
        return None
    a, b, c, L = (U(d, p), U(d, p + 4), U(d, p + 8), U(d, p + 12))
    if a != 0 or c != 1 or L < 4 or (L > 4096) or (b != L // 4) or (p + 16 + L > len(d)):
        return None
    try:
        t = d[p + 16:p + 16 + L].decode('cp932')
    except UnicodeDecodeError:
        return None
    return t.rstrip('\x00')

def clean(t):
    if not t:
        return ''
    t = re.sub('#(Pos|Scale)\\[[^\\]]*\\]', '', t)
    t = re.sub('#Color\\[\\d+\\]', '', t)
    t = re.sub('#Name\\[(\\d)\\]', lambda m: NAME_MAP.get(m.group(1), ''), t)
    t = t.replace('#n', '')
    t = ''.join((GLYPH.get(ch, ch) for ch in t))
    t = re.sub('[\\x00-\\x1f]', '', t)
    return t.strip('\u3000 ')

def detect(d, ins):
    """返回 (TEXT, NAME) ；用「含日文的内联单参文本指令」投票"""
    c = collections.Counter()
    for o, ic, op, np_, ln, ps in ins:
        if ic != 1 or np_ != 1 or ln <= 28:
            continue
        t = rec(d, ps[0])
        if t and JP.search(t):
            c[op] += 1
    if not c:
        return (None, None)
    txt = c.most_common(1)[0][0]
    return (txt, txt - (TEXT0 - NAME0))

def is_junk(t):
    if not t:
        return True
    if t == SYSMSG:
        return True
    if re.match('^―SS.+解放$', t):
        return True
    return False

def parse(d):
    ins = walk(d)
    TEXT, NAME = detect(d, ins)
    if TEXT is None:
        return ([], {})
    DBL = TEXT + (DBL0 - TEXT0)
    out = []
    buf = []

    def flush():
        if buf:
            s = ''.join(buf)
            if s.strip('\u3000 ') and (not is_junk(s)):
                out.append(s)
            buf.clear()
    for o, ic, op, np_, ln, ps in ins:
        if (op == TEXT or op in EXTRA_TEXT) and ln > 28 and (ic == 1):
            t = rec(d, ps[0])
            if t is None:
                continue
            t = clean(t)
            if not t:
                continue
            buf.append(t)
        elif op == NAME and ic == 1:
            flush()
        elif op == 500 and ic == 0:
            flush()
        elif op == 933 and ic == 0 and (np_ == 7):
            flush()
            ts = [rec(d, p) for p in ps]
            body = ''.join((clean(t) for t in ts[1:5] if t))
            if body and (not is_junk(body)):
                out.append(('OPT', body, clean(ts[5] or ''), clean(ts[6] or '')))
        elif op == DBL and ic == 1 and (np_ >= 6):
            flush()
            ts = [rec(d, p) for p in ps]
            jp = [clean(t) for t in ts if t and JP.search(t)]
            jp = [x for x in jp if x]
            if not jp:
                continue
            half = jp[:len(jp) // 2] if len(jp) % 2 == 0 else jp[:max(1, len(jp) // 2)]
            s = ''.join(half)
            if s and (not is_junk(s)):
                out.append(s)
    flush()
    return (out, {'TEXT': TEXT, 'NAME': NAME, 'delta': TEXT - TEXT0})

def dictionary(path):
    d = open(path, 'rb').read()
    base = 1040
    rows = []
    i = 0
    while i * 20 + 20 <= 1000:
        rid, _, offA, lenA, offB = struct.unpack_from('<5I', d, i * 20)
        if not offA and (not offB):
            break

        def s(off, ln=None):
            p = base + off
            e = d.find(b'\x00', p)
            if e < 0:
                return ''
            return d[p:e].decode('cp932', 'replace')
        nm, de = (s(offA), s(offB))
        if nm and de:
            rows.append((nm, de))
        i += 1
    return rows

def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    files = sorted(glob.glob(os.path.join(src, '*.DAT')), key=lambda p: int(os.path.basename(p)[:-4]))
    lines = []
    stats = []
    for f in files:
        d = open(f, 'rb').read()
        res, meta = parse(d)
        stats.append((os.path.basename(f), len(res), meta.get('delta')))
        for item in res:
            lines.append(item[1] if isinstance(item, tuple) else item)
    dic = []
    dp = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.dirname(src)), 'SYSTEM_DB', 'dbDictionary.gbin')
    if os.path.exists(dp):
        for nm, de in dictionary(dp):
            dic.append('【%s】%s' % (clean(nm), clean(de)))
    out = lines + dic
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write('\n'.join(out) + '\n')
    print('files', len(files), 'lines', len(lines), 'dict', len(dic), 'total', len(out))
    print(collections.Counter((m[2] for m in stats)))
    for s in stats[:8]:
        print(s)
if __name__ == '__main__':
    main()
