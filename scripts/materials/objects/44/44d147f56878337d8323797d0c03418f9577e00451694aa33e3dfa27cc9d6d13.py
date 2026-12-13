# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""KAG3（KiriKiri）剧本 .ks -> 全文本（双版：段行＋合并行）

用法: python tools/ks_kag_text.py <scenario 目录> <out.txt> [--mode dual|page] [--only REGEX]

判据全部取自**引擎自身的标签处理器**（`system/MainWindow.tjs` 的 getHandlers()，L0）：
  [p]  = showPageBreak   -> 清屏 + 等点击      => 一次点击、一个文本框
  [np] = 宏（macro.ks）= [p][cm][label][cm]     => 同上（本作用它当页界）
  [l]  = showLineBreak   -> 等点击但**不清屏**  => 框内再一次点击（B 类）
  [r]  = 改行（无点击；行满才触发自动翻页）
  [er] = current.clear()  清屏，无点击
  [hr] = 只写 history（バックログ），不影响正文
  [cm]/[ct] = 清消息层
  [waitclick] = 等点击（本作只出现在系统脚本）
  [名前 n="X"] = 宏：名字画在 **message1 层** 的独立窗（frame="ネーム_re"）
                 ⇒ 独立名字窗 ⇒ 名字**不加前缀**（口径「有独立名字窗才剔」）
  [link …]选项[endlink] = 选项文本（属性里可能含 `%[...]` 内嵌数组，需按深度配平找 `]`）

口径：一行 = 一次点击；页内 `[r]`/裸换行都是排版换行 ⇒ 合并。
双版 = 同页先列段行，再列合并行（单段页不重复）。
"""
import sys, os, re, argparse
TAG = re.compile('\\[([^\\[\\]\\s]+)')

def read_ks(p):
    """KiriKiri 的 .ks 可能**逐文件**用 cp932 或 UTF-16LE（带/不带 BOM）。

    2026-11-02 [JP]Cocoon：42 个剧情 .ks 里 **25 个 cp932 ＋ 17 个 UTF-16LE(BOM)**。
    ⛔ 先试 cp932 会「成功」——cp932 几乎任何字节对都能解出来 ⇒ 得到满篇乱码而不报错。
    判据顺序：BOM → NUL 比例 → cp932。
    """
    b = open(p, 'rb').read()
    if b[:2] == b'\xff\xfe':
        return b.decode('utf-16')
    if b[:3] == b'\xef\xbb\xbf':
        return b.decode('utf-8-sig')
    if b.count(0) > len(b) * 0.25:
        return b.decode('utf-16-le', 'replace')
    return b.decode('cp932', 'replace')

def split_tags(s):
    """把一行拆成 ('text', str) / ('tag', name, attrs) —— 处理 `%[...]` 嵌套的 `]`。"""
    out, i, n = ([], 0, len(s))
    buf = ''
    while i < n:
        c = s[i]
        if c != '[':
            buf += c
            i += 1
            continue
        j, depth = (i, 0)
        while j < n:
            if s[j] == '[':
                depth += 1
            elif s[j] == ']':
                depth -= 1
                if depth == 0:
                    break
            j += 1
        if j >= n:
            k = s.find(']', i + 1)
            if k < 0:
                break
            j = k
        if buf:
            out.append(('text', buf))
            buf = ''
        inner = s[i + 1:j]
        m = re.match('([^\\[\\]\\s=]+)', inner)
        out.append(('tag', m.group(1) if m else '', inner))
        i = j + 1
    if buf:
        out.append(('text', buf))
    return out
MACRO_DEF = re.compile('[@\\[]macro\\s+name="?([^"\\s\\]]+)"?\\s*\\]?(.*?)[@\\[]endmacro', re.S)
_EV_CACHE = {}

def load_macros(dirpath):
    """收集全部 `.ks` 里的 `@macro name="X" … @endmacro`（后定义不覆盖先定义）。"""
    macros = {}
    for f in os.listdir(dirpath):
        if not f.lower().endswith('.ks'):
            continue
        try:
            t = read_ks(os.path.join(dirpath, f))
        except Exception:
            continue
        for m in MACRO_DEF.finditer(t):
            macros.setdefault(m.group(1), m.group(2))
    return macros

def macro_texts(macros):
    """宏体里带**正文文本**的宏 → 该文本（如 FUSYRO 的 `[荻原真人]`＝`\u3000荻原真人`＋改行）。

    判据：把宏体里的**控制标签**（nowait/endnowait/history/r/l/p/cm/ct/er/delay）剥掉后，
    剩下的仍是纯文本（不含 `[`/`]`）⇒ 这个宏就是「只往当前消息层写一段字」。
    有这种宏的作品（`EN` 2026-11-03 EveningGlow）：`[人名]` 把名字写进**正文框第一行**
    （不是独立名字窗：宏体是 `[nowait]\u3000荻原真人[endnowait][r]`，`[SCN]` 里隐藏的是 message0），
    ⇒ 按口径「名札印在正文文本框内 ⇒ 保留并接在同行台词前」。
    """
    CTRL = re.compile('\\[(?:nowait|endnowait|history[^\\]]*|r|l|p|cm|ct|er|delay[^\\]]*)\\]')
    CH = re.compile('\\[ch\\s+text="([^"]*)"\\]')
    NAME_EVAL = re.compile("f\\.name\\s*=\\s*'([^']*)'")
    NOWAIT_TXT = re.compile('\\[nowait\\]\\s*(.*?)\\s*\\[endnowait\\]', re.S)
    BAD = set('@;{}"\\<>=`')
    out = {}
    for name, body in (macros or {}).items():
        mc = CH.search(body)
        if mc:
            rest = CH.sub('', body)
            rest = re.sub('\\[[^\\]]*\\]', '', rest).replace('\r', '').replace('\n', '').strip(' \t')
            if not rest:
                out[name] = mc.group(1)
                continue
        if 'emb exp=f.name' in body or 'emb exp="f.name"' in body:
            ne = NAME_EVAL.search(body)
            if ne:
                out[name] = '【' + ne.group(1) + '】'
                continue
        if name.startswith('【') and name.endswith('】'):
            m = NOWAIT_TXT.search(body)
            if m:
                txt = re.sub('\\[[^\\]]*\\]', '', m.group(1)).replace('\r', '').replace('\n', '').strip()
                if txt:
                    out[name] = txt
                continue
        txt = CTRL.sub('', body)
        txt = txt.replace('\r', '').replace('\n', '').strip(' \t')
        if not txt or '[' in txt or ']' in txt:
            continue
        if any((c in BAD for c in txt)):
            continue
        if all((ord(c) < 128 for c in txt if not c.isspace())):
            continue
        out[name] = txt
    return out

def _ev_name(n, macros, stack):
    """把一个标签名翻成边界事件：'p'（页界）/ 'l'（段界）/ 'clear'（清屏⇒页界）/ 'link' / 'endlink'。"""
    if n in ('p', 'np'):
        return ('p',)
    if n == 'l':
        return ('l',)
    if n == 'r':
        return ()
    if n in ('ct', 'er', 'cm'):
        return ('clear',)
    if n == 'resetmsg':
        return ('clear',)
    if n == 'link':
        return ('link',)
    if n == 'endlink':
        return ('endlink',)
    if n in macros and n not in stack:
        return _ev_body(macros[n], macros, stack + (n,))
    return ()

def _ev_body(body, macros, stack):
    out = []
    for line in body.split('\n'):
        s = line.strip()
        if not s or s.startswith(';'):
            continue
        if s.startswith('@'):
            m = re.match('@(\\S+)', s)
            if m:
                out.extend(_ev_name(m.group(1), macros, stack))
            continue
        for tok in split_tags(s):
            if tok[0] == 'tag':
                out.extend(_ev_name(tok[1], macros, stack))
    return tuple(out)

def macro_events(macros):
    """name → 该宏蕴含的边界事件序列（`p`＝页界 / `l`＝段界），递归展开＋缓存。"""
    if not macros:
        return {}
    _EV_CACHE.clear()
    for n in macros:
        _EV_CACHE[n] = _ev_name(n, macros, ())
    return _EV_CACHE

def parse(text, macro_ev=None, opt_locate=False, macro_txt=None, opt_map=None, name_window=False):
    """返回 (pages, opts, stats)。pages = [[seg, seg, ...], ...]

    name_window=True：跟踪 message1 独立名字窗状态（`[名前 n="X"]` 置名、`[名前なし]` 清名，
    跨页持续到被改/被清），在每页首段行前缀 `【X】`（整页行＝段行拼接，随之带名）。
    ⇒ 把被剔除的独立名字窗加回成品（用户口径：名札加回去）。
    """
    pages, opts = ([], [])
    cur, segs = ('', [])
    in_link = False
    in_script = False
    current_name = [None]
    st = dict(np=0, p=0, l=0, r=0, name=0, link=0, drop_tag=0, rawjoin=0, mac=0, clear_flush=0)

    def close_seg():
        nonlocal cur
        s = cur
        cur = ''
        if s.strip():
            segs.append(s)

    def close_page():
        nonlocal segs
        close_seg()
        if name_window and current_name[0] and segs:
            segs[0] = '【' + current_name[0] + '】' + segs[0]
        if segs:
            pages.append(segs)
        segs = []
    prev_r = False
    for rawline in text.split('\n'):
        first_tok = True
        line = rawline.rstrip('\r')
        s = line.strip()
        if in_script:
            if 'endscript' in s.lower():
                in_script = False
            continue
        if s.lower().startswith(('@iscript', '[iscript')):
            in_script = True
            continue
        if not s or s.startswith(('*', ';')):
            continue
        if opt_locate:
            m = re.match('^\\[locate[^\\]]*\\]\\s*([^\\[\\s][^\\[]*)', s)
            if m:
                t = m.group(1).strip()
                if t:
                    opts.append((len(pages), t))
                    st['optchars'] = st.get('optchars', 0) + len(t)
                    st['link'] = st.get('link', 0) + 1
                continue
        if s.startswith('@'):
            line = '[' + s[1:].strip() + ']'
        for tok in split_tags(line):
            if tok[0] == 'text':
                t = tok[1].replace('\r', '').replace('\\', '')
                if (first_tok or prev_r) and t[:1] == '\u3000':
                    t = t.lstrip('\u3000')
                first_tok = False
                if in_link:
                    if t.strip():
                        opts.append((len(pages), t.strip()))
                        st['optchars'] = st.get('optchars', 0) + len(t.strip())
                elif t.strip():
                    cur += t
                    st['chars'] = st.get('chars', 0) + len(t)
            else:
                name = tok[1]
                prev_r = name == 'r'
                if macro_txt and name in macro_txt:
                    cur += macro_txt[name]
                    st['chars'] = st.get('chars', 0) + len(macro_txt[name])
                    st['mac_text'] = st.get('mac_text', 0) + 1
                ev = macro_ev.get(name) if macro_ev else None
                if ev:
                    st['mac'] += 1
                    for e in ev:
                        if e == 'p':
                            close_page()
                        elif e == 'l':
                            close_seg()
                        elif e == 'clear':
                            close_page()
                        elif e == 'link':
                            in_link = True
                            st['link'] += 1
                        elif e == 'endlink':
                            in_link = False
                    continue
                if name in ('np',):
                    st['np'] += 1
                    close_page()
                elif name in ('sen-set', 'sen-set2'):
                    if cur.strip():
                        close_page()
                    st['sen'] = st.get('sen', 0) + 1
                    if opt_map:
                        for k in ('no1', 'no2'):
                            m = re.search('\\b' + k + '\\s*=\\s*"([^"]*)"', tok[2])
                            if not m:
                                continue
                            key = m.group(1)
                            t = opt_map.get(key) or opt_map.get(key.rsplit('.', 1)[0])
                            if t:
                                opts.append((len(pages), t))
                                st['optchars'] = st.get('optchars', 0) + len(t)
                            else:
                                st['opt_miss'] = st.get('opt_miss', 0) + 1
                elif name == 'p':
                    st['p'] += 1
                    close_page()
                elif name == 'l':
                    st['l'] += 1
                    close_seg()
                elif name == 'r':
                    st['r'] += 1
                    prev_r = True
                elif name == 'waitclick':
                    close_seg()
                elif name == 'hg':
                    st['hg'] = st.get('hg', 0) + 1
                    m = re.search('index\\s*=\\s*"([^"]*)"', tok[2]) or re.search('index\\s*=\\s*([^\\s\\]]+)', tok[2])
                    if m:
                        if in_link:
                            opts.append((len(pages), m.group(1)))
                        else:
                            cur += m.group(1)
                elif name in ('名前', '名前なし'):
                    st['name'] += 1
                    if name_window:
                        if name == '名前なし':
                            current_name[0] = None
                        else:
                            m = re.search('n\\s*=\\s*"([^"]*)"', tok[2])
                            if m:
                                current_name[0] = m.group(1)
                elif name == 'link':
                    in_link = True
                    st['link'] += 1
                elif name == 'endlink':
                    in_link = False
                elif name in ('er', 'ct', 'cm'):
                    st['clear_flush'] += 1
                    close_page()
                elif name in ('s',):
                    if cur.strip():
                        st['stop_flush'] = st.get('stop_flush', 0) + 1
                        close_seg()
                elif name in ('indent', 'endindent', 'ruby', 'title'):
                    st[name] = st.get(name, 0) + 1
                elif name in ('hr', 'wt', 'wq', 'ws', 'wp', 'wait', 'nowait', 'endnowait', 'eval', 'if', 'endif', 'history', 'position', 'layopt', 'current', 'backlay', 'trans', 'image', 'quake', 'playse', 'seopt', 'bgmopt', 'style', 'jump', 'call', 'return', 'fadeinbgm', 'fadeoutbgm', 'fadeinse', 'fadeoutse', 'clickskip', 'tempsave', 'tempload', 'mapimage', 'mapaction', 'mapdisable', 'disablestore', 'delay', 'rclick', 'eventcg', 'openvideo', 'playvideo', 'video', 'wv', 'stopse', 'stopbgm', 'playbgm', 'font', 'pimage', 'gotostart', 'nextskip', 'unlocklink', 'locksnapshot', 'unlocksnapshot', 'loadplugin', 'set', 'laycount', 'load', 'save', 'pimage', 'quake', 'メッセージ0消す', 'メッセージ0戻す', 'フェードアウト', '人物左イン', '人物左差分', '人物右イン', '人物右差分', '人物中央イン', '人物アウト1', '人物アウト2', '画面切り替え', '上から下へ', '下から上へ', '画面', 'exsysbtopt', 'video', 'playvideo', 'wb', 'wf', 'stopvideo', 'snowinit', 'snowopt', 'snowuninit', 'RTN', 'WTT', 'SCN', 'EVS', 'MES', 'MESC', 'MESCSET', 'HMES', 'HSP', 'HMAK', 'HHH', 'HLN', 'HLL', 'HNR', 'HNRS', 'HNRTN', 'HNRTNS', 'BGICTR', 'B', 'BGISET', 'flay0', 'flay1', 'flay2', 'flay6', 'BGIUTR', 'CTR', 'UTR', 'PLBGM', 'FIBGM', 'FOBGM', 'WBF', 'PLSE', 'FISE', 'STSE', 'FOSE', 'WSF', 'WSEP', 'EFE1', 'FM', 'FK', 'FO', 'O1', 'O2', 'O3', 'O4', 'O5', 'O6', 'O7', 'O8', 'O9', 'O10', 'OO6', 'OO7', 'K1', 'K2', 'K3', 'K4', 'K5', 'K6', 'K7', 'KK5', 'KK6', 'M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7', 'MM5', 'BISEND', 'MTR', 'LPS1', 'LPS2', 'N'):
                    pass
                else:
                    st['drop_tag'] += 1
                    nm = st.setdefault('drop_names', {})
                    nm[name] = nm.get(name, 0) + 1
    close_page()
    return (pages, opts, st)

def render(pages, opts, mode):
    out = []
    multi = 0
    bypos = {}
    for pos, txt in opts:
        bypos.setdefault(pos, []).append(txt)
    for i, segs in enumerate(pages):
        out.extend(bypos.get(i, []))
        if len(segs) == 1 or mode == 'page':
            out.append(''.join(segs))
        else:
            multi += 1
            out.extend(segs)
            out.append(''.join(segs))
    out.extend(bypos.get(len(pages), []))
    return (out, multi)
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('dir')
    ap.add_argument('out')
    ap.add_argument('--mode', choices=['dual', 'page'], default='dual')
    ap.add_argument('--only', default='^\\d+_', help='只收文件名匹配该正则的脚本（默认：数字开头的剧情文件）')
    ap.add_argument('--macros', choices=['auto', 'off'], default='auto', help='auto=读全目录的 `@macro` 定义，把 `@ple`/`[lr]` 这类**宏调用**按体内 `p`/`l` 展开成页界/段界（2026-11-02 Collision×Collision 必需）；off=不展开')
    ap.add_argument('--order', default='', help='按子串给定的先后顺序排文件（逗号分隔；未列出的排后面，按文件名）')
    ap.add_argument('--exclude', default='', help='排除文件名匹配该正则的脚本（逗号分隔多个）')
    ap.add_argument('--macro-text', choices=['auto', 'off'], default='auto', help='auto=把「宏体剥掉控制标签后只剩纯文本」的宏展开成正文（名字宏）')
    ap.add_argument('--name-window', choices=['auto', 'off'], default='off', help='auto=把 message1 独立名字窗（[名前 n="X"]/[名前なし]）加回成品：每页首段行前缀【X】（整页行随之带名）；off=按口径剔除名字窗')
    ap.add_argument('--opt-locate', action='store_true', help='选项文字与按钮分离：行首 [locate ...]文字 视为一条选项')
    ap.add_argument('--files', default='', help='显式给出文件名（逗号分隔，**按此顺序**）；给了就不看 --only/--order。2026-11-02 CORE X：文件名是 scenario1/T/T1/T2/E/E1/3P/3P1/3P2/K，子串匹配会互相命中（`T` 命中 `T1`/`T2`），只能点名。')
    ap.add_argument('--opt-buttons', default='', help='图形选项映射文件（`id<TAB>文字`，人工目视转写）。给了就把 `[sen-set no1=… no2=…]` 的按钮图按 id 换成文字，按调用点顺序插入。')
    ap.add_argument('--exclude-opt', default='', help='排除选项文本匹配该正则的「调试/非玩家」选项（如开发期 flag-label 选择肢）。仅过滤选项文本，**不影响**同文件里的正文与其他选项。')
    a = ap.parse_args()
    opt_map = {}
    if a.opt_buttons:
        for ln in open(a.opt_buttons, encoding='utf-8'):
            ln = ln.rstrip('\n')
            if not ln or ln.startswith('#') or '\t' not in ln:
                continue
            k, v = ln.split('\t', 1)
            opt_map[k.strip()] = v.strip()
    only = re.compile(a.only)
    excl = [re.compile(x) for x in a.exclude.split(',') if x]
    order = [x for x in a.order.split(',') if x]

    def key(f):
        for i, o in enumerate(order):
            if o in f:
                return (i, f)
        return (len(order), int(re.match('(\\d+)', f).group(1)) if re.match('(\\d+)', f) else 999, f)
    if a.files:
        want = [x if x.endswith('.ks') else x + '.ks' for x in a.files.split(',') if x]
        files = [f for f in want if os.path.exists(os.path.join(a.dir, f))]
        missing = [f for f in want if f not in files]
        if missing:
            print('!! 缺文件: %s' % ', '.join(missing), file=sys.stderr)
    else:
        files = sorted((f for f in os.listdir(a.dir) if f.endswith('.ks') and only.match(f) and (not any((e.search(f) for e in excl)))), key=key)
    _macros = load_macros(a.dir) if a.macros == 'auto' else {}
    macro_ev = macro_events(_macros) if _macros else {}
    macro_txt = macro_texts(_macros) if _macros and a.macro_text == 'auto' else {}
    allpages, allopts = ([], [])
    tot = dict(np=0, p=0, l=0, r=0, name=0, link=0, drop_tag=0, mac=0, clear_flush=0, hg=0, chars=0, optchars=0)
    for f in files:
        pages, opts, st = parse(read_ks(os.path.join(a.dir, f)), macro_ev, opt_locate=a.opt_locate, macro_txt=macro_txt, opt_map=opt_map, name_window=a.name_window == 'auto')
        allopts += [(pos + len(allpages), t) for pos, t in opts]
        allpages += pages
    if a.exclude_opt:
        rx = re.compile(a.exclude_opt)
        allopts = [(p, t) for p, t in allopts if not rx.search(t)]
        for k in tot:
            tot[k] += st.get(k, 0)
    lines, multi = render(allpages, allopts, a.mode)
    segs = sum((len(p) for p in allpages))
    print('文件=%d 页=%d 段=%d 多段页=%d 选项=%d 行=%d 字=%d | np=%d p=%d l=%d r=%d 宏=%d 名前=%d link=%d hg=%d 清屏收行=%d 未识别标签=%d | 段字=%d 选项字=%d' % (len(files), len(allpages), segs, multi, len(allopts), len(lines), sum((len(x) for x in lines)), tot['np'], tot['p'], tot['l'], tot['r'], tot['mac'], tot['name'], tot['link'], tot['hg'], tot['clear_flush'], tot['drop_tag'], tot.get('chars', 0), tot.get('optchars', 0)), file=sys.stderr)
    open(a.out, 'w', encoding='utf-8-sig', newline='\n').write('\n'.join(lines) + '\n')
