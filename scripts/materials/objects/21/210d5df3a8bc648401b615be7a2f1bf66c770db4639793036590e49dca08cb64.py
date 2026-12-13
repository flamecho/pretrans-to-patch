"""Extractor for 遥かなる時空の中で3 運命の迷宮 (PSP, Koei / Ruby Party).

Container : PSP_GAME/USRDIR/DATA.BIN  -> CDAR.  NOTE: the entry table starts
            immediately at 16 + 4*count (0x86BC), with *no* 0x10 alignment;
            the shared tools/cdar.py assumes alignment and mis-parses this file
            -> hence the local cdar2.py.
  entry 3099 -> main event script  (bytecode; 0x7f-padded first 0x52000 bytes)
  entry 7191 -> system / menu / help text (same bytecode dialect)
  entry 8136 -> word / variable table  ([name\x00\x00 reading\x00\x00] records)
  entry 5462 -> address matrix M[24][24] at 0xbe30, 16-byte cells
                 M[row][col] = how the person of `row` addresses `col`
                 col 0 = protagonist (春日望美); diagonal = self reference
                 row 0 = protagonist; rows 1..23 = 将臣 九郎 ヒノエ 弁慶 譲
                 景時 敦盛 リズ先生 朔 白龍 銀 知盛 頼朝 政子 清盛 経正
                 忠度 惟盛 二位ノ尼 安徳帝 法皇 泰衡 秀衡

Bytecode (reverse-engineered 2026-10-01, game-verified):
  0x20 <u8 len> <bytes>     append text to the current message
  0x25 <u16 id>             insert word-table entry
  0x5d 00 00                line break inside the same message (joined)
  0x5d 0d 00 5b XX 00       message header: speaker row = XX - 0x15
  0x5d 0e 00 5b <u16>       message header (ignored)
  0x5d 0c/1b/1d/22 00 5b .. ignored header-ish
  0x5d 17 00 5b XX 00       insert address form M[speaker][XX - 0x15]
  0x5d 01/02/03/04/05/06 00 end of message -> flush one output line
                            (0x04 specifically closes a choice option)
  0x47 XX 00                message tag (skipped)
  other bytes               skipped

Text encoding: identical to 遥か4 -- ordinary 2-byte Shift-JIS for kanji and
voiced kana; plain hiragana are single-byte JIS X0201 katakana (0xA1-0xDF)
drawn from a hiragana font page; 0xA0 is the game's own glyph for '…'.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cdar2 import CDAR
DATA = _ptp_config.value('input_65a809bdd8')
SCRIPT_IDX = 3099
SYSTEM_IDX = 7191
WORD_IDX = 8136
MATRIX_IDX = 5462
OUT_DIR = _ptp_config.value('input_9af4780a7d')
PLACEHOLDER = '〓'
PROTAGONIST = '望美'
SURNAME = '春日'
HW = '。「」、・ヲァィゥェォャュョッーアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン゛゜'
HW2KANA = {161 + i: ch for i, ch in enumerate(HW)}
MATRIX_BASE, MATRIX_CELL, MATRIX_COLS, MATRIX_ROWS = (48688, 16, 24, 24)
SPEAKER_BASE = 21
FONT_REMAP = {'＄': '！？', '￠': '！！', '￡': '？！'}
ICON_SLOTS = [chr(c) for c in range(1040, 1072)] + [chr(c) for c in range(1072, 1104)] + ['Ё', 'ё']

def _is_lead(b):
    return 129 <= b <= 159 or 224 <= b <= 239

def _is_trail(b):
    return 64 <= b <= 126 or 128 <= b <= 252

def decode_strict(data):
    """Decode; return None if any byte is not a legal text byte."""
    out = []
    i, n = (0, len(data))
    while i < n:
        b = data[i]
        if _is_lead(b):
            if i + 1 >= n or not _is_trail(data[i + 1]):
                return None
            try:
                out.append(data[i:i + 2].decode('cp932'))
            except Exception:
                return None
            i += 2
        elif b == 160:
            out.append('…')
            i += 1
        elif 161 <= b <= 223:
            k = HW2KANA[b]
            out.append(chr(ord(k) - 96) if 12449 <= ord(k) <= 12534 else k)
            i += 1
        elif 32 <= b < 127:
            out.append(chr(b))
            i += 1
        else:
            return None
    return ''.join(out)

def decode_text(data):
    """Lenient decode (used for table strings)."""
    out = []
    i, n = (0, len(data))
    while i < n:
        b = data[i]
        if _is_lead(b):
            if i + 1 < n:
                try:
                    out.append(data[i:i + 2].decode('cp932'))
                except Exception:
                    pass
                i += 2
            else:
                i += 1
        elif b == 160:
            out.append('…')
            i += 1
        elif 161 <= b <= 223:
            k = HW2KANA[b]
            out.append(chr(ord(k) - 96) if 12449 <= ord(k) <= 12534 else k)
            i += 1
        elif 32 <= b < 127:
            out.append(chr(b))
            i += 1
        else:
            i += 1
    return ''.join(out)
RE_BAD_ASCII = re.compile('[A-Za-z0-9\\\\\\[\\]{}~^|`_#<>&*@$%+=/]')
RE_JP = re.compile('[\\u3041-\\u309f\\u4e00-\\u9fff\\u30a0-\\u30ff]')
RE_JP_PUNCT = re.compile('^[\u3000-〿・ー！-･…‐-※￠-￥★☆♪♫←-⇿①-⓿Ѐ-ӿ]+$')

def _valid(t):
    if not t or '�' in t:
        return None
    if RE_BAD_ASCII.search(t):
        return None
    if RE_JP.search(t) is None and RE_JP_PUNCT.search(t) is None:
        return None
    return t

def font_remap(t):
    for k, v in FONT_REMAP.items():
        t = t.replace(k, v)
    return t

def clean(t):
    """For TABLE strings (address matrix / word table): drop the （...） runtime
    name-variable markers, e.g. （望美） -> 望美, （春日）先輩 -> 春日先輩."""
    return font_remap(t).replace('（', '').replace('）', '')

class Tables:

    def __init__(self, word_blob, matrix_blob):
        self.words = {}
        parts = word_blob.split(b'\x00')
        for pid in range(len(parts) // 4):
            nm = parts[4 * pid]
            if nm:
                self.words[pid] = clean(decode_text(nm))
        self.matrix = []
        for r in range(MATRIX_ROWS):
            row = []
            for c in range(MATRIX_COLS):
                o = MATRIX_BASE + (r * MATRIX_COLS + c) * MATRIX_CELL
                cell = matrix_blob[o:o + MATRIX_CELL].split(b'\x00')[0]
                row.append(clean(decode_text(cell)))
            self.matrix.append(row)

    def addr(self, speaker, col):
        if 0 <= speaker < MATRIX_ROWS and 0 <= col < MATRIX_COLS:
            return self.matrix[speaker][col]
        return None
ENDS = (1, 2, 3, 4, 5, 6)
HDR5B = (12, 14, 27, 29, 34)

def parse_messages(blob, tables, trace=None, star_blocks=False):
    """Walk the event bytecode; return one string per message, in stream order.

    `star_blocks` (used for the SYSTEM/menu entry): flush before every text
    record that STARTS with '☆', so each ☆ bullet of a 人物情報 profile / help
    screen becomes exactly one output line; the `5d 00 00` wraps inside one
    bullet are merged back together.  The story entry keeps the plain rule
    (one message box = one click = one line).
    """
    n = len(blob)
    out, cur = ([], [])
    i = 0
    speaker = 0
    names_in_line = 0

    def _log(i, msg):
        if trace and trace[0] <= i < trace[1]:
            print('  %08x %s  cur=%r' % (i, msg, cur))

    def flush():
        nonlocal names_in_line
        s = ''.join(cur).strip()
        s = s.replace('゛', '（').replace('゜', '）')
        s = font_remap(s)
        if s and s != PLACEHOLDER and (not RE_BAD_ASCII.search(s)):
            out.append(s)
        cur.clear()
        names_in_line = 0
    while i < n:
        c = blob[i]
        if c == 32 and i + 2 <= n:
            L = blob[i + 1]
            if 1 <= L <= 600 and i + 2 + L <= n:
                t = _valid(decode_strict(blob[i + 2:i + 2 + L]))
                if t is not None:
                    j = i + 2 + L
                    if j + 3 <= n and blob[j] == 71 and (blob[j + 2] == 0):
                        i = j + 3
                        continue
                    if star_blocks and cur and t.startswith('☆'):
                        flush()
                    cur.append(t)
                    _log(i, 'TXT %r' % t[:18])
                    i = j
                    continue
            i += 1
            continue
        if c == 37 and i + 3 <= n:
            vid = blob[i + 1] | blob[i + 2] << 8
            if vid in tables.words:
                cur.append(tables.words[vid])
                i += 3
                continue
            i += 1
            continue
        if c == 71 and i + 3 <= n and (blob[i + 2] == 0):
            i += 3
            continue
        if c == 93 and i + 3 <= n and (blob[i + 2] == 0):
            xx = blob[i + 1]
            if xx == 0:
                i += 3
                continue
            if xx == 13:
                if i + 6 <= n and blob[i + 3] == 91 and (blob[i + 5] == 0):
                    r = blob[i + 4] - SPEAKER_BASE
                    if 0 <= r < MATRIX_ROWS:
                        speaker = r
                    i += 6
                else:
                    i += 3
                continue
            if xx == 23:
                if i + 6 <= n and blob[i + 3] == 91 and (blob[i + 5] == 0):
                    nm = tables.addr(speaker, blob[i + 4] - SPEAKER_BASE)
                    if nm and (not cur or cur[-1] != nm):
                        cur.append(nm)
                        names_in_line += 1
                    i += 6
                else:
                    i += 3
                continue
            if xx in HDR5B:
                i += 6 if i + 6 <= n and blob[i + 3] == 91 else 3
                continue
            if xx in (10, 11):
                i += 3
                if i + 2 <= n and blob[i] == 32 and (1 <= blob[i + 1] <= 600) and (i + 2 + blob[i + 1] <= n):
                    i += 2 + blob[i + 1]
                continue
            if xx == 20:
                if not cur or cur[-1] != SURNAME:
                    cur.append(SURNAME)
                    names_in_line += 1
                i += 3
                continue
            if xx == 21:
                if not cur or cur[-1] != PROTAGONIST:
                    cur.append(PROTAGONIST)
                    names_in_line += 1
                i += 3
                continue
            if xx in ENDS:
                _log(i, 'END 5d %02x' % xx)
                flush()
                i += 3
                continue
            if xx == 7:
                cur.clear()
                i += 3
                for _ in range(2):
                    if i + 2 <= n and blob[i] == 32 and (1 <= blob[i + 1] <= 600) and (i + 2 + blob[i + 1] <= n):
                        i += 2 + blob[i + 1]
                continue
            i += 3
            continue
        i += 1
    flush()
    return out

def write_lines(lines, path):
    with open(path, 'w', encoding='utf-8-sig', newline='\n') as f:
        for ln in lines:
            f.write(ln + '\n')

def write_report(script, system, path):
    """List every character outside the expected Japanese set, with counts and
    example lines, so unresolved font slots are explicit (no silent dropping)."""
    import collections
    allowed = re.compile('[ぁ-ゟ゠-ヿ一-鿿\u3000-〿！-･…‐-※〓♪♥←-⇿①-⓿]')
    lines = []
    lines.append('遥かなる時空の中で3 運命の迷宮 (PSP)  --  未解析码位 / 非日文字符报告')
    lines.append('=' * 74)
    lines.append('')
    lines.append('脚本容器 : PSP_GAME/USRDIR/DATA.BIN (Koei CDAR, 8619 条目)')
    lines.append('主剧本   : entry 3099   -> 遥か3運命の迷宮_dialogue.txt')
    lines.append('系统文本 : entry 7191   -> 遥か3運命の迷宮_system.txt')
    lines.append('')
    for tag, rows in (('dialogue', script), ('system', system)):
        cnt = collections.Counter()
        ctx = collections.defaultdict(list)
        for s in rows:
            for ch in s:
                if not allowed.match(ch):
                    cnt[ch] += 1
                    if len(ctx[ch]) < 3:
                        ctx[ch].append(s)
        lines.append('## %s  (共 %d 处)' % (tag, sum(cnt.values())))
        if not cnt:
            lines.append('   （无）')
        for ch, n in cnt.most_common():
            kind = '字体替换槽(按钮图标)' if ch in ICON_SLOTS else '其他'
            lines.append('   %r  U+%04X  x%-4d  [%s]' % (ch, ord(ch), n, kind))
            for e in ctx[ch]:
                lines.append('        ...%s...' % e[:70])
        lines.append('')
    lines.append('-' * 74)
    lines.append('说明：SJIS 0x8440-0x8490（JIS X0208 西里尔块）在本作字库中被改画为')
    lines.append('      按钮/方向图标字形（А=确定 Б=取消 В=菜单 Г=地图 Е/ЪЫ=拍照 等，')
    lines.append('      由上下文判定）。字形本体位于已签名的 EBOOT 内，无法从 DATA.BIN 还原，')
    lines.append('      按规范保留原始码位，不作猜测替换。')
    lines.append('      ＄/￠/￡ 三个槽位沿用遥か4 同款映射：＄=！？ ￠=！！ ￡=？！（已替换）。')
    with open(path, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')

def filter_repeats(rows):
    """Drop table-junk lines (a 3+ char substring repeated 3+ times in a row),
    e.g. the 'ルビー・パーティルビー・パーティ…' name-index block in entry 7191.
    Applied to the SYSTEM list only -- the dialogue legitimately contains long
    runs such as '……………………。'."""
    out = []
    for s in rows:
        junk = False
        if len(s) >= 60:
            for L in (4, 5, 6, 7, 8):
                for i in range(0, min(40, len(s) - L)):
                    if s.count(s[i:i + L]) >= 3:
                        junk = True
                        break
                if junk:
                    break
        if not junk:
            out.append(s)
    return out

def main():
    arc = CDAR(DATA)
    tables = Tables(arc.data(WORD_IDX), arc.data(MATRIX_IDX))
    script = parse_messages(arc.data(SCRIPT_IDX), tables)
    system = filter_repeats(parse_messages(arc.data(SYSTEM_IDX), tables, star_blocks=True))
    os.makedirs(OUT_DIR, exist_ok=True)
    write_lines(script, os.path.join(OUT_DIR, '遥か3運命の迷宮_dialogue.txt'))
    write_lines(system, os.path.join(OUT_DIR, '遥か3運命の迷宮_system.txt'))
    write_lines(script + system, os.path.join(OUT_DIR, '遥か3運命の迷宮.txt'))
    write_report(script, system, os.path.join(OUT_DIR, '遥か3運命の迷宮_未解析码位.txt'))
    print('script lines=%d  system lines=%d  combined=%d' % (len(script), len(system), len(script) + len(system)))
if __name__ == '__main__':
    main()
