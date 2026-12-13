#!/usr/bin/env python3
"""Alice in Dreamworld / PC / kag
本作已解包 scenario/main.ks；CP932 KAG3 与具体角色宏
历史阅读视图；详见README，非原生写回输入。"""
from pathlib import Path as _ResourcePath
import os, re, sys
SRC = ''
OUT = ''
DUAL = False
ROLES_QUOTE = ['愛梨', 'アリス', '白の騎士', '眠りネズミ', '帽子屋', '三月ウサギ', 'トイードル', 'チシャ猫', 'ジャック', 'ジョーカー', 'パット', '白ウサギ', '女王', '善禎', '拓海', '沙樹', 'レオ', '新汰', '新良', '昌臣', '千代', '善之助', '祥', '亮', '鈴', 'つぐみ', '亮之介']
ROLE_PAREN = {'愛梨_m': '愛梨', 'アリス_m': 'アリス'}
ROLE_KIND = {r: 'quote' for r in ROLES_QUOTE}
ROLE_KIND.update({k: 'paren' for k in ROLE_PAREN})
ROLE_NAME = {r: r for r in ROLES_QUOTE}
ROLE_NAME.update(ROLE_PAREN)
PAGE_TAGS = {'p', 'cm', 'ct', 'er', 'plc'}
CLICK_TAGS = {'l', 'lr', 'waitclick', 's'}

def iter_tags(s):
    i, n = (0, len(s))
    while i < n:
        j = s.find('[', i)
        if j < 0:
            return
        depth, q, k, ok = (0, None, j + 1, False)
        while k < n:
            c = s[k]
            if q:
                if c == '\\':
                    k += 2
                    continue
                if c == q:
                    q = None
            elif c in '"\'':
                q = c
            elif c == '[':
                depth += 1
            elif c == ']':
                if depth == 0:
                    ok = True
                    break
                depth -= 1
            k += 1
        if not ok:
            k = s.find(']', j + 1)
            if k < 0:
                return
        yield (j, k + 1, s[j + 1:k])
        i = k + 1

def tag_name(p):
    m = re.match('([^\\s=\\]]+)', p.strip())
    return m.group(1) if m else ''

def unq(s):
    """参数值可能是 ""'…'"" 这种带内层单引号的字面（宏形参写法）⇒ 逐层剥"""
    s = s.strip()
    while len(s) >= 2 and s[0] == s[-1] and (s[0] in '\'"'):
        s = s[1:-1].strip()
    return s

def sstrip(s):
    return s.strip(' \t\r\n\x00')

def arg(p, key):
    m = re.search('\\b' + key + '\\s*=\\s*("[^"]*"|\\\'[^\\\']*\\\')', p)
    return unq(m.group(1)) if m else None

def extract(path):
    txt = _ResourcePath(path).read_bytes().decode('cp932').replace('\r\n', '\n')
    pages = []
    cur_page, cur_seg = ([], [])
    seg_is_link = [False]

    def flush_seg(link=False):
        nonlocal cur_seg
        s = sstrip(''.join(cur_seg))
        cur_seg = []
        if s:
            cur_page.append((s, link))

    def flush_page():
        nonlocal cur_page
        flush_seg()
        if cur_page:
            pages.append(cur_page)
        cur_page = []
    for ln in txt.split('\n'):
        st = ln.strip(' \t\r\n')
        if not st or st.startswith(';') or st.startswith('*') or st.startswith('//'):
            continue
        if not st.strip():
            continue
        tags = list(iter_tags(st))
        if not tags:
            if st.startswith('※'):
                continue
            cur_seg.append(st)
            continue
        pos = 0
        for m_start, m_end, p in tags:
            if m_start > pos:
                cur_seg.append(st[pos:m_start])
            pos = m_end
            name = tag_name(p)
            if not name:
                continue
            if name == 'link':
                flush_seg()
                continue
            if name == 'endlink':
                flush_seg(link=True)
                continue
            if name in ROLE_KIND:
                hidden = (arg(p, 'visible') or '').lower() == 'false'
                mark = '「' if ROLE_KIND[name] == 'quote' else '（'
                cur_seg.append(('' if hidden else ROLE_NAME[name]) + mark)
                continue
            if name == 'mes_end':
                cur_seg.append('」')
                continue
            if name == 'mono_end':
                cur_seg.append('）')
                continue
            if name == 'nare':
                cur_seg.append('\u3000')
                continue
            if name == 'その他':
                hidden = (arg(p, 'visible') or '').lower() == 'false'
                nm = arg(p, 'name') or ''
                cur_seg.append(('' if hidden else nm) + '「')
                continue
            if name == '同時発言_同':
                cur_seg.append('「' + (arg(p, 'mes') or '') + '」')
                continue
            if name == '同時発言_別':
                cur_seg.append('「' + (arg(p, 'mes1') or '') + '」\u3000\u3000「' + (arg(p, 'mes2') or '') + '」')
                continue
            if name in CLICK_TAGS:
                flush_seg()
                continue
            if name in PAGE_TAGS:
                flush_page()
                continue
        if pos < len(st):
            cur_seg.append(st[pos:])
    flush_page()
    return pages

def page_rows(segs):
    """页 → 行（L0 口径）。

    页界 = [p]/[cm]/[ct]/[er]/[plc]；段界 = [l]/[lr]/[waitclick]/[s]。
    · 同页 ≥2 个 [link]                    ⇒ 并列选项：每项一行
    · 同页 ≥2 段（非 link，来自 [l]/[lr]）  ⇒ 一页多次点击 ⇒ 双版：段行各一行 ＋ 整页行
    · 其余（含单 [link] 的「表单/确认按钮」）⇒ 整页一行（[link] 文字内联）
    """
    links = [x for x in segs if x[1]]
    if len(links) >= 2:
        return [t for t, _ in segs]
    plain = [x for x in segs if not x[1]]
    if len(plain) >= 2:
        rows = [t for t, _ in segs]
        rows.append(sstrip(''.join((t for t, _ in segs))))
        return rows
    merged = sstrip(''.join((t for t, _ in segs)))
    return [merged] if merged else []

def legacy_main():
    pages = extract(SRC)
    rows, multi = ([], 0)
    for pg in pages:
        segs = [x for x in pg if x[0]]
        if not segs:
            continue
        if len(segs) >= 2:
            multi += 1
        rows.extend(page_rows(segs))
    data = '\n'.join(rows) + '\n'
    os.makedirs(os.path.dirname(OUT) or '.', exist_ok=True)
    with open(OUT, 'x', encoding='utf-8', newline='') as f:
        f.write('\ufeff' + data)
    print('pages=%d rows=%d multi_seg_pages=%d bytes=%d maxw=%d' % (len(pages), len(rows), multi, len(data.encode('utf-8')), max((len(r) for r in rows), default=0)))

def public_main():
    """Explicit-input, exclusive-output entrypoint; never runs at import time."""
    import argparse as _argparse
    import sys as _sys
    from pathlib import Path as _Path
    parser = _argparse.ArgumentParser(description='Alice in Dreamworld' + '：同游戏历史阅读视图适配器')
    parser.add_argument('--source', required=True, type=_Path, help='本作已解包 scenario/main.ks；CP932 KAG3 与具体角色宏')
    parser.add_argument('--output', required=True, type=_Path, help='新的 UTF-8 阅读文本；拒绝覆盖和写入源目录')
    args = parser.parse_args()
    source = args.source.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error('输出已存在，请选择新文件')
    if output == source or (source.is_dir() and output.is_relative_to(source)):
        parser.error('输出不能覆盖输入，也不能放在源目录内')
    global SRC, OUT
    SRC, OUT = (str(source), str(output))
    print('READING VIEW: historical title profile; nonempty output is not proof of full coverage.', file=_sys.stderr)
    output.parent.mkdir(parents=True, exist_ok=True)
    old_argv = _sys.argv
    _sys.argv = [__file__] + [str(source), str(output)]
    try:
        legacy_main()
    finally:
        _sys.argv = old_argv
    if not output.is_file() or not output.stat().st_size:
        raise ValueError('没有产生非空阅读文本；请核对版本和输入层级')
    text = output.read_text(encoding='utf-8-sig')
    if not text.strip():
        raise ValueError('阅读文本为空；不能据此声称已覆盖')
    return 0
if __name__ == '__main__':
    raise SystemExit(public_main())
