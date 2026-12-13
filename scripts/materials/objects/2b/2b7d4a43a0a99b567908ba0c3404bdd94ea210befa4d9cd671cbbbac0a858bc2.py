# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[NS-JP]9 R.I.P. sequel —— STCM2L(UTF-8) 文本提取。

【2026-10-28 实证结构】（本体《9 R.I.P.》的同族引擎，但**指令编号完全不同**）
容器：XCZ→XCI→Program NCA(keygen20/slot2)→RomFS→CONTENTS/STORY.cpk（CRI CPK/CRILAYLA）→ SCRIPT/*.DAT
脚本头：`STCM2L Apr 12 2018 18:22:39`（与 9 R.I.P. / 十鬼の絆 同一份运行时）
  · 指令头 16B：`[op][kind][seq][0x10]`，紧跟操作数
  · 字符串对象：`[0][cnt][1][cnt*4][UTF-8 文本 + NUL 补足]`
  · **两种操作数形态**：
      A) 内联：指令头 + 字符串对象
      B) 引用：指令头 + `[0][1][1][4]` + 引用块 + 字符串对象（指令头与字符串之间隔着引用块）
  · 断框（L0）：记录结束后 16B 内出现 `0x1F4`（wait＝点击）⇒ 一次点击一框；
    没有 `0x1F4` 的是框内换行 ⇒ 合并。
分派（本作实测）：
  · 主消息窗正文 = op 0x145（75,031 条）＋ 一族的引用形态 op（0x181/0x184/0x185/0x187/0x188/0x189/0x18a/0x18b …）
    ⇒ **不按 op 白名单**，改按「内容形态」判：以 「（『【 开头，或含句读且够长。
  · 名札窗 / 资源名 / 旗标：`戸田 和真` `逸色\u3000絢芽` `紅華_天12` `bg_02a` `好感度_紅華` `色変化判定` —— 无句读、短，按形态剔除。
  · 章题卡：op 0x17c（`紅華\u3000天編\u3000其ノ拾` / `響\u3000終幕\u3000深`）、0x17d（`序章`）⇒ 单列成行。
默认名：`SCRIPT/init/0_init.DAT` 里唯一有意义的日文串常量（`珠沙`）＝ `default_name_set` 的参数。
用法: python tools/rip9seq_extract.py [--out <caller-supplied output> [--dump]
"""
import argparse
import collections
import os
import re
import struct
SRC = __import__('os').environ.get('PRETRANS_PATH_6312B87FE05C', 'work')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
RE_COLOR = re.compile('#(?:Color|Scale|Speed|Fade|PosX|PosY|Wait)\\[[^\\]]*\\]')
RE_RUBY = re.compile('#Ruby\\[([^,\\]]*),([^\\]]*)\\]')
RE_NAMEVAR = re.compile('#Name\\[\\d+\\]')
WAIT = b'\xf4\x01\x00\x00'
WAIT_ARG0 = b'\xf4\x01\x00\x00\x00\x00\x00\x00'
SWITCH = b'switch\x00'
HEROINE = '珠沙'
OP_CHAP = {380, 381}
OP_NAME = {382, 383, 384, 386, 387}
OP_UI = {53, 54, 55, 306, 350, 365, 413}
RE_MAP_PROMPT = re.compile('^どこに行こうかな[？?]?$')
RE_CHAP = re.compile('(天編|神編|終幕|^序章$)')
RE_RESID = re.compile('^(?:bg|fg|b-|enbg|sure|select|switch|ED|ed)[-_A-Za-z0-9]*')

def clean(s):
    s = RE_RUBY.sub(lambda m: m.group(1), s)
    s = RE_NAMEVAR.sub(HEROINE, s)
    s = RE_COLOR.sub('', s)
    return s.strip().lstrip('\u3000')

def bare(s):
    s = RE_RUBY.sub(lambda m: m.group(1), s)
    s = RE_COLOR.sub('', s)
    return s.strip()

def is_text_shape(t):
    """引用形态（op≠0x145）里「是不是正文」的判据。

    op 0x145 是主消息窗，**不加形态过滤**（框内换行片段如 `元の空間に戻ってから` 没有句读，滤掉就丢正文）。
    引用形态的 op 一族（0x181/0x184/0x185/0x187/0x188/0x189/0x18a/0x18b …）混着名札与资源名，只能按形态分：
      · 以 「（『【 开头 ⇒ 台词
      · 含 。！？… 且 ≥8 字、且不是资源名/带 #Name#Color 的名字窗 ⇒ 正文片段
    """
    b = bare(t)
    if not b:
        return False
    if RE_RESID.match(b) or '_' in b:
        return False
    if b[0] in '「（『【':
        return True
    if is_name_window(t):
        return False
    return len(b) >= 8 and bool(re.search('[。！？…]', b))
NAME_ONLY = re.compile('^[\\u3040-\\u30ff\\u4e00-\\u9fff\\u30fc\\s\u3000]{1,12}$')

def is_name_window(t):
    """名字窗：带 #Color/#Name 且**很短**（`逸色 #Name[1]` `逸色 #Name[1]？` `#Color[0]天堂 #Color[13]紅#Color[0]華`）。

    ⚠ 不能只看「含 #Name」：台词里也会内联 `#Name[1]を心配しているのか？」`，那是正文。
    """
    if '#Name' not in t and '#Color' not in t:
        return False
    b = clean(t)
    if len(b) > 10 or re.search('[、。…」』]', b):
        return False
    return (' ' in b or '\u3000' in b) or len(b) <= 6
RE_NAMESHAPE = re.compile('^[\\u3040-\\u30ff\\u4e00-\\u9fff\\u3005\\u30fc\\u3000 ]{1,10}$')
RE_INLINE_NAME = re.compile('^[\\u30a0-\\u30ff\\u4e00-\\u9fff\\u3005\\u30fc]{1,6}$')
RE_BARE_NAME = re.compile('^[\\u4e00-\\u9fff\\u3005]{1,6}[ \\u3000][\\u4e00-\\u9fff\\u3005]{1,6}$')

def is_bare_name(t):
    """没有样式标签的名字窗：`逸色 珠沙` `天堂 紅華` `月神 優衣`（姓＋空格＋名，全汉字）。

    ⚠ 框内换行的片段不会有「汉字＋空格＋汉字」这种形态（`\u3000あのネックレスがないと` 带假名，
      `私の人生、その全てを` 带标点）⇒ 用它把「排在框中间的名札」挑出来。
    """
    b = clean(t)
    return bool(RE_BARE_NAME.fullmatch(b))

def is_inline_name(d, recs, k):
    """框内名字行：与下一条**同 op、同框（无点击）**，且下一条以 `「`/`『` 起，本条形如短人名。

    实测只有 S＝ＣＲＯＷＮ 三人（`朱里`×10 `スサク`×10 `空蘭`×8 `魅ナミ`×1，803.DAT 0x93a69 一带）。
    同段的**台本版**写作 `朱里：みんな、こんばんは！`（名字＋冒号＋台词在同一个串）⇒ 那是正文，不能动；
    对话版才把名字拆成独立记录 ⇒ 名字属名札，剔除后只留台词。
    """
    b = bare(recs[k][3])
    if not RE_INLINE_NAME.fullmatch(b) or k + 1 >= len(recs):
        return False
    off, end, op, _ = recs[k]
    nx = recs[k + 1]
    if nx[2] != op or WAIT in d[end:end + 16] or WAIT_ARG0 in d[end:nx[0]]:
        return False
    return bare(nx[3]).startswith(('「', '『'))

def is_place_tag(d, recs, k):
    """地点/词条标签：`【ユニュオン】` `【きさらぎエリア】` —— 屏幕上单独显示的地名，不是正文。

    判据＝形如 `【…】` 短词条 + 与下一条**同框（无点击/无分支）** + **下一条以 `（` 开头**（心声紧接标签）。
    实测 2 处：451.DAT @0xa72d0（op 0x19b）、553.DAT @0xb17c1（op 0x193）。
    ⚠ 只按形态会误杀正文里的强调括号：`【わかりました】` `【ＴＨＥ\u3000幽霊】` `【存在力】`
      `【ソイツの夢に入るのが先だな】`（同框候选 16 处，其余 14 处下一条都不是 `（`）。
    """
    if not RE_SUBTITLE.fullmatch(bare(recs[k][3])) or k + 1 >= len(recs):
        return False
    end = recs[k][1]
    nx = recs[k + 1]
    if WAIT in d[end:end + 16] or WAIT_ARG0 in d[end:nx[0]] or SWITCH in d[end:nx[0]]:
        return False
    return bare(nx[3]).startswith('（')

def is_name_like(t):
    """名札：纯日文短串（`戸田 和真`），或带 #Color/#Name 且不是台词（`逸色 #Name[1]`）。"""
    b = bare(t)
    if not b:
        return True
    if NAME_ONLY.fullmatch(b):
        return True
    if ('#Name' in t or '#Color' in t) and b[:1] not in '「（『':
        return bool(NAME_ONLY.fullmatch(b)) or len(b) <= 12
    return False
RE_FLAGID = re.compile('[A-Za-z0-9_\\-]+通過')
RE_SUBTITLE = re.compile('^【[^【】。、…！？]{1,14}】$')
RE_LATIN_ONLY = re.compile('^[A-Za-z0-9_\\-\\.\\s]+$')

def is_id(t):
    """分支旗标 / 资源名（`ten-minami11-8通過` `ED紅華_神` `sure4` `bg_02a` `好感度_紅華`）。

    ⚠ 框内续行的判断也要先过这一关：旗标就排在选项后面（`switch` 的键），
      当年就是它被当成续行粘进了正文（`…重なるten-minami11-8通過（…`）。
    """
    b = bare(t)
    if not b:
        return False
    if '_' in b or RE_FLAGID.fullmatch(b):
        return True
    if RE_RESID.match(b):
        return True
    return bool(RE_LATIN_ONLY.fullmatch(b)) and bool(re.search('[A-Za-z]', b))

def is_subtitle(d, recs, k):
    """名字窗第二行「肩書き」（`【ウラ七不思議】`），不是正文。

    实测两处：200.DAT @0xb6200 `0x196 俺` + `0x196 【ウラ七不思議】`（名前＋肩書き）；
             159.DAT @0x94090 `0x185 【ウラ七不思議】` + `0x182 天堂 紅華`。
    L0 判据：**与前后记录之间都没有 0x1F4（点击）**⇒ 和名字窗同框，是窗内的第二行。
    ⚠ 不能只看形态：独立 `【…】` 全源 64 处，其余都是正文（`【はい】` `【星絆\u3000５才】`），
      那些与相邻记录之间都有点击。
    """
    if not RE_SUBTITLE.fullmatch(bare(recs[k][3])) or k == 0:
        return False
    off, end = (recs[k][0], recs[k][1])
    if WAIT in d[recs[k - 1][1]:off]:
        return False
    if not (k + 1 < len(recs) and WAIT not in d[end:recs[k + 1][0]]):
        return False
    p, op = (recs[k - 1], recs[k][2])
    if k + 1 < len(recs) and recs[k + 1][2] in OP_NAME or p[2] in OP_NAME:
        return True
    return p[2] == op and len(clean(p[3])) <= 6 and bool(RE_NAMESHAPE.fullmatch(clean(p[3]) or ''))

def load(d):
    """返回 [(off, end, op, text)]：指令头(可选) + 字符串对象。"""
    n = len(d)
    out = []
    i = 0
    while i + 16 <= n:
        z, c, one, bl = struct.unpack_from('<IIII', d, i)
        if z == 0 and one == 1 and (1 <= c <= 2048) and (bl == c * 4) and (i + 16 + bl <= n):
            try:
                t = d[i + 16:i + 16 + bl].decode('utf-8').rstrip('\x00')
            except UnicodeDecodeError:
                t = None
            if t and (JP.search(t) or re.search('[「」『』、。！？…―]', t)) and (not any((ord(ch) < 32 for ch in t))):
                out.append((i, i + 16 + bl, prefix_op(d, i), t))
            i += 16 + bl
            continue
        i += 4
    return out

def prefix_op(d, i):
    """指令头：紧邻前 16B；否则（引用形态）往回找最近的合法指令头。"""
    if i >= 16:
        a, b, c, e = struct.unpack_from('<IIII', d, i - 16)
        if e == 16 and 32 <= a <= 2048:
            return a
    for back in range(20, 320, 4):
        j = i - back
        if j < 0:
            break
        a, b, c, e = struct.unpack_from('<IIII', d, j)
        if e == 16 and 32 <= a <= 2048 and (20 <= c < 2097152):
            return a
    return None

def verify_default_name(path):
    """init/0_init.DAT 里唯一有意义的日文串常量 = 默认名（其余是 `色変化判定` 之类旗标）。"""
    d = open(path, 'rb').read()
    cand = []
    for off, end, op, t in load(d):
        b = bare(t)
        if b != '色変化判定' and re.fullmatch('[\\u3040-\\u30ff\\u4e00-\\u9fff\\u30fc]{2,8}', b or ''):
            cand.append(b)
    return cand

def files_of(root):
    out = []
    for f in sorted(os.listdir(root)):
        p = os.path.join(root, f)
        if f.upper().endswith('.DAT') and f[0].isdigit():
            out.append(p)
    out.sort(key=lambda p: int(os.path.basename(p).split('.')[0]))
    return out

def walk(files, dump=False):
    lines = []
    stats = collections.Counter()
    for p in files:
        d = open(p, 'rb').read()
        recs = load(d)
        cur = []

        def flush():
            nonlocal cur
            if cur:
                lines.append(''.join(cur))
            cur = []
        for k, (off, end, op, t) in enumerate(recs):
            if k and cur and (SWITCH in d[recs[k - 1][1]:off]):
                flush()
                stats['switch_break'] += 1
            if is_subtitle(d, recs, k):
                stats['subtitle'] += 1
                continue
            if is_place_tag(d, recs, k):
                if cur:
                    flush()
                stats['place_tag'] += 1
                continue
            if is_inline_name(d, recs, k):
                if cur:
                    flush()
                stats['inline_name'] += 1
                continue
            if op in OP_UI or (op != 325 and RE_MAP_PROMPT.match(bare(t))):
                stats['ui'] += 1
                continue
            if op == 307:
                flush()
                lines.append(clean(t))
                stats['opt'] += 1
                continue
            if op in OP_CHAP and RE_CHAP.search(bare(t)):
                flush()
                lines.append(bare(t))
                stats['chap'] += 1
                continue
            prev_op = recs[k - 1][2] if k else None
            next_op = recs[k + 1][2] if k + 1 < len(recs) else None
            lone_name = op != prev_op and op != next_op and bool(RE_NAMESHAPE.fullmatch(clean(t) or ''))
            if op == 325:
                is_text = True
            elif lone_name or is_id(t) or is_name_window(t) or is_bare_name(t):
                is_text = is_text_shape(t)
            elif cur:
                is_text = True
            else:
                is_text = is_text_shape(t)
            if not is_text:
                stats['drop'] += 1
                if cur and (lone_name or is_name_window(t) or is_bare_name(t)):
                    flush()
                    stats['name_break'] += 1
                continue
            c = clean(t)
            if cur and c.startswith('（') and c.endswith('）') and (c.count('（') == c.count('）')) and (''.join(cur).count('（') == ''.join(cur).count('）')) and (not ''.join(cur).rstrip().endswith(('】', '：'))):
                flush()
                stats['paren_split'] += 1
            if cur and cur[-1].rstrip().endswith(('」', '』')) and (c[:1] in ('「', '『')) and (''.join(cur).count('「') == ''.join(cur).count('」')):
                flush()
                stats['quote_split'] += 1
            if cur and c == cur[0]:
                cur = [c]
                stats['dual'] += 1
            elif cur and c in cur[1:]:
                stats['dual_tail'] += 1
            else:
                cur.append(c)
            stats['rec'] += 1
            nxt_off = recs[k + 1][0] if k + 1 < len(recs) else end + 16
            if WAIT in d[end:end + 16] or WAIT_ARG0 in d[end:nxt_off]:
                flush()
                stats['click'] += 1
        flush()
    out = []
    for x in lines:
        x = x.strip()
        if not x:
            continue
        if out and out[-1] == x:
            stats['dup'] += 1
            continue
        out.append(x)
    for k in (3, 2):
        res = []
        i = 0
        while i < len(out):
            if i + 2 * k <= len(out) and out[i:i + k] == out[i + k:i + 2 * k]:
                res.extend(out[i:i + k])
                stats['dup_block'] += 1
                i += 2 * k
                continue
            res.append(out[i])
            i += 1
        out = res
    return (out, stats)
KANA = re.compile('[\\u3040-\\u30ff\\s・ー]{2,60}')

def dict_lines(path=__import__('os').environ.get('PRETRANS_PATH_86272BDE0942', 'input/dbDictionary.gbin')):
    """用語辞典：`dbDictionary.gbin` = [見出し, 読み, 解説] × N（`#n` 是折行）⇒ `【見出し】解説`。"""
    d = open(path, 'rb').read()
    start = d.find('相合傘の恋まじない'.encode('utf-8'))
    if start < 0:
        start = 0
    out = []
    i = start
    while i < len(d):
        j = d.find(b'\x00', i)
        if j < 0:
            break
        if d[i:j]:
            try:
                out.append(d[i:j].decode('utf-8'))
            except UnicodeDecodeError:
                break
        i = j + 1
    res = []
    seen = set()
    for k in range(1, len(out) - 1):
        head, yomi, body = (out[k - 1], out[k], out[k + 1])
        if not KANA.fullmatch(yomi) or KANA.fullmatch(head):
            continue
        if not 2 <= len(head) <= 24 or '。' in head or len(yomi) > 40:
            continue
        if len(body) < 8:
            continue
        line = '【%s】%s' % (head, body.replace('#n', ''))
        if line in seen:
            continue
        seen.add(line)
        res.append(line)
    return res

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out')
    ap.add_argument('--dump', action='store_true')
    a = ap.parse_args()
    files = files_of(SRC)
    print('[i] files', len(files))
    print('[i] init 默认名候选', verify_default_name(os.path.join(SRC, 'init', '0_init.DAT')))
    lines, stats = walk(files, a.dump)
    print('[i] stats', dict(stats))
    dic = dict_lines()
    if dic:
        lines = lines + dic
        print('[i] 用語辞典', len(dic), '条（已并入末尾）')
    print('[i] lines', len(lines), 'chars', sum((len(x) for x in lines)))
    for x in sorted(lines, key=len)[-3:]:
        print('[max] %d %s' % (len(x), x[:70]))
    if a.out:
        with open(a.out, 'w', encoding='utf-8-sig', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        print('[ok]', a.out)
if __name__ == '__main__':
    main()
