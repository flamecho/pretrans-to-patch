# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""泡沫のユークロニア 剧本成行器（TIS 风格 [命令] 脚本）。

判据（L1，记录自定界）：
  · 空行 / 命令行 / 注释行 结束一个正文块 ⇒ 一个正文块 = 一个文本框 = 一次点击
  · **novel mode（[textmode=3]）也一样：块 = 一次点击**；`[nextpage]` 只是清屏，不产生行
    （2026-10-27 修正，同母作：161 个 novel 页里 52% 超过 ADV 单框上限 90 字，最长 156）
  · 块首 `【名】` / `【名/陰影】;【表示】` = 名札行 ⇒ 丢弃（有独立名字窗，见 [名 voice=] 命令）
  · 行内 `[dic no=N text=WORD'ruby]` ⇒ 还原为 WORD（去掉读音）
  · 行内 `[漢字'よみ]`（无 dic 前缀的普通 ruby）⇒ **保留汉字**（2026-10-27：旧版被 ANYCMD 删掉，52 块丢字）
  · `[seladd text="…"]` + `[select]` = 选项，按出现顺序一行一条，紧跟在提问块之后
用法: python tools/ukronia_extract.py <scen目录|scenario01 bundle> <out.txt>
"""
import os, re, sys, json
TAG = re.compile('<[^>]*>')
PLATE = re.compile('^【[^】]*】(?:;【[^】]*】)*')
CMD = re.compile('^[\\[@*#]')
DIC = re.compile('\\[dic\\b[^\\]]*\\btext=([^\\]]*)\\]')
RUBY = re.compile("\\[([^\\[\\]']*)'[^\\[\\]]*\\]")
ANYCMD = re.compile('\\[[^\\]]*\\]')
NAME_MACRO = {'[主人公]': '雛菊'}

def is_cmd(s):
    return bool(CMD.match(s))

def clean_line(s):
    for k, v in NAME_MACRO.items():
        s = s.replace(k, v)
    s = DIC.sub(lambda m: m.group(1).split("'")[0], s)
    s = RUBY.sub(lambda m: m.group(1), s)
    s = ANYCMD.sub('', s)
    s = TAG.sub('', s)
    return s.strip(' \u3000')

def iter_scripts(root):
    """产出 (文件名, 文本)。root 为目录或 scenario*.unity3d bundle。"""
    if os.path.isdir(root):
        for fn in sorted(os.listdir(root)):
            if not fn.endswith('.txt'):
                continue
            yield (fn[:-4], open(os.path.join(root, fn), encoding='utf-8-sig').read())
        return
    import UnityPy
    env = UnityPy.load(root)
    for o in env.objects:
        if o.type.name != 'TextAsset':
            continue
        d = o.read()
        raw = d.m_Script if isinstance(d.m_Script, bytes) else d.m_Script.encode('utf-8', 'surrogateescape')
        txt = None
        b = raw
        if b.startswith(b'\xef\xbb\xbf'):
            b = b[3:]
        if b.startswith(b'\xfe\xff'):
            txt = b[2:].decode('utf-16-be', 'replace')
        elif b.startswith(b'\xff\xfe'):
            txt = b[2:].decode('utf-16-le', 'replace')
        elif b'\x00' not in b:
            txt = b.decode('utf-8', 'replace')
        else:
            txt = b.decode('utf-16-le', 'replace')
        yield (d.m_Name, txt)

def load_dic(path):
    if not os.path.exists(path):
        return []
    try:
        j = json.load(open(path, encoding='utf-8-sig'))
    except Exception:
        return []
    return [(d['title'], ' '.join(d.get('text', '').split('\n'))) for d in j.get('data', [])]

def main():
    root, out = (sys.argv[1], sys.argv[2])
    lines_out = []
    stats = {'files': 0, 'blocks': 0, 'opts': 0, 'skipped': 0}
    SKIP = {'00_live2d_check'}
    scripts = [(n, t) for n, t in iter_scripts(root) if re.match('^\\d\\d_', n) and 'test' not in n and (n not in SKIP)]
    scripts.sort()
    for fn, txt in scripts:
        txt = txt.replace('\r\n', '\n')
        stats['files'] += 1
        st = {'label': False}
        pend_opts, block = ([], [])

        def emit_opts():
            for t in pend_opts:
                lines_out.append(t)
                stats['opts'] += 1
            pend_opts.clear()

        def flush_block():
            if not block:
                return
            raw_b = ''.join((x.strip() for x in block))
            block.clear()
            body = clean_line(PLATE.sub('', raw_b))
            if not body:
                stats['skipped'] += 1
                return
            stats['blocks'] += 1
            duel = st['label'] or '[主人公]' in raw_b
            st['label'] = False
            if duel and lines_out and (body == lines_out[-1]):
                stats['branch_dup'] = stats.get('branch_dup', 0) + 1
                return
            lines_out.append(body)
            emit_opts()
        for raw in txt.split('\n'):
            s = raw.strip()
            lead = raw.lstrip(' \t')
            for _k, _v in NAME_MACRO.items():
                lead = lead.replace(_k, _v)
            if not s:
                flush_block()
                continue
            if lead.startswith(';') or is_cmd(lead):
                flush_block()
                if re.match('^\\*[^|]*\\|', lead) or 'isDefaultName' in lead:
                    st['label'] = True
                m = re.match('\\[seladd\\s+text="([^"]*)"', lead)
                if m:
                    t = clean_line(m.group(1))
                    if t:
                        pend_opts.append(t)
                    continue
                continue
            block.append(raw)
        flush_block()
        emit_opts()
    for title, text in load_dic(os.path.join(__import__('os').environ.get('PRETRANS_PATH_8A50C9D10BF0', 'work'), 'ta', 'dictionary.txt')):
        lines_out.append('【%s】%s' % (title, text))
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as w:
        for ln in lines_out:
            w.write(ln + '\n')
    print(stats)
    print('lines', len(lines_out), 'chars', sum((len(x) for x in lines_out)))
if __name__ == '__main__':
    main()
