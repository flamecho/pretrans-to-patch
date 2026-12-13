"""
あさき、ゆめみし～ひととせ～ (PC / 澪 / System-NNN「NNNLib」引擎) 全文本提取
=========================================================================
容器链路：
  RAR5(加密; 密码 otoame)  ->  asaki_hitotose/
      asaki_hitotose.exe              (NNNLib / NyanDirectXLib)
      spt/*.spt                       剧本(二进制字节码)   <-- 文本在此
      spt/*.xtx                       配置(纯 cp932 文本)
      dwq/*.gpk,*.gtb                 图片包(实为 PNG 集合; 非文本)

.spt 格式（本作逆向结论）
------------------------
* 整文件 **逐字节 XOR 0xFF**（字节取反）混淆。
* 取反后：
    0x00 u32 = 0x20          版本
    0x30 "SPTHEADER0"        魔术字
    0x80+ 指令流（4 字节对齐，op 形如 `?? 00 66 66` / `?? 00 55 55` …）
    之后  字符串池：消息串以 `\x00` 结尾、顺序存放（= 剧本执行顺序）；
          每两条之间可插入 **1~3 字节控制数据**（本作将「名」字段编码在此，
          字节恰为 cp932 可解时会把下一条串“污染”出 1~3 个字的前缀）。
* 消息串：`<说话人名>\r
<正文>`；说话人名可为字面名(高虎/愁一郎/虚空/風鬼…)、
    `#名`(=主人公名 沙耶)、`？？？`(未知人物)。不含 `\r
` 者 = 旁白。
* 正文内联控制码：
    `#［Nよみ］` = 注音(N=被注音汉字数) -> 保留汉字、剔读音
    `#名`       = 主人公名            -> inline 换成「沙耶」
    `#心`       = 图标记号(ハート)      -> 剔
    `\r
`      = 消息框内换行         -> 合并为一行
* **字节级重同步**：因上述控制数据会伪合成字，解析时对每条原始串尝试
    p=0..5 的起点，取第一个满足 `^<人名标记>\r
` 的起点（修掉 ~400 条错名）。
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re
SRC = _ptp_config.value('input_b922085309')
SPT = os.path.join(SRC, 'spt')
OUTDIR = _ptp_config.value('input_a742446023')
TITLE = 'あさき、ゆめみし～ひととせ～'
PROTAG = '沙耶'
NAMES = []
for _line in open(os.path.join(SPT, 'charaname.xtx'), 'rb').read().decode('cp932').splitlines():
    if ',' in _line:
        _v = _line.split(',', 1)[1].strip()
        if _v and _v != '名前なし':
            NAMES.append(_v)
MARKERS = ['#名', '？？？'] + sorted(set(NAMES), key=len, reverse=True)
NAME_RE = re.compile('^(' + '|'.join((re.escape(m) for m in MARKERS)) + ')\\r\\n')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60]')

def decrypt(path):
    return bytes((b ^ 255 for b in open(path, 'rb').read()))

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 252

def scan_strings(n, start=0):
    """null 结尾的 cp932 串（宽度感知）"""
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

def is_junk_char(c):
    o = ord(c)
    return 32 <= o < 128 or 65377 <= o <= 65439 or c in '\r\n\t'

def clean_body(s):
    s = re.sub('#［[^］]*］', '', s)
    s = s.replace('#心', '')
    s = s.replace('#名', PROTAG)
    s = s.replace('\r\n', '').replace('\n', '').replace('\r', '')
    return s.strip()

def parse_message(raw):
    """原始字节串 -> 输出行（含字节级重同步）"""
    best = None
    for p in range(0, 6):
        if p >= len(raw):
            break
        try:
            t = raw[p:].decode('cp932')
        except UnicodeDecodeError:
            continue
        m = NAME_RE.match(t)
        if m:
            best = t[m.end():]
            break
    if best is not None:
        return clean_body(best)
    try:
        t = raw.decode('cp932')
    except UnicodeDecodeError:
        return ''
    t = t.lstrip('\r\n')
    i = 0
    while i < len(t) and is_junk_char(t[i]):
        i += 1
    if 0 < i < len(t):
        t = t[i:]
    return clean_body(t)

def block_bounds(n, start):
    """池起点 -> (块1起, 块1止)：块1 = 起点至首个 >256B 的指令间隙"""
    ss = scan_strings(n, start)
    end = len(n)
    for k in range(len(ss) - 1):
        if ss[k + 1][0] - ss[k][1] > 256:
            end = ss[k][1]
            break
    return (start, end)

def extract_story(fn, pool_start):
    n = decrypt(os.path.join(SPT, fn))
    a0, a1 = block_bounds(n, pool_start)
    lines = []
    for a, b in scan_strings(n, a0):
        if not a0 <= a < a1:
            continue
        body = parse_message(n[a:b])
        if body and len(body) >= 1 and JP.search(body):
            lines.append(body)
    return lines

def extract_extra():
    """块2（演出/菜单/回想）及 sys/charaselect 中玩家可见的文本"""
    out = []
    seen = set()

    def add(s):
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    for fn in ('sys.spt', 'charaselect.spt'):
        n = decrypt(os.path.join(SPT, fn))
        for a, b in scan_strings(n, 0):
            s = parse_message(n[a:b])
            if len(s) >= 2 and JP.search(s) and (not s.startswith('★')):
                add(s)
    for fn, po in (('takatora.spt', 849316), ('syuichirou.spt', 689188)):
        n = decrypt(os.path.join(SPT, fn))
        a0, a1 = block_bounds(n, po)
        for a, b in scan_strings(n, a0):
            if a < a1:
                continue
            s = parse_message(n[a:b])
            if len(s) < 2 or not JP.search(s):
                continue
            if '演出' in s or 'スタッフロール' in s or '鑑賞音楽' in s:
                continue
            if re.match('^[★%\\s]', s):
                continue
            add(s)
    return out

def main():
    tak = extract_story('takatora.spt', 849316)
    syu = extract_story('syuichirou.spt', 689188)
    extra = extract_extra()
    lines = tak + syu + extra
    body = '\n'.join(lines) + '\n'
    assert '\r' not in body and '�' not in body
    os.makedirs(OUTDIR, exist_ok=True)
    out = os.path.join(OUTDIR, TITLE + '_全文本.txt')
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write(body)
    print('takatora :', len(tak))
    print('syuichirou:', len(syu))
    print('extra    :', len(extra))
    print('total    :', len(lines), 'file', os.path.getsize(out), 'bytes')
    print('->', out)
    bad = [x for x in lines if re.search('[A-Za-z]', x)]
    hk = [x for x in lines if re.search('[\\uff61-\\uff9f]', x)]
    print('ASCII-letter lines:', len(bad), ' halfwidth-kana lines:', len(hk))
    for x in bad[:25]:
        print('   B', x[:78])
    for x in hk[:15]:
        print('   H', x[:78])
if __name__ == '__main__':
    main()
