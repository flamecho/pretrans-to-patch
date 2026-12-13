"""Musketeer (PSP/5pb) .evb text decoder  -- solved 2026-10-13.

Char table (game code -> character):
  hiragana : code in [0x8181,0x81D3]  ->  SJIS = code + 0x011E   (あ=0x8182)
  katakana : sequence "ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾ
             タダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマ ミ"
             code = 0x81E1 + index, wrapping 0x8200 -> 0x8100  (i.e. i>=31 -> 0x8100+(i-31))
             tail (verified): ム=813A メ=813B モ=813C ャ=813D ヤ=813E ュ=813F ユ=8140
                              ョ=815C ラ=815E リ=815F ル=817B レ=817C ロ=817D ワ=817F
                              ン=81D7 ヴ=81D8 ー=825F
  kanji    : code = 0x8201 + (JISrow-0x30)*96 + (JIScol-0x21)   (JIS X0208, row stride 96;
             level1 rows 0x30-0x4F, level2 rows 0x50-0x74; cols 0..93, 2 pad cells/row)
  digits   : 0x8130='0' .. 0x8139='9'
  symbols  : 0x8121=！ 0x8124=… 0x8128=（ 0x8129=） 0x812C=、 0x812E=。 0x8160=？
             0x8127=々 0x8180=・ 0x8200=〜 0x8E13=―(dash)
             NOTE 0x8128/0x8129 are the ONLY bracket pair in the corpus and are
             used for the protagonist's inner monologue -> full-width （）. (user-confirmed)
Control / effect codes (not text): 0x8DD7/0x8DD8 (name/term wrapper), 0x9C00-0x9FFF
             (inline decoration), 0xFE** opcodes.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
C0 = 33281
R = 96
_KATA_SEQ = list('ァアィイゥウェエォオカガキギクグケゲコゴサザシジスズセゼソゾタダチヂッツヅテデトドナニヌネノハバパヒビピフブプヘベペホボポマミ')
KATA = {}
for _i, _ch in enumerate(_KATA_SEQ):
    _c = 33249 + _i
    if _c > 33279:
        _c = 33024 + (_i - 31)
    KATA[_c] = _ch
KATA.update({33082: 'ム', 33083: 'メ', 33084: 'モ', 33085: 'ャ', 33086: 'ヤ', 33087: 'ュ', 33115: 'ユ', 33116: 'ョ', 33117: 'ヨ', 33118: 'ラ', 33119: 'リ', 33147: 'ル', 33148: 'レ', 33149: 'ロ', 33151: 'ワ', 33239: 'ン', 33240: 'ヴ', 33241: 'ヶ', 33242: 'ヶ', 33375: 'ー', 33072: '0', 33073: '1', 33074: '2', 33075: '3', 33076: '4', 33077: '5', 33078: '6', 33079: '7', 33080: '8', 33081: '9'})
LATIN = {}
for _i in range(26):
    LATIN[33089 + _i] = chr(ord('A') + _i)
    LATIN[33121 + _i] = chr(ord('a') + _i)
KANJI_FIX = {36371: '―', 36317: '嗅', 36321: '媚', 36323: '諍', 36327: '璧', 36329: '疼', 36330: '眷', 36335: '贅'}
PUNCT = {33057: '！', 33060: '…', 33063: '々', 33064: '（', 33065: '）', 33068: '、', 33070: '。', 33120: '？', 33152: '・', 33280: '〜'}
STRIP = {36311, 36312}

def kanji(code):
    p = code - C0
    if p < 0:
        return None
    ri, ci = divmod(p, R)
    if ci >= 94:
        return None
    jr = 48 + ri if ri < 32 else 80 + (ri - 32)
    if not 33 <= jr <= 126:
        return None
    try:
        ch = bytes([jr | 128, 33 + ci | 128]).decode('euc_jp')
        return ch if len(ch) == 1 else None
    except Exception:
        return None

def hira(code):
    if 33153 <= code <= 33235:
        sj = code + 286
        try:
            return bytes([sj >> 8, sj & 255]).decode('cp932')
        except Exception:
            return None
    return None

def is_effect(code):
    if 39936 <= code <= 40959 or code in STRIP:
        return True
    if code >= 33281 and (code - 33281) % R >= 94:
        return True
    return False

def decode_char(code):
    return KATA.get(code) or LATIN.get(code) or hira(code) or KANJI_FIX.get(code) or kanji(code) or PUNCT.get(code)

def decode_stream(bs):
    """decode one message-box byte run -> list of visual lines (0x0A splits)."""
    lines = [[]]
    i, n = (0, len(bs))
    while i < n:
        b = bs[i]
        if b == 10:
            lines.append([])
            i += 1
            continue
        if 129 <= b <= 159 and i + 1 < n:
            code = b << 8 | bs[i + 1]
            i += 2
            ch = decode_char(code)
            if ch is not None:
                lines[-1].append(ch)
            elif not is_effect(code):
                lines[-1].append('〔未解析〕')
            continue
        i += 1
    return [''.join(l) for l in lines if l]
