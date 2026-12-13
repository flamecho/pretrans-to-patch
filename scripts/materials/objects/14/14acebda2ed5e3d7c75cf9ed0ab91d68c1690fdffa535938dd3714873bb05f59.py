# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
[JP]Sweet 19 Pain —— ComicPly (ICM95 / CmdVer=14) 全文本提取

源链路：
<archive password supplied by caller>
    -> sweet19pain.iso (ISO9660, CD-BRIDGE)
       -> sweet.cpf (ComicPly 容器: 二进制资源目录 + 明文脚本)
          -> 脚本区段 (Shift-JIS): <Head> + <Book> + <Page> + 命令
             - MsgDlg "..."  = 对话 (一次点击=一个文本框=一行)
             - SelectDlg "选A","$N$","选B","$M$",... = 选项

提取规则（pretrans-extractor §0）：
  - 一次点击 = 一个文本框 = 一行；框内换行(#) 合并进同一行。
  - 富文本标记 <clBlue>/<clRed>/<clBlack>… 成行前剥净。
  - 选项一行一条、按序（图片式无字选项跳过）。
  - 排除：Graphic(图像文件名) / System / PageJump / Music* / 二进制资源块。

用法：
  python tools/sweet19_extract.py
"""
import os, re, sys
CPF = __import__('os').environ.get('PRETRANS_PATH_4EF57D06F27D', 'input/sweet.cpf')
OUT = __import__('os').environ.get('PRETRANS_PATH_7F0DE3583875', 'input/[JP]Sweet 19 Pain.txt')
TAG = re.compile('<cl[A-Za-z0-9_]*>')
HALF_Q = str.maketrans('｢｣', '「」')

def clean_text(s: str) -> str:
    s = TAG.sub('', s)
    s = s.translate(HALF_Q)
    s = s.replace('#', '')
    s = s.replace('\r', '').replace('\n', ' ')
    return s.strip()

def extract():
    d = open(CPF, 'rb').read()
    head = d.find(b'<Head')
    if head < 0:
        head = 0
    body = d[head:]
    msg_re = re.compile(b'MsgDlg\\s*"([^"]*)"')
    sel_re = re.compile(b'SelectDlg\\s*(.*?)(?:\\r?\\n|$)', re.S)
    msg_matches = [(m.start(), 'msg', m) for m in msg_re.finditer(body)]
    sel_matches = [(m.start(), 'sel', m) for m in sel_re.finditer(body)]
    all_m = sorted(msg_matches + sel_matches, key=lambda x: x[0])
    lines = []
    n_msg = 0
    n_opt = 0
    for _, kind, m in all_m:
        if kind == 'msg':
            raw = m.group(1)
            s = raw.decode('cp932', 'replace')
            t = clean_text(s)
            if t:
                lines.append(t)
                n_msg += 1
        else:
            line = m.group(1)
            strs = re.findall(b'"([^"]*)"', line)
            for sr in strs:
                s = sr.decode('cp932', 'replace').strip()
                if not s:
                    continue
                if s.startswith('$') and s.endswith('$') and (len(s) >= 3):
                    continue
                if s.startswith('/'):
                    continue
                t = clean_text(s)
                if t:
                    lines.append(t)
                    n_opt += 1
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\ufeff')
        f.write('\n'.join(lines))
        if lines:
            f.write('\n')
    print(f'MsgDlg(对话行): {n_msg}')
    print(f'SelectDlg(选项行): {n_opt}')
    print(f'总输出行数: {len(lines)}')
    print(f'输出: {OUT}')
if __name__ == '__main__':
    extract()
