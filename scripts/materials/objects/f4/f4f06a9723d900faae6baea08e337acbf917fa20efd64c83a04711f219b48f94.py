"""
あさき、ゆめみし～ひととせ～ (PC / System-NNN=NNNLib 引擎) 全文本提取
==============================================================
容器：RAR5(加密) -> asaki_hitotose.exe + spt/*.spt
.spt 结构：整文件 XOR 0xFF 混淆；解密后 = [u32 头][SPTHEADER0][指令区][字符串池][资源名表]
字符串池：null 结尾的 cp932 串，按剧本执行顺序存放；说话人名内嵌于串首 `<名>\r
<正文>`
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, struct, sys
SRC = _ptp_config.value('input_e204acf380')
SPT = os.path.join(SRC, 'spt')
CHARA = {}
for line in open(os.path.join(SPT, 'charaname.xtx'), 'rb').read().decode('cp932').splitlines():
    if ',' in line:
        k, v = line.split(',', 1)
        CHARA[k.strip()] = v.strip()
NAMES = set(CHARA.values())
NAMES.discard('名前なし')
MARKERS = ['#名', '？？？'] + sorted(NAMES, key=len, reverse=True)
JP = re.compile('[\\u3000-\\u303f\\u3040-\\u30ff\\u4e00-\\u9fff\\uff01-\\uff60\\uffe0-\\uffe5]')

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
JUNK = set('\r\n\t')

def is_junk_char(c):
    o = ord(c)
    return 32 <= o < 128 or 65377 <= o <= 65439 or c in JUNK

def head_is_name(head):
    """head 以某个说话人标记结尾，且前面全是垃圾字节 -> True，返回 (True, 标记)"""
    for m in MARKERS:
        if head.endswith(m):
            pre = head[:-len(m)]
            if len(pre.encode('cp932')) <= 4:
                return True
    return False

def strip_leading_junk(s):
    """去掉串首的垃圾字节（ASCII / 半角カナ），仅当其后出现正式内容"""
    i = 0
    while i < len(s) and is_junk_char(s[i]):
        i += 1
    if 0 < i < len(s):
        return s[i:]
    return s

def clean_body(s):
    s = re.sub('#［[^］]*］', '', s)
    s = s.replace('\r\n', '').replace('\n', '').replace('\r', '')
    return s.strip()

def normalize(s):
    """一条字符串 -> 输出行（去说话人名、去注音、合并换行）"""
    s = s.lstrip('\r\n')
    idx = s.find('\r\n')
    if idx >= 0:
        head, rest = (s[:idx], s[idx + 2:])
        if head_is_name(head):
            body = clean_body(rest)
            if body:
                return body
    s = strip_leading_junk(s)
    return clean_body(s)

def extract_file(fn, pool_start):
    n = decrypt(os.path.join(SPT, fn))
    ss = scan_strings(n, pool_start)
    msgs = []
    for a, b in ss:
        try:
            s = n[a:b].decode('cp932')
        except UnicodeDecodeError:
            continue
        if len(s) < 2:
            continue
        if not JP.search(s):
            continue
        body = normalize(s)
        if body:
            msgs.append(body)
    return msgs

def main():
    tak = extract_file('takatora.spt', 849316)
    syu = extract_file('syuichirou.spt', 689188)
    print('takatora msgs:', len(tak))
    print('syuichirou msgs:', len(syu))
    outp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out_check.txt')
    with open(outp, 'w', encoding='utf-8') as f:
        for m in tak[:120]:
            f.write(m + '\n')
    print('wrote', outp)
if __name__ == '__main__':
    main()
