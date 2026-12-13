# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
ORPHAN DRUG (FUSYRO / KiriKiri KAG3) 文本提取
- 容器: 自解压 RAR5 -> data.xp3 (XP3) -> scenario/*.ks
- 文本判据(L0): [p] = 一框/一次点击边界; [locate x=130 y=240|310]TEXT = 选项标签
- 名札: [SAT]/[SAK] 宏在消息框内联打印名字(无独立名窗) -> 保留并接在台词前
- 历史层装饰(HSP/HHH/HLL/HLN/HMAK/HMES) -> 仅 backlog, 不上屏 -> 丢弃
"""
import re, os
SRC = 'ks/scenario_act001.ks'
OUT = 'out/[JP]ORPHAN DRUG.txt'
NAME_MACRO = {'SAT': '【砂終戒】', 'SAK': '【九鬼朔耶】'}
HISTORY_ONLY = {'HSP', 'HHH', 'HLN', 'HLL', 'HMAK', 'HMES'}
jp = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
loc_re = re.compile('\\[locate x=130 y=(?:240|310)\\]([^\\[\\]\\r\\n]+)')

def clean_box(s: str) -> str:
    for k, v in NAME_MACRO.items():
        s = s.replace('[' + k + ']', v)
    for m in HISTORY_ONLY:
        s = s.replace('[' + m + ']', '')
    s = re.sub('\\[[^\\]]*\\]', '', s)
    s = s.replace('\r', '').replace('\n', '')
    return s.strip()

def extract():
    raw = open(SRC, 'rb').read().decode('cp932', 'replace')
    lines = raw.split('\n')
    out = []
    buf = []

    def flush():
        if buf:
            t = clean_box(''.join(buf))
            if t:
                out.append(t)
            buf.clear()
    for line in lines:
        line = line.rstrip('\r')
        if line.lstrip().startswith(';'):
            continue
        if not line.strip():
            continue
        if line.lstrip().startswith('*'):
            if '[' not in line:
                continue
            line = re.sub('^\\s*(\\*[^\\s\\[]*\\|?)+', '', line)
        m = loc_re.search(line)
        if m and m.group(1).strip():
            flush()
            out.append(m.group(1).strip())
            continue
        if '[button' in line:
            continue
        if '[p]' in line:
            parts = line.split('[p]')
            for k, part in enumerate(parts):
                buf.append(part)
                if k < len(parts) - 1:
                    flush()
        else:
            buf.append(line)
    flush()
    return out

def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    lines = extract()
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as f:
        for l in lines:
            f.write(l + '\n')
    print('lines written:', len(lines))
    from collections import Counter
    c = Counter()
    for l in lines:
        if loc_re.search(l) or l in [v.strip() for v in NAME_MACRO.values()]:
            pass
    choice = sum((1 for l in lines if any((l == t.strip() for t in NAME_MACRO.values()))))
    print('sample (first 12):')
    for l in lines[:12]:
        print('  ', repr(l))
    print('last 4:')
    for l in lines[-4:]:
        print('  ', repr(l))
if __name__ == '__main__':
    main()
