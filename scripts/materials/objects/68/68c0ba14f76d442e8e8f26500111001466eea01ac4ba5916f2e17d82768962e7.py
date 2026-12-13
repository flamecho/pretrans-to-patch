# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[NS-JP]Code：Realize ～彩虹の花束～ for Nintendo Switch —— STCM2L 文本提取

## 容器链
  romfs（用户模拟器 dump：%APPDATA%/eden/dump/0100B6900A668000/romfs）
  → CONTENTS/STORY_01.cpk（CRI CPK，`tools/cpk.py`）→ SCRIPT/*.DAT ×155（+ init 子目录）
  另：GAME_01/02.cpk（1.6 GB / 3.5 GB）、SYSTEM.cpk、SOUND/MOVIE —— 剧本只在 STORY

## 记录框架（L0，本作自证）
  文件头 `STCM2L <build>\\0`(32B) + u32@0x20 = **codeEnd** + u32@0x2c = 文件尾-64
  记录 = `[u32 is_call][u32 opcode][u32 nparams][u32 length]` + nparams×12B `[p0][2.0f][2.0f]`
  **length 含 16B 头**；步进到 codeEnd-12 逐字节闭合（155/155 文件）
  串对象 = `[0][L/4][1][L][utf8]`，参数 p0 是**绝对偏移**指向它

## 三种构建串（同一 romfs 混装，opcode 各不同 —— 分别定表）
  | build | 文件数 | 正文 op | 名字 op |
  |---|---|---|---|
  | Dec 14 2016 13:08:37（彩虹の花束） | 36 | 0x10150 / 0x10160 / 0x10170 / 0x3808c | 0x10788 |
  | Feb 10 2014 16:23:58（本篇）      | 96 | 0xe510 | 0xea58 |
  | May 18 2015 17:17:25（？）        | 23 | 0xe540 | 0xea88 |

## 成行（L0）
  **`op=0x1f4` = 等玩家点击**；两次 0x1f4 之间的全部正文段按序拼成一屏 ⇒ 一行。
  自证：一屏内文本段数分布 {1:531, 2:422, 3:323, 0:293, 4:13, 6:11}（104.DAT）
  ⇒ 主体 1〜3 段、上界集中在 3，与 Utage 三行框一致。
  选项 = `n==3 且 p1=文本、p2=='h'、p3 匹配 sure\\d+`（Dec 版 28 条）；组内连续，组末接 0x1f4。
"""
import difflib
import os
import re
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import cr_dict
ROOTS = [__import__('os').environ.get('PRETRANS_PATH_928DD7485262', 'work'), __import__('os').environ.get('PRETRANS_PATH_6F354636B39F', 'work')]
DICT_DIR = __import__('os').environ.get('PRETRANS_PATH_3880A31D5455', 'work')
OUT = __import__('os').environ.get('PRETRANS_PATH_DFB6C8F88748', 'input/[NS-JP]Code：Realize ～彩虹の花束～ for Nintendo Switch.txt')
TEXT_OPS = {('STCM2L Dec 14 2016 13:08:37', 'story'): {65872, 65888, 65904, 65936, 229484, 229500, 229516, 229548, 200780}, ('STCM2L Dec 14 2016 13:08:37', 'story2'): {73276, 242296, 328288, 328832, 212168, 283712}, ('STCM2L Feb 10 2014 16:23:58', 'story'): {58640, 200780}, ('STCM2L Feb 10 2014 16:23:58', 'story2'): {65228}, ('STCM2L May 18 2015 17:17:25', 'story'): {58688}, ('STCM2L May 18 2015 17:17:25', 'story2'): {65276}}
NAME_OPS = {('STCM2L Dec 14 2016 13:08:37', 'story'): {67464}, ('STCM2L Dec 14 2016 13:08:37', 'story2'): {75336}, ('STCM2L Feb 10 2014 16:23:58', 'story'): {59992}, ('STCM2L Feb 10 2014 16:23:58', 'story2'): {67016}, ('STCM2L May 18 2015 17:17:25', 'story'): {60040}, ('STCM2L May 18 2015 17:17:25', 'story2'): {67064}}
LABEL_OPS = {232564, 232580, 232612, 317136, 333388, 27296, 27248, 27184, 27136, 203172, 203716, 211724, 25952, 213012, 203220, 244680, 30208, 30224, 32564, 32516, 32452, 32404, 32508, 32192, 36132, 35988, 36060, 246056}
NAME_DELTA = {('STCM2L Dec 14 2016 13:08:37', 'story'): 1576, ('STCM2L Dec 14 2016 13:08:37', 'story2'): 2060, ('STCM2L Feb 10 2014 16:23:58', 'story'): 1352, ('STCM2L Feb 10 2014 16:23:58', 'story2'): 1788, ('STCM2L May 18 2015 17:17:25', 'story'): 1352, ('STCM2L May 18 2015 17:17:25', 'story2'): 1788}
WAIT_OP = 500
SKIP_FILES = {'920.DAT', '921.DAT'}
SURE = re.compile('sure\\d+')
SURE_ANY_OPS = set()
OPT_ALWAYS_OPS = set()
OPT_SEEN = None
FILE_OPS = {}
FLUSH_OTHERS = False
GOTO_PLAIN = False
JP = re.compile('[\\u3000-\\u30ff\\u4e00-\\u9fff\\uff01-\\uff60\\u2026\\u2015]')
TAG = re.compile('</?(?:ruby|color|size|speed)[^>]*>')
CMD_MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
NAME_MACRO = re.compile('#Name\\[(\\d+)\\]')
HERO = 'カルディア'

def clean(t):
    t = NAME_MACRO.sub(HERO, t)
    t = CMD_MACRO.sub('', t)
    t = t.replace('\r\n', '\n').replace('\r', '\n')
    t = re.sub('\\\\n', '', t)
    t = TAG.sub('', t)
    t = t.replace('\u3000', ' ').strip()
    return t

def str_at(d, p):
    n = len(d)
    if not 0 < p < n - 16 or struct.unpack_from('<I', d, p)[0] != 0:
        return None
    if struct.unpack_from('<I', d, p + 8)[0] != 1:
        return None
    L = struct.unpack_from('<I', d, p + 12)[0]
    if not 4 <= L <= 8000 or L % 4 or p + 16 + L > n:
        return None
    try:
        s = d[p + 16:p + 16 + L].rstrip(b'\x00').decode('utf-8')
    except UnicodeDecodeError:
        return None
    return s or None

def code_start(d, code_end):
    """CODE 起点：0x40..0x2000 内第一个能一路步进到 codeEnd（±16）的位置。
    上限不能写 0x400 —— 有的构建头部表格更长（ピオフィオーレ -ricordo- 的起点在 0x60c）。"""
    u = lambda o: struct.unpack_from('<I', d, o)[0]

    def ok(i):
        if i + 16 > code_end:
            return False
        pre, op, n, ln = (u(i), u(i + 4), u(i + 8), u(i + 12))
        return pre in (0, 1) and 16 <= ln <= 20000 and (ln % 4 == 0) and (i + ln <= code_end) and (n <= 64)
    for s in range(64, 8192, 4):
        if not ok(s):
            continue
        j, c = (s, 0)
        while ok(j) and c < 300000:
            j += u(j + 12)
            c += 1
        if code_end - j <= 16:
            return s
    return None

def norm(s):
    """归一化：去空白 + 去引号。本作同一句常有「带主角名 / 不带主角名」两版
    （`「いいから来い！フラン、カルディア！！」` vs `「いいから来い！」`），
    去引号后互为子串 ⇒ 可被判为同句变体。"""
    return re.sub('[\\s\\u3000「」『』' + HERO + ']', '', s)

def same(a, b):
    """两条文本记录是否「同一句的变体」（结构判据，不看语感）：
    归一化后相等 / 互为子串 / 前 15 字相同（措辞略有出入）。"""
    n, m = (norm(a), norm(b))
    if min(len(n), len(m)) < 6:
        return n == m
    if not n or not m:
        n = re.sub('[\\s\\u3000「」『』]', '', a)
        m = re.sub('[\\s\\u3000「」『』]', '', b)
        return bool(n) and n == m
    if n == m or n in m or m in n:
        return True
    return len(n) > 15 and len(m) > 15 and (n[:15] == m[:15])

def dedup(recs, min_ratio=0.0):
    """框内逐条去重：命中 same() ⇒ 只留较长者。
    `min_ratio`：要求较短者长度 ≥ 较长者 × 该比例才允许合并 —— 防止**框内续写片段**
    （如 `\u3000言ってくれた」` 恰好是前一片段的子串）被当成变体吞掉。"""
    keep = []
    for s in recs:
        for k, t in enumerate(keep):
            if min_ratio:
                a, b = (len(norm(s)), len(norm(t)))
                if min(a, b) < max(a, b) * min_ratio:
                    continue
            if same(s, t):
                if len(s) > len(t):
                    keep[k] = s
                break
        else:
            keep.append(s)
    return keep

def sim(a, b):
    """两段文本的相似度（归一化后 SequenceMatcher）；用于识别「同一句的 A/B 版」——
    差异仅在 `#Color` / 括号一处时 ratio ≥ 0.9，真正的不同句远低于此。"""
    n, m = (norm(a), norm(b))
    if not n or not m:
        return 0.0
    return difflib.SequenceMatcher(None, n, m).ratio()

def near_same(a, b):
    """「几乎逐字相同」：相似度 ≥0.9 **且改动量很小**（≤2 字 或 ≤8% 长度）。
    只放宽到这一档、不再放宽到「任意 0.9」——因为同一串**整体平移**一位时相似度也 ~0.9，
    但改动量是成块的（数十字），必须排除（实测会把 A 套尾片 + B 套全句拼成一行）。"""
    na, nb = (norm(a), norm(b))
    if min(len(na), len(nb)) < 6:
        return na == nb
    sm = difflib.SequenceMatcher(None, na, nb)
    if sm.ratio() < 0.9:
        return False
    changed = sum((max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal'))
    return changed <= max(2, int(0.08 * max(len(na), len(nb))))

def paired_ok(g0, g, f0, f1):
    """两套是否「同一句的变体」：same()（去空白/引号/主角名后相等、互为子串、前 15 字相同）
    或 near_same()（几乎逐字相同）。首片段参数保留用于将来更严的排版对照。"""
    return same(g0, g) or near_same(g0, g)

def slots_ok(slots, groups):
    """变体槽判据的兜底：每套都含空槽，且**首个非空片段在各套中的位置相同**（对照排版），
    且各套拼接后相似度 ≥0.45 ⇒ 认为是同一句的 A/B 版。
    「位置相同」这一条是关键：它把「一套的上半句 / 另一套的下半句」这类**互补片段**排除掉。"""
    if not all((any((not x for x in sl)) for sl in slots)):
        return False
    offs = []
    for sl in slots:
        idx = next((i for i, x in enumerate(sl) if x), None)
        if idx is None:
            return False
        offs.append(idx)
    if len(set(offs)) != 1:
        return False
    return all((sim(groups[0], g) >= 0.45 for g in groups[1:]))

def pick_params(ps, texts):
    """一个记录的 n 个参数（`texts[k]` = 第 k 个参数解析出的正文，非正文 / 空串为 ''）：
    · 通常 n 个参数是**同一文本框的连续片段**（软换行处切开）⇒ 按序拼接；
    · 也可能**按参数位等分**成 m 套互斥变体（同一句的 A/B/C 版：带 / 不带 `#Color`、带 / 不带主角名）。
      判据是**参数级周期**：`(n-off) % p == 0`（off=0/1：有的记录第 0 个参数是句柄，不参与分套），
      且满足以下**任一结构条件**即认为各套是「同一句的变体」⇒ 只取最长的一套：
        ① 各套拼接后互为 same（去空白/引号/主角名后相等或互为子串）或相似度 ≥ 0.9；
        ② 各套的**首片段完全相同**（同一句开头、只是后半改写）；
        ③ **每一套都含空槽**（变体槽用空串占位；纯续写框不会每套都带空槽）。
      用参数级周期才不会被段内的空串 / 非正文参数打乱分组
      （例：`0x380ac n=8` = 4+4 两套，第 2 套的第 2 片为空串；`0x50260 n=7` = 1 句柄 + 3+3 两套）。"""
    n = len(ps)
    for p in range(1, n // 2 + 1):
        for off in range(0, 4):
            n2 = n - off
            if n2 < 2 or n2 % p:
                continue
            m = n2 // p
            if m < 2:
                continue
            if any(texts[:off]):
                continue
            groups, firsts, slots = ([], [], [])
            for gi in range(m):
                sl = texts[off + gi * p:off + (gi + 1) * p]
                g = ''.join(sl)
                if not g:
                    groups = None
                    break
                groups.append(g)
                firsts.append(sl[0])
                slots.append(sl)
            if not groups:
                continue
            if all((paired_ok(groups[0], g, firsts[0], fi) for g, fi in zip(groups[1:], firsts[1:]))) or (all(firsts) and len(set(firsts)) == 1) or slots_ok(slots, groups):
                return max(groups, key=len)
    return ''.join((t for t in texts if t))
QUOTED = re.compile('「[^「]*')

def collapse_pieces(t):
    """同一行里若**同一句重复排在相邻位置**（变体记录分套没吃干净时的兜底）：
    把行切成「引号块 / 非引号片段」序列后保序保留，只有**相邻两个引号块**互为 same /
    相似度 ≥0.6 时才丢掉较短的一块。引号前的叙述、块间的非引号字符一律原样保留。"""
    if t.count('「') < 2:
        return t
    segs, pos = ([], 0)
    for m in QUOTED.finditer(t):
        if m.start() > pos:
            segs.append((False, t[pos:m.start()]))
        segs.append((True, m.group(0)))
        pos = m.end()
    if pos < len(t):
        segs.append((False, t[pos:]))
    out = []
    for isq, sv in segs:
        if isq and out and out[-1][0] and (same(sv, out[-1][1]) or (min(len(norm(sv)), len(norm(out[-1][1]))) >= 12 and sim(sv, out[-1][1]) >= 0.7)):
            if len(sv) > len(out[-1][1]):
                out[-1] = (True, sv)
            continue
        out.append((isq, sv))
    return ''.join((x for _, x in out))

def click_rows(boxes):
    """一次点击（到 `0x1f4` 为止）内的若干**文本框** → 成行：
    · 任一框带 `alt` 标记（`goto(0x6)` 划出的 if/else 两支）⇒ 只留最长的一支；
    · 否则每个框各成一行（同一句的 A/B 记录已由 `dedup` 在框内合并）。"""
    boxes = [(t, a) for t, a in boxes if t]
    if not boxes:
        return []
    if any((a for _, a in boxes)):
        return [max((t for t, _ in boxes), key=len)]
    return dedup([t for t, _ in boxes])

def parse_file(path, tag):
    d = open(path, 'rb').read()
    u = lambda o: struct.unpack_from('<I', d, o)[0]
    build = d[:32].split(b'\x00')[0].decode('utf-8', 'replace')
    code_end = u(32)
    st = code_start(d, code_end)
    if st is None:
        return (build, None, 0)
    global OPT_N
    key = os.path.basename(path)
    if key in FILE_OPS:
        texts, names = FILE_OPS[key]
    else:
        texts = TEXT_OPS.get((build, tag), set())
        delta = NAME_DELTA.get((build, tag), 0)
        names = {t + delta for t in texts}
    rows = []
    boxes = []
    cur = []
    alt_next = False
    nopt = 0
    in_choice = False
    prev_text = False

    def flush():
        """收当前文本框。"""
        nonlocal cur, alt_next
        if cur:
            t = ''.join(dedup(cur, 0.5))
            if t:
                boxes.append((t, alt_next))
            cur = []
            alt_next = False

    def close_click():
        """收一次点击。"""
        nonlocal boxes
        flush()
        rows.extend((collapse_pieces(x) for x in click_rows(boxes)))
        boxes = []

    def opt_hit(op, n, i):
        """这条记录是不是选项：末参数 = `sureN`（常规），或该 op 登记为「sureN 可在任意位」。"""
        if n < 3:
            return False
        if SURE.fullmatch(str_at(d, u(i + 16 + 12 * (n - 1))) or ''):
            return True
        if op in SURE_ANY_OPS:
            return any((SURE.fullmatch(str_at(d, u(i + 16 + 12 * k)) or '') for k in range(n)))
        return False
    i = st
    while i + 16 <= code_end:
        pre, op, n, ln = (u(i), u(i + 4), u(i + 8), u(i + 12))
        if pre not in (0, 1) or ln < 16 or i + ln > code_end:
            break
        if op in LABEL_OPS:
            in_choice = False
        elif op in texts:
            in_choice = False
            tp = []
            for k in range(n):
                sv = str_at(d, u(i + 16 + 12 * k))
                tp.append(clean(sv) if sv and JP.search(sv) else '')
            if any(tp):
                cur.append(pick_params(tp, tp))
        elif op == 6:
            in_choice = False
            flush()
            if GOTO_PLAIN:
                pass
            else:
                if boxes:
                    boxes[-1] = (boxes[-1][0], True)
                alt_next = True
        elif op in names:
            in_choice = False
            flush()
        elif op == 3 and n == 4:
            in_choice = False
        elif op == 500:
            in_choice = False
            close_click()
        elif opt_hit(op, n, i):
            if in_choice or prev_text or op in OPT_ALWAYS_OPS:
                t, lab = ('', '')
                for k in range(n):
                    sv = str_at(d, u(i + 16 + 12 * k))
                    if not sv:
                        continue
                    if SURE.fullmatch(sv):
                        lab = sv
                        continue
                    if JP.search(sv):
                        t = clean(sv)
                if t:
                    key = (path, t, lab)
                    if OPT_SEEN is not None and key in OPT_SEEN:
                        in_choice = True
                    else:
                        if OPT_SEEN is not None:
                            OPT_SEEN.add(key)
                        close_click()
                        rows.append(t)
                        OPT_N += 1
                        nopt += 1
                        in_choice = True
        elif n == 2 and str_at(d, u(i + 16)) == 'switch':
            in_choice = True
            flush()
        else:
            in_choice = False
            if FLUSH_OTHERS:
                flush()
        prev_text = op in texts or op == 500
        i += ln
    close_click()
    return (build, rows, nopt)
OPT_N = 0

def main():
    rows, stat, menu = ([], {}, [])
    for root in ROOTS:
        files = sorted((f for f in os.listdir(root) if f.endswith('.DAT') and f not in SKIP_FILES))
        tag = os.path.basename(os.path.dirname(root))
        for f in files:
            build, r, nopt = parse_file(os.path.join(root, f), tag)
            if r is None:
                print('[!] 起点未定位', tag, f, file=sys.stderr)
                continue
            if r and nopt == len(r):
                menu.append('%s/%s' % (tag, f))
                continue
            key = build + ' | ' + tag
            stat.setdefault(key, [0, 0])
            stat[key][0] += 1
            stat[key][1] += len(r)
            rows.extend(r)
    n_body = len(rows)
    dict_rows = []
    for fn in ('dbDictionary_01.gbin', 'dbDictionary_02.gbin'):
        p = os.path.join(DICT_DIR, fn)
        if os.path.exists(p):
            dict_rows.extend(cr_dict.parse(p)[0])
    rows.extend(dict_rows)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('\n'.join(rows) + '\n')
    for b, (c, n) in stat.items():
        print('  %-34s files=%-4d lines=%d' % (b, c, n))
    print('其中选项 %d 条；整份剔除的菜单台本 %d 个：%s' % (OPT_N, len(menu), ' '.join(menu)))
    print('正文 %d 行 + 用語辞典 %d 条 = %d 行 -> %s' % (n_body, len(dict_rows), len(rows), OUT))
if __name__ == '__main__':
    main()
