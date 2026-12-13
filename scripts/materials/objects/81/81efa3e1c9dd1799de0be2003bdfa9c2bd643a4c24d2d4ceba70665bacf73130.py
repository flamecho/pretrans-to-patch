# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Confidential Money (PSP / Otomate 2012) `.evb` -> text.

同族：マスケティア（same MARC middleware / `.evb` / `ar999_0000.bin`）。
字符表逐字节一致（`musketeer_charset`），但成框规则不同：

  * 框尾 = `0A 00`（`0A` 是框内软换行，成行时合并）
  * 框首 = 从框尾向前反扫「连续字符码」的起点（遇非字符码即停）
  * `1D 00`        = 主角名插入（默认名 `ナタリー`，可改名）
  * `8DD7 … 8DD8`  = 強調/ルビ包裹 ⇒ 去壳留字（マスケティア 误当控制码丢弃，本作必须保留）
  * `0x1F`         = 框间分隔（同 マスケティア 的 PRE 集）
  * `0x9C00-0x9FFF`= 演出码，丢弃
"""
import sys
import os
import glob
import collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import musketeer_charset as M
NAME_MACRO = (29, 0)
WRAP_OPEN, WRAP_CLOSE = (36311, 36312)
DEFAULT_NAME = 'ナタリー'
UNRESOLVED = '〔未解析〕'
CHARSET_FIX = {36340: ':', 33061: '%', 33062: '＆', 33088: '♪', 33069: 'ー', 36333: '絆', 36336: '挨', 36337: '拶', 36319: '奢', 33243: '『', 33244: '』', 33238: '～'}

def _ch(d, i):
    """d[i:i+2] 是字符码则返回字符，否则 None。"""
    if i + 1 >= len(d) or not 129 <= d[i] <= 159:
        return None
    v = d[i] << 8 | d[i + 1]
    if v in CHARSET_FIX:
        return CHARSET_FIX[v]
    return M.decode_char(v)

def _skippable(d, i):
    """反扫时可以「跨过」的非字符单元（宏 / 包裹符）。"""
    if i + 1 >= len(d):
        return 0
    v = d[i] << 8 | d[i + 1]
    if v in (WRAP_OPEN, WRAP_CLOSE) or (d[i], d[i + 1]) == NAME_MACRO:
        return 2
    return 0

def boxes_of(data):
    """前向扫描：一个文本框 = 直到 `0A 00` 的连续字符/换行串。

    前向扫（而非从 `0A 00` 反扫）是关键：反扫时 `(0x8c,0x0a)` 会被当成字符码
    而错位一格（`（` → `戊`、`（お` → `荏疏險`），且错位会向后传染整行。
    """
    n = len(data)
    buf = []
    i = 0
    while i < n - 1:
        if data[i] == 10 and data[i + 1] == 0:
            if buf:
                yield buf
            buf = []
            i += 2
            continue
        if data[i] == 31:
            i += 1
            continue
        if data[i] == 10:
            i += 1
            continue
        s = _skippable(data, i)
        if s == 2:
            buf.append(('m', data[i:i + 2]))
            i += 2
            continue
        if 129 <= data[i] <= 159:
            buf.append(('c' if _ch(data, i) is not None else 'u', data[i:i + 2]))
            i += 2
            continue
        if buf and 32 <= data[i] <= 126:
            buf.append(('a', data[i:i + 1]))
            i += 1
            continue
        if buf and data[i] == 0:
            kind, bs = buf[-1]
            if kind == 'a':
                lastch = chr(bs[0])
            elif kind == 'm':
                lastch = ''
            else:
                lastch = _ch(bs, 0) or ''
            if len(buf) >= 3 and lastch in '。！？）」…':
                yield buf
            buf = []
            i += 1
            continue
        if buf:
            buf = []
        i += 1

def decode(tokens, name):
    out = []
    unknown = 0
    for kind, bs in tokens:
        if kind == 'm':
            if bs == bytes(NAME_MACRO):
                out.append(name)
            continue
        if kind == 'a':
            out.append(chr(bs[0]))
            continue
        if kind == 'u':
            v = bs[0] << 8 | bs[1]
            if v in CHARSET_FIX:
                out.append(CHARSET_FIX[v])
            elif not M.is_effect(v):
                unknown += 1
                out.append(UNRESOLVED)
            continue
        v = bs[0] << 8 | bs[1]
        c = CHARSET_FIX.get(v) or M.decode_char(v)
        if c is not None:
            out.append(c)
            continue
        if not M.is_effect(v):
            unknown += 1
            out.append(UNRESOLVED)
    return (''.join(out), unknown)

def _kana(s):
    return any(('ぁ' <= c <= 'ゖ' or 'ァ' <= c <= 'ヺ' or c in 'ー、。！？…「」（）' for c in s))
EXCLUDE = {'ゲームオーバー', 'リトライを押してください。', '復活するには、リトライを押してください。'}
LINE_FIX = {'（よくこんなんで仕事になってるな……たまに徹夜で書いてるみたいだけど……）ママってタフ……）': '（よくこんなんで仕事になってるな……たまに徹夜で書いてるみたいだけど……ママってタフ……）', '（広いシャワー室……大きめのベッドが二つ……））': '（広いシャワー室……大きめのベッドが二つ……）'}

def split_pages(toks):
    """按 `0x1F`（改ページ＝一次点击）把一个原始文本框切成若干页。"""
    cur = []
    for kind, bs in toks:
        if kind == 'n':
            if cur:
                yield cur
            cur = []
            continue
        cur.append((kind, bs))
    if cur:
        yield cur

def main():
    srcdir = sys.argv[1] if len(sys.argv) > 1 else 'ca000'
    dst = sys.argv[2]
    name = sys.argv[3] if len(sys.argv) > 3 else DEFAULT_NAME
    files = sorted(glob.glob(os.path.join(srcdir, 'ev*.evb')))
    rows, unresolved, dropped = ([], 0, collections.Counter())
    seen = set()
    for f in files:
        last = None
        for toks in boxes_of(open(f, 'rb').read()):
            full, unk = decode([t for t in toks if t[0] != 'n'], name)
            full = full.strip()
            if not full:
                dropped['empty'] += 1
                continue
            if unk and unk / max(1, len(full)) > 0.25:
                dropped['garbage'] += 1
                continue
            if len(full) <= 3 and (not _kana(full)):
                dropped['short-nokana'] += 1
                continue
            if full in EXCLUDE:
                dropped['system'] += 1
                continue
            if full != last:
                if full in seen:
                    dropped['dup'] += 1
                    continue
                seen.add(full)
            last = full
            for page in split_pages(toks):
                text, pu = decode(page, name)
                text = text.strip()
                if not text:
                    continue
                unresolved += pu
                rows.append(LINE_FIX.get(text, text))
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as w:
        w.write('\n'.join(rows) + '\n')
    print('files', len(files), 'lines', len(rows), 'chars', sum((len(x) for x in rows)), 'unresolved', unresolved, 'dropped', dict(dropped))
if __name__ == '__main__':
    main()
