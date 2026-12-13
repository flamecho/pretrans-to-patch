"""滄海天記 全文本构建
- 剧情：script/01_..08_*.ast，自然序，逐 block 提取 text/select
- 辞典：script/game_dic.ast
- 系统/UI：system/table/list_switch_ja.tbl (lang.uihelp.*)
输出：UTF-8-BOM, LF, 一行一段
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, glob, sys
sys.path.insert(0, _ptp_config.value('input_b91aab58cc'))
import ast_parse as A
EXT = _ptp_config.value('input_7df84e0d0c')
SCRIPT = os.path.join(EXT, 'script')
OUT = _ptp_config.value('input_8cf4de0b72')
os.makedirs(OUT, exist_ok=True)
SKIP = {'pack.ast', 'brandlogo.ast', 'gamestart.ast', 'game_dic.ast'}

def natkey(s):
    return [int(t) if t.isdigit() else t for t in re.split('(\\d+)', s)]

def page_text(page):
    if not isinstance(page, A.T):
        return ''
    return ''.join((e for e in page.arr if isinstance(e, str)))

def story_files():
    fs = []
    for fp in glob.glob(os.path.join(SCRIPT, '*.ast')):
        bn = os.path.basename(fp)
        if bn.startswith('scene') or bn in SKIP:
            continue
        fs.append((natkey(bn), bn, fp))
    fs.sort()
    return fs

def build_story():
    lines = []
    for _, bn, fp in story_files():
        d = A.parse_text(open(fp, encoding='utf-8').read())
        root = d.get('ast')
        if not isinstance(root, A.T):
            continue
        for bname, blk in root.map.items():
            if not bname.startswith('block_') or not isinstance(blk, A.T):
                continue
            sl = blk.map.get('select')
            if isinstance(sl, A.T):
                j = sl.map.get('ja')
                if isinstance(j, A.T):
                    for opt in j.arr:
                        if isinstance(opt, str) and opt.strip(' \u3000\t'):
                            lines.append(opt)
            t = blk.map.get('text')
            if isinstance(t, A.T):
                ja = t.map.get('ja')
                if isinstance(ja, A.T):
                    for page in ja.arr:
                        s = page_text(page)
                        if s.strip(' \u3000\t'):
                            lines.append(s)
    return lines

def build_dic():
    fp = os.path.join(SCRIPT, 'game_dic.ast')
    d = A.parse_text(open(fp, encoding='utf-8').read())
    root = d.get('dic')
    lines = []
    for bname, blk in root.map.items():
        if not bname.startswith('block_') or not isinstance(blk, A.T):
            continue
        t = blk.map.get('text')
        if not isinstance(t, A.T):
            continue
        ja = t.map.get('ja')
        if not isinstance(ja, A.T) or not ja.arr:
            continue
        page = ja.arr[0]
        head = ''
        if isinstance(page, A.T):
            nm = page.map.get('name')
            if isinstance(nm, A.T) and nm.arr:
                head = nm.arr[0]
        body = page_text(page)
        lines.append(head + '\u3000' + body if head else body)
    return lines

def build_system():
    fp = os.path.join(EXT, 'system', 'table', 'list_switch_ja.tbl')
    src = open(fp, encoding='utf-8').read()
    d = A.parse_text(src)
    lines = []
    seen = set()
    JP = re.compile('[\\u3040-\\u30ff\\u3400-\\u4dbf\\u4e00-\\u9fff]')

    def walk(v):
        if isinstance(v, A.T):
            for e in v.arr:
                walk(e)
            for k, e in v.map.items():
                walk(e)
        elif isinstance(v, str):
            s = v.replace('\\n', '').replace('\n', '')
            if JP.search(s) and s.strip(' \u3000\t') and (s not in seen):
                seen.add(s)
                lines.append(s)
    walk(d.get('lang'))
    return lines
if __name__ == '__main__':
    story = build_story()
    dic = build_dic()
    sysx = build_system()
    print('story', len(story), 'dic', len(dic), 'system', len(sysx))
    allines = story + dic + sysx
    p = os.path.join(OUT, '滄海天記_全文本.txt')
    with open(p, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(allines) + '\n')
    print('wrote', p, len(allines), 'lines')
