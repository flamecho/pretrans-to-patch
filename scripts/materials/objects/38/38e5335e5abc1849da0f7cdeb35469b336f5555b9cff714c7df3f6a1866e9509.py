"""
あさき、ゆめみし～ひととせ～ (PC / 澪 / System-NNN「NNNLib」引擎) 全文本提取
=========================================================================
容器链路：
  RAR5(加密; 密码 otoame)  ->  asaki_hitotose/
      asaki_hitotose.exe              (NNNLib / NyanDirectXLib)
      spt/*.spt                       剧本(二进制字节码)
      spt/*.xtx                       配置(纯 cp932 文本)
      dwq/*.gpk,*.gtb                 图片包(实为 PNG 集合; 非文本)

.spt 格式（本作逆向结论）：
  * 整文件 **逐字节 XOR 0xFF** 混淆（字节取反）。
  * 取反后：
      0x00  u32 = 0x20 (版本)
      0x30  "SPTHEADER0"     <-- 魔术字
      0x80+ 指令流（4 字节对齐，op 形如 `?? 00 66 66` / `?? 00 55 55` ...）
      之后   字符串池：若干块 [正文串][\x00](±1~3 垃圾字节)… 之间夹少量指令块
  * 消息串：`<说话人名>\r
<正文>`；说话人可为字面名(高虎/愁一郎/虚空…)、
      `#名`(主人公名=沙耶)、`？？？`(未知)。无 `\r
` 者 = 旁白。
  * 正文内联控制码：
      `#［Nよみ］` = 注音(N=被注音字数) -> 保留汉字、剔读音
      `#名`       = 主人公名 -> inline 替换为「沙耶」
      `#心`       = 记号（ハート）-> 剔
      `\r
`      = 消息框内换行 -> 合并为一行
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, sys
SRC = _ptp_config.value('input_4a2c304233')
SPT = os.path.join(SRC, 'spt')
OUTDIR = _ptp_config.value('input_89f2a1701e')
TITLE = 'あさき、ゆめみし～ひととせ～'
PROTAG = '沙耶'
NAMES = []
for line in open(os.path.join(SPT, 'charaname.xtx'), 'rb').read().decode('cp932').splitlines():
    if ',' in line:
        k, v = line.split(',', 1)
        v = v.strip()
        if v and v != '名前なし':
            NAMES.append(v)
MARKERS = ['#名', '？？？'] + sorted(set(NAMES), key=len, reverse=True)
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3000-\\u303f\\uff01-\\uff60]')

def decrypt(path):
    return bytes((b ^ 255 for b in open(path, 'rb').read()))

def is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 252

def scan_strings(n, start=0):
    """null 结尾的 cp932 串（宽度感知主循环）"""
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

def head_is_name(head):
    """head == (≤4 字节垃圾) + 说话人标记"""
    for m in MARKERS:
        if head.endswith(m):
            if len(head[:-len(m)].encode('cp932')) <= 4:
                return True
    return False

def strip_leading_junk(s):
    i = 0
    while i < len(s) and is_junk_char(s[i]):
        i += 1
    return s[i:] if 0 < i < len(s) else s

def clean_body(s):
    s = re.sub('#［[^］]*］', '', s)
    s = s.replace('#心', '')
    s = s.replace('#名', PROTAG)
    s = s.replace('\r\n', '').replace('\n', '').replace('\r', '')
    return s.strip()

def normalize(s):
    """一条原始串 -> 输出行"""
    s = s.lstrip('\r\n')
    for _ in range(8):
        idx = s.find('\r\n')
        if idx >= 0:
            head, rest = (s[:idx], s[idx + 2:])
            if head_is_name(head):
                s = rest
                continue
        t = strip_leading_junk(s).lstrip('\r\n')
        if t != s:
            s = t
            continue
        break
    return clean_body(s)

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
        try:
            s = n[a:b].decode('cp932')
        except UnicodeDecodeError:
            continue
        if len(s) < 2 or not JP.search(s):
            continue
        body = normalize(s)
        if body and JP.search(body):
            lines.append(body)
    return lines

def extract_extra():
    """块2（演出/菜单/回想）与 sys/charaselect 中的玩家可见文本"""
    out = []
    seen = set()

    def add(s):
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    for fn, st in [('sys.spt', 0), ('charaselect.spt', 0)]:
        n = decrypt(os.path.join(SPT, fn))
        for a, b in scan_strings(n, st):
            try:
                s = n[a:b].decode('cp932')
            except UnicodeDecodeError:
                continue
            s = clean_body(s)
            if len(s) >= 2 and JP.search(s) and (not s.startswith('★')):
                add(s)
    for fn, po in [('takatora.spt', 849316), ('syuichirou.spt', 689188)]:
        n = decrypt(os.path.join(SPT, fn))
        a0, a1 = block_bounds(n, po)
        for a, b in scan_strings(n, a0):
            if a < a1:
                continue
            try:
                s = n[a:b].decode('cp932')
            except UnicodeDecodeError:
                continue
            s = clean_body(s)
            if len(s) < 2 or not JP.search(s):
                continue
            if '演出' in s or 'スタッフロール' in s:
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
    assert all(('\r' not in x for x in lines))
    txt = '\r\n'.join([])
    body = '\n'.join(lines) + '\n'
    assert '�' not in body
    out = os.path.join(OUTDIR, TITLE + '_全文本.txt')
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write(body)
    print('takatora:', len(tak))
    print('syuichirou:', len(syu))
    print('extra:', len(extra))
    print('total:', len(lines), 'bytes', os.path.getsize(out))
    print('->', out)
    bad = [x for x in lines if re.search('[A-Za-z]', x)]
    hk = [x for x in lines if re.search('[\\uff61-\\uff9f]', x)]
    print('lines with ASCII letters:', len(bad))
    for x in bad[:15]:
        print('   ', x[:80])
    print('lines with halfwidth kana:', len(hk))
    for x in hk[:10]:
        print('   ', x[:80])
if __name__ == '__main__':
    main()
