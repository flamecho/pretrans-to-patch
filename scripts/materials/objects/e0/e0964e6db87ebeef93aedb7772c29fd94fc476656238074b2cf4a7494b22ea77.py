# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extractor for 遥かなる時空の中で4 (PSP, Koei / Ruby Party).

Container & tables (all inside `PSP_GAME/USRDIR/DATA.BIN`, a CDAR archive):
  * entry 2512  -> the whole event script (4.1 MB of bytecode)
  * entry 4418  -> two string tables:
      - word/variable table : base 900,  stride 54  -> [name 20B][reading 20B][14B]
        `0x25 <u16 id>` in the script inserts words[id].name
        (verified: 4=那岐 22=一ノ姫 435=龍神 770=中つ国 1026=顕)
      - address matrix      : base 108244, 16-byte cells, 12 columns
        M[row][col] = how the person of `row` calls the person of `col`
        row0 = protagonist (葦原千尋), rows 1..8 = 風早 / アシュヴィン / サザキ /
        那岐 / 布都彦 / 柊 / 遠夜 / 塔矢;  diagonal = self reference (私/俺/オレ/僕)

Script bytecode (reverse-engineered 2026-09-30, game-verified):
    0x20 <u8 len> <bytes>   append text (see decode_text)
    0x25 <u16 id>           insert word-table entry `id`
    0x5d 00 00              line break inside the same message (joined)
    0x5d 08 00 5b <u16>     message header: speaker row = u16 - 0x0248
    0x5d 0a/0b/09 00 5b ..  rest of the message header (ignored)
    0x5d 07 00              ruby separator -> drop name + reading
    0x5d 14 00 5b <u16>     insert how the speaker addresses (u16 - 0x0248)
    0x5d 01/02/03/04/05/06 00   end of message -> emit one line
    0x47 <u16>              message/speaker tag; `0x20 <name> 0x47 ..` is an
                            inline speaker label -> dropped (no name prefix)
    other bytes             skipped

Text encoding: kanji / voiced kana are ordinary 2-byte Shift-JIS; plain
hiragana are stored as single-byte JIS X0201 katakana (0xA1-0xDF) and drawn
with a hiragana font page.  Byte 0xA0 is the game's own glyph for "…".
"""
import os
import re
import sys
import unicodedata
PLACEHOLDER = '〓'
PROTAGONIST = '千尋'
HW = '。「」、・ヲァィゥェォャュョッーアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン゛゜'
HW2KANA = {161 + i: ch for i, ch in enumerate(HW)}
RE_BAD_ASCII = re.compile('[A-Za-z0-9\\\\\\[\\]{}~^|`_#<>&*@$%+=/]')
RE_ASCII = re.compile('[A-Za-z0-9]')
RE_DEV = re.compile('[\\u309b\\u309c]')
RE_FWALNUM = re.compile('[０-９Ａ-Ｚａ-ｚ]')
RE_DEBUGWORD = re.compile('モノローグ|デバッグ|スチル|フキダシ|ＣＢＵ|シネスコ|登場します|揺れます|セピア|記憶干渉|顔表示|ワープ退場|人物消去')
RE_DEBUGLINE = re.compile('テスト[０-９]*です。?$|^テスト[０-９]$|テスト終了|テストを終了|関連のテスト|^天秤$|天秤(?:表示|消去|失敗|オン|オフ|コマンド)|消去$|^選択肢$|選択肢[０-９]')
RE_EXPR_ONLY = re.compile('^(?:通常|笑顔|怒り|驚き|照れ|困り|真剣|本気|優しい|不快|悲しい|泣き|真面目|デフォルト)[０-９]*$')
_NAMES = '那岐|千尋|風早|アシュヴィン|サザキ|布都彦|柊|遠夜|塔矢|里仲|翡翠|岩長|翁|土蜘蛛|芦屋|多史|忍人'
RE_EXPR_TAG = re.compile('^(?:%s)(?:顔)?(?:通常|笑顔|怒り|驚き|照れ|困り|真剣|本気|優しい|不快|悲しい|泣き|真面目)$' % _NAMES)
RE_TRAILDIGIT = re.compile('[０-９]$')
RE_TAKU = re.compile('[０-９]択')
RE_CWLABEL = re.compile('^[ＣＷ]')
RE_VARDUMP = re.compile('^現在の変数|^[０-９]です$|^[０-９]が出ました$|^別のファイルから飛んできました|^オープニング[Ａ-Ｚ]$|^神の声を聞く主人公[Ａ-Ｚ]$')
RE_SCENEPRFX = re.compile('^シーン[０-９]+')
RE_JP = re.compile('[ぁ-ゟ一-鿿゠-ヿ]')
RE_JP_PUNCT = re.compile('^[\u3000-〿・ー！-･‐-※]+$')
FONT_REMAP = {'＄': '！？', '￠': '！！', '￡': '？！'}
WORD_BASE, WORD_STRIDE, WORD_NAME = (900, 54, 20)
MATRIX_BASE, MATRIX_CELL, MATRIX_COLS, MATRIX_ROWS = (108244, 16, 12, 9)
CHAR_BASE = 584

def decode_text(data):
    """Shift-JIS aware decode; 0xA1-0xDF -> hiragana, 0xA0 -> '…'."""
    out = []
    i, n = (0, len(data))
    while i < n:
        b = data[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                try:
                    out.append(data[i:i + 2].decode('cp932'))
                except Exception:
                    out.append('�')
                i += 2
            else:
                i += 1
        elif b == 160:
            out.append('…')
            i += 1
        elif 161 <= b <= 223:
            k = HW2KANA.get(b)
            if k and 12449 <= ord(k) <= 12534:
                out.append(chr(ord(k) - 96))
            elif k:
                out.append(k)
            i += 1
        elif 32 <= b < 127:
            out.append(chr(b))
            i += 1
        else:
            i += 1
    return ''.join(out)

def clean(t):
    t = ''.join((FONT_REMAP.get(c, c) for c in t))
    return t.replace('（' + PROTAGONIST + '）', PROTAGONIST)

def _valid(t):
    if not t or '�' in t:
        return None
    if RE_BAD_ASCII.search(t):
        return None
    if RE_JP.search(t) is None and RE_JP_PUNCT.search(t) is None:
        return None
    return t

class Tables:

    def __init__(self, blob):
        self.blob = blob
        self.words = {}
        for i in range((len(blob) - WORD_BASE) // WORD_STRIDE):
            o = WORD_BASE + WORD_STRIDE * i
            name = clean(decode_text(blob[o:o + WORD_NAME].split(b'\x00')[0]))
            if name:
                self.words[i] = name
        self.matrix = []
        for r in range(MATRIX_ROWS):
            row = []
            for c in range(MATRIX_COLS):
                o = MATRIX_BASE + (r * MATRIX_COLS + c) * MATRIX_CELL
                cell = blob[o:o + MATRIX_CELL].split(b'\x00')[0]
                row.append(clean(decode_text(cell)))
            self.matrix.append(row)

    def addr(self, speaker, col):
        """How `speaker` (row) calls `col`.  Falls back to the word table."""
        if 0 <= speaker < len(self.matrix) and 0 <= col < MATRIX_COLS:
            nm = self.matrix[speaker][col]
            if nm:
                return nm
        return self.words.get(col, PLACEHOLDER)

def parse_messages(blob, tables, with_offsets=False):
    n = len(blob)
    DEBUG_LO = 1523000
    DEBUG_HI = 1628400
    out, cur = ([], [])
    offs = []
    msg_start = 0
    i = 0
    speaker = 0
    names_in_line = 0

    def flush(end_off):
        s = ''.join(cur).strip()
        if len(s) >= 2 and s[0] == '゛' and (s[-1] == '゜'):
            s = s[1:-1].strip()
        s = RE_SCENEPRFX.sub('', s).strip()
        if s and s != PLACEHOLDER and (not RE_ASCII.search(s)) and (not DEBUG_LO <= msg_start < DEBUG_HI) and (not RE_DEBUGWORD.search(s)) and (not RE_DEBUGLINE.search(s)) and (not RE_EXPR_ONLY.match(s)) and (not RE_EXPR_TAG.match(s)) and (not RE_TRAILDIGIT.search(s)) and (not RE_TAKU.search(s)) and (not RE_CWLABEL.match(s)) and (not RE_VARDUMP.search(s)) and (len(RE_FWALNUM.findall(s)) < 2) and (names_in_line < 3):
            out.append(s)
            offs.append((msg_start, end_off))
        cur.clear()
    while i < n:
        c = blob[i]
        if c == 32 and i + 2 <= n:
            L = blob[i + 1]
            if 1 <= L <= 600 and i + 2 + L <= n:
                t = _valid(decode_text(blob[i + 2:i + 2 + L]))
                if t is not None:
                    j = i + 2 + L
                    if j + 3 <= n and blob[j] == 71 and (blob[j + 2] == 0):
                        i = j + 3
                        continue
                    if not cur:
                        msg_start = i
                    cur.append(t)
                    i = j
                    continue
        if c == 37 and i + 3 <= n:
            vid = blob[i + 1] | blob[i + 2] << 8
            if vid in tables.words:
                cur.append(tables.words[vid])
                i += 3
                continue
        if c == 93 and i + 3 <= n and (blob[i + 2] == 0):
            xx = blob[i + 1]
            if xx == 0:
                i += 3
                continue
            if xx == 7:
                cur.clear()
                i += 3
                if i + 2 <= n and blob[i] == 32 and (2 <= blob[i + 1] <= 600) and (i + 2 + blob[i + 1] <= n):
                    i += 2 + blob[i + 1]
                continue
            if xx == 8:
                if cur:
                    flush(i)
                    names_in_line = 0
                if i + 6 <= n and blob[i + 3] == 91:
                    speaker = (blob[i + 4] | blob[i + 5] << 8) - CHAR_BASE
                    i += 6
                else:
                    i += 3
                continue
            if xx == 20:
                if i + 6 <= n and blob[i + 3] == 91:
                    col = (blob[i + 4] | blob[i + 5] << 8) - CHAR_BASE
                    nm = tables.addr(speaker, col)
                    if nm and (not cur or cur[-1] != nm):
                        cur.append(nm)
                        names_in_line += 1
                    i += 6
                else:
                    i += 3
                continue
            if xx in (9, 10, 11, 15, 16, 19, 22):
                i += 3
                if i + 3 <= n and blob[i] == 91:
                    i += 3
                continue
            if xx == 6:
                if cur:
                    flush(i)
                    names_in_line = 0
                i += 3
                if i + 2 <= n and blob[i] == 32:
                    L = blob[i + 1]
                    if 1 <= L <= 600 and i + 2 + L <= n:
                        i += 2 + L
                continue
            if xx in (1, 2, 3, 4, 5):
                flush(i)
                names_in_line = 0
                i += 3
                continue
            i += 3
            continue
        if c == 91 and i + 3 <= n:
            i += 3
            continue
        i += 1
    flush(i)
    if with_offsets:
        return (out, offs)
    return out

def main():
    cdar_path = sys.argv[1]
    out_path = sys.argv[2]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from cdar import CDAR
    arc = CDAR(cdar_path)
    tables = Tables(arc.data(4418))
    lines = parse_messages(arc.data(2512), tables)
    with open(out_path, 'w', encoding='utf-8-sig') as f:
        for ln in lines:
            f.write(ln + '\n')
    print('words=%d lines=%d -> %s' % (len(tables.words), len(lines), out_path))
if __name__ == '__main__':
    main()
