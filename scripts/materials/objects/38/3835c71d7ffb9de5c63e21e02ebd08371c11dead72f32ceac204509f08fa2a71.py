"""あさき、ゆめみし～ひととせ～ (PC/澪/System-NNN) 全文本提取 —— 定稿版

.spt = 整文件 XOR 0xFF；解密后 [头]['SPTHEADER0'][指令流][字符串池...]。
字符串池里消息串以 \\0 分隔、顺序 = 剧本顺序；两条之间可能夹 0~3 字节控制数据
（其字节偶为 cp932 可解 → 会把下一条串“污染”出 1~3 个字的前缀）。
本脚本对每条原始串做两级重同步：
  ① 字节级向前找 `^<说话人标记>\\r\\n`（p=0..5）—— 硬锚点；
  ② 首字若为“可疑字”（ASCII / 半角カナ / 全角英数 / 超低频字），
     逐 p 前进取第一个“正常字”起点 —— 语料频率驱动。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, math, collections
SRC = _ptp_config.value('input_690bfe92a4')
SPT = os.path.join(SRC, 'spt')
OUTDIR = _ptp_config.value('input_a598f7e062')
TITLE = 'あさき、ゆめみし～ひととせ～'
PROTAG = '沙耶'
NAMES = []
for _l in open(os.path.join(SPT, 'charaname.xtx'), 'rb').read().decode('cp932').splitlines():
    if ',' in _l:
        _v = _l.split(',', 1)[1].strip()
        if _v and _v != '名前なし':
            NAMES.append(_v)
MARKERS = ['#名', '？？？'] + sorted(set(NAMES), key=len, reverse=True)
NAME_RE = re.compile('^(' + '|'.join((re.escape(m) for m in MARKERS)) + ')\\r\\n')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60]')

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
    s = s.replace('#心', '')
    s = s.replace('#名', PROTAG)
    s = s.replace('\r\n', '').replace('\n', '').replace('\r', '')
    return s.strip()

def suspicious(c, freq):
    o = ord(c)
    if 32 <= o < 128:
        return True
    if 65377 <= o <= 65439:
        return True
    if 65281 <= o <= 65376 and c not in '！？、。…ー〜・「」『』（）':
        return True
    return freq.get(c, 0) < 3

def parse_message(raw, freq):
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
    p = 0
    while p < 6:
        try:
            t = raw[p:].decode('cp932')
        except UnicodeDecodeError:
            p += 1
            continue
        if not t:
            break
        if p == 0 and t[:1] == '\r':
            p += 1
            continue
        if not suspicious(t[0], freq):
            return clean_body(t)
        p += 1
    try:
        t = raw.decode('cp932')
    except UnicodeDecodeError:
        return ''
    t = t.lstrip('\r\n')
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
    raw1, raw2 = ([], [])
    for a, b in scan_strings(n, a0):
        (raw1 if a < a1 else raw2).append(n[a:b])
    return (raw1, raw2)

def main():
    t1, t2 = collect('takatora.spt', 849316)
    s1, s2 = collect('syuichirou.spt', 689188)
    sysraw = [n for n in (lambda nd: [nd[a:b] for a, b in scan_strings(nd, 0)])(decrypt(os.path.join(SPT, 'sys.spt')))]
    csraw = [n for n in (lambda nd: [nd[a:b] for a, b in scan_strings(nd, 0)])(decrypt(os.path.join(SPT, 'charaselect.spt')))]
    freq = collections.Counter()
    dummy = {}
    for r in t1 + s1:
        try:
            for ch in r.decode('cp932'):
                freq[ch] += 1
        except UnicodeDecodeError:
            pass

    def gen(rafts):
        for r in rafts:
            b = parse_message(r, freq)
            if b and JP.search(b):
                yield b
    tak = list(gen(t1))
    syu = list(gen(s1))
    extra, seen = ([], set())

    def add(s):
        if len(s) >= 2 and JP.search(s) and (not s.startswith('★')) and (s not in seen):
            seen.add(s)
            extra.append(s)
    for r in sysraw + csraw:
        add(parse_message(r, freq))
    for r in t2 + s2:
        s = parse_message(r, freq)
        if '演出' in s or 'スタッフロール' in s or '鑑賞音楽' in s:
            continue
        if re.match('^[★%\\s]', s):
            continue
        add(s)
    lines = tak + syu + extra
    body = '\n'.join(lines) + '\n'
    assert '\r' not in body and '�' not in body
    os.makedirs(OUTDIR, exist_ok=True)
    out = os.path.join(OUTDIR, TITLE + '_全文本.txt')
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write(body)
    print('takatora:', len(tak), ' syuichirou:', len(syu), ' extra:', len(extra), ' total:', len(lines))
    print('->', out, os.path.getsize(out), 'bytes')
    bad = [x for x in lines if re.search('[A-Za-z]', x)]
    hk = [x for x in lines if re.search('[\\uff61-\\uff9f]', x)]
    print('ASCII-letter lines:', len(bad), '  halfwidth-kana lines:', len(hk))
    for x in (bad + hk)[:30]:
        print('   ', x[:78])
if __name__ == '__main__':
    main()
