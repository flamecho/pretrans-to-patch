"""あさき、ゆめみし～ひととせ～ (PC / 澪 / System-NNN「NNNLib」引擎) 全文本提取 · 定稿

容器：RAR5(密码 otoame) -> asaki_hitotose/{asaki_hitotose.exe, spt/*.spt, spt/*.xtx, dwq/*.gpk}
.spt = 整文件 XOR 0xFF；解密后 = [头][SPTHEADER0][指令流][字符串池]
  · 字符串池里的消息串以 \\0 结尾、按剧本执行顺序排列；
    两条之间偶尔夹 0~3 字节控制数据（字节恰可解作 cp932 时会把下一条串“污染”出前缀）。
  · 消息 = `<说话人名>\\r\\n<正文>`；人名可为字面名 / `#名`(主人公=沙耶) / `？？？`。
  · 正文控制码：`#［Nよみ］`注音(剔)、`#名`主人公名(inline→沙耶)、`#心`记号(剔)、`\\r\\n`框内换行(合并)。
重同步：①字节级找 `^<人名标记>\\r\\n`（p=0..5）②首字可疑时按语料频率逐 p 前进。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, collections
SRC = _ptp_config.value('input_d7c2395aa1')
SPT = os.path.join(SRC, 'spt')
OUTDIR = _ptp_config.value('input_268bb4bb20')
TITLE = 'あさき、ゆめみし～ひととせ～'
PROTAG = '沙耶'
NAMES = []
for _l in open(os.path.join(SPT, 'charaname.xtx'), 'rb').read().decode('cp932').splitlines():
    if ',' in _l:
        _v = _l.split(',', 1)[1].strip()
        if _v and _v != '名前なし':
            NAMES.append(_v)
MARKERS = ['#名', '？？？'] + sorted(set(NAMES), key=len, reverse=True)
_ALT = '|'.join((re.escape(m) for m in MARKERS))
NAME_RE = re.compile('^(' + _ALT + ')\\r\\n')
NAME_CHAR_RE = re.compile('^(?:.{1,3}?)(' + _ALT + ')\\r\\n')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60]')
_SAFE_FW = set('！？、。…ー〜・「」『』（）～…—')

def decrypt(p):
    return bytes((b ^ 255 for b in open(p, 'rb').read()))

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 252

def scan_strings(n, start=0):
    L = len(n)
    out = []
    i = start
    while i < L:
        if n[i] == 0:
            i += 1
            continue
        j = i
        ok = True
        while j < L:
            c = n[j]
            if c == 0:
                break
            if is_lead(c):
                if j + 1 < L and (64 <= n[j + 1] <= 126 or 128 <= n[j + 1] <= 252):
                    j += 2
                else:
                    ok = False
                    break
            elif 32 <= c <= 126 or 161 <= c <= 223 or c in (13, 10, 9):
                j += 1
            else:
                ok = False
                break
        if ok and j > i:
            out.append((i, j))
            i = j
        else:
            i += 1
    return out

def clean_body(s):
    s = re.sub('#［[^］]*］', '', s)
    s = s.replace('#名', PROTAG)
    s = re.sub('#.', '', s)
    s = s.replace('\r\n', '').replace('\n', '').replace('\r', '')
    return s.strip()

def _jis_level2(c):
    """cp932 中 JIS X0208 第2水準 (0x989F..0xEAA4) / IBM 拡張 = 罕见汉字"""
    b = c.encode('cp932', 'ignore')
    if len(b) != 2:
        return False
    v = b[0] << 8 | b[1]
    return 39071 <= v <= 60068 or v >= 64064

def suspicious(c, freq):
    o = ord(c)
    if c == '\u3000':
        return True
    if 32 <= o < 128:
        return True
    if 65377 <= o <= 65439:
        return True
    if (65281 <= o <= 65376 or 65504 <= o <= 65518) and c not in _SAFE_FW:
        return True
    if 19968 <= o <= 40959 and _jis_level2(c):
        return True
    return False

def garble_init(c, finit, fmid):
    """只在“行首”高频出现、正文中从不出现的字 —— 判为控制数据伪字"""
    return fmid.get(c, 0) == 0 and finit.get(c, 0) >= 2

def parse_message(raw, susp):
    try:
        t0 = raw.decode('cp932')
    except UnicodeDecodeError:
        t0 = ''
    for p in range(0, 6):
        if p >= len(raw):
            break
        try:
            t = raw[p:].decode('cp932')
        except UnicodeDecodeError:
            continue
        m = NAME_RE.match(t)
        if m:
            return clean_body(t[m.end():])
    if t0:
        m = NAME_CHAR_RE.match(t0)
        if m:
            return clean_body(t0[m.end():])
    p = 0
    while p < 7:
        try:
            t = raw[p:].decode('cp932')
        except UnicodeDecodeError:
            p += 1
            continue
        if not t:
            break
        if t[0] in '\r\n':
            p += 1
            continue
        if not susp(t[0]):
            return clean_body(t)
        p += 1
    if not t0:
        return ''
    t = t0.lstrip('\r\n')
    i = 0
    while i < len(t) and (ord(t[i]) < 128 or 65377 <= ord(t[i]) <= 65439):
        i += 1
    if 0 < i < len(t):
        t = t[i:]
    return clean_body(t)

def block_bounds(n, start):
    ss = scan_strings(n, start)
    end = len(n)
    for k in range(len(ss) - 1):
        if ss[k + 1][0] - ss[k][1] > 256:
            end = ss[k][1]
            break
    return (start, end)

def collect(fn, po):
    n = decrypt(os.path.join(SPT, fn))
    a0, a1 = block_bounds(n, po)
    b1, b2 = ([], [])
    for a, b in scan_strings(n, a0):
        (b1 if a < a1 else b2).append(n[a:b])
    return (b1, b2)

def collect_all(fn):
    n = decrypt(os.path.join(SPT, fn))
    return [n[a:b] for a, b in scan_strings(n, 0)]

def main():
    t1, t2 = collect('takatora.spt', 849316)
    s1, s2 = collect('syuichirou.spt', 689188)
    finit = collections.Counter()
    fmid = collections.Counter()
    parse0 = lambda r: parse_message(r, lambda c: suspicious(c, None))
    for _round in range(3):
        finit = collections.Counter()
        fmid = collections.Counter()
        for r in t1 + s1:
            b = parse0(r) if _round == 0 else parse_message(r, lambda c: suspicious(c, None) or garble_init(c, finit, fmid))
            if not b or not JP.search(b):
                continue
            finit[b[0]] += 1
            fmid.update(b[1:])

    def susp(c):
        return suspicious(c, None) or garble_init(c, finit, fmid)

    def gen(rafts):
        for r in rafts:
            b = parse_message(r, susp)
            if not b or not JP.search(b):
                continue
            if re.search('[0-9A-Za-z]', b) and len(b) < 10:
                continue
            yield b
    tak, syu = (list(gen(t1)), list(gen(s1)))
    extra, seen = ([], set())

    def add(s):
        if len(s) >= 2 and JP.search(s) and (not re.search('[0-9A-Za-z]', s)) and (not s.startswith('★')) and (s not in seen):
            seen.add(s)
            extra.append(s)
    for fn in ('sys.spt', 'charaselect.spt'):
        for r in collect_all(fn):
            add(parse_message(r, susp))
    for r in t2 + s2:
        s = parse_message(r, susp)
        if any((k in s for k in ('演出', 'スタッフロール', '鑑賞音楽'))):
            continue
        if re.match('^[★%\\s]', s):
            continue
        add(s)
    extra = [x for x in extra if not any((y != x and x.endswith(y) for y in extra))]
    lines = tak + syu + extra
    body = '\n'.join(lines) + '\n'
    assert '\r' not in body and '�' not in body
    os.makedirs(OUTDIR, exist_ok=True)
    out = os.path.join(OUTDIR, TITLE + '_全文本.txt')
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write(body)
    print('takatora:', len(tak), 'syuichirou:', len(syu), 'extra:', len(extra), 'total:', len(lines))
    print('->', out, os.path.getsize(out), 'bytes')
    bad = [x for x in lines if re.search('[A-Za-z]', x)]
    hk = [x for x in lines if re.search('[\\uff61-\\uff9f]', x)]
    print('ASCII-letter lines:', len(bad), 'halfwidth-kana lines:', len(hk))
    for x in (bad + hk)[:30]:
        print('   ', x[:78])
if __name__ == '__main__':
    main()
