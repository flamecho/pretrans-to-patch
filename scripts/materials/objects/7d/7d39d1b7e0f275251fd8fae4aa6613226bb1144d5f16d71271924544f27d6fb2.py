import unicodedata
HW = '。「」、・ヲァィゥェォャュョッーアイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワン゛゜'
HW2KANA = {161 + i: ch for i, ch in enumerate(HW)}

def enc_haruka(s):
    """Encode as 遥か4 stores text: kanji/symbols 2-byte SJIS, hiragana as
    single-byte JIS X0201 katakana."""
    out = bytearray()
    for ch in s:
        o = ord(ch)
        if 12353 <= o <= 12438:
            kat = chr(o + 96)
            try:
                out.append(HW.index(kat) + 161)
                continue
            except ValueError:
                pass
        elif ch in 'ー':
            out.append(176)
            continue
        out += ch.encode('cp932')
    return bytes(out)

def dec_haruka(bs):
    out = []
    i, n = (0, len(bs))
    while i < n:
        b = bs[i]
        if 129 <= b <= 159 or 224 <= b <= 239:
            if i + 1 < n:
                try:
                    out.append(bs[i:i + 2].decode('cp932'))
                except Exception:
                    out.append('�')
                i += 2
            else:
                i += 1
        elif 161 <= b <= 223:
            k = HW2KANA.get(b)
            if k and 12449 <= ord(k) <= 12534:
                out.append(chr(ord(k) - 96))
            else:
                out.append(k or '�')
            i += 1
        elif 32 <= b < 127:
            out.append(chr(b))
            i += 1
        else:
            out.append('[%02x]' % b)
            i += 1
    return ''.join(out)
