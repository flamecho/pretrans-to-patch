# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract text from Lasting Snow (Witch/Katze) system/text_data.wbc.
.wbc = 8-byte header + zlib stream @32.  Decompressed blob is a TLV script:
  [cmd bytes] <len:u8> 00 <cp932 text of `len` bytes>  (00 = field separator)
Text boxes are length-prefixed cp932; 0x0a inside a box = in-box soft newline (merge).
We anchor on `<len:u8> 00 <SJIS-lead>` then greedily read a maximal cp932 run.
"""
import io, zlib, sys, os
SJIS_LEAD = lambda b: 129 <= b <= 159 or 224 <= b <= 239

def try_cp932(b):
    try:
        return b.decode('cp932')
    except Exception:
        return None

def is_text(s):
    return any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' or '\u3000' <= c <= '〿' for c in s))

def read_run(d, start):
    """Greedy maximal cp932+ascii(+0x0a) run from `start`."""
    j = start
    buf = bytearray()
    while j < len(d):
        b = d[j]
        if SJIS_LEAD(b):
            if j + 1 < len(d) and try_cp932(d[j:j + 2]):
                buf += d[j:j + 2]
                j += 2
                continue
            else:
                break
        elif 32 <= b <= 126:
            buf += bytes([b])
            j += 1
            continue
        elif b == 10:
            buf += b'\n'
            j += 1
            continue
        else:
            break
    return (bytes(buf), j)
EXCLUDE = {'背景・昼', '背景・夕方', '背景・夜', 'フリーSep', 'モdＮＤ＞', 'モfＯＯＤ  ＥＮＤ＞', 'モgＡＰＰＹ  ＥＮＤ＞'}

def extract(wbc_path):
    raw = open(wbc_path, 'rb').read()
    dec = zlib.decompress(raw[32:])
    lines = []
    seen = set()
    i = 0
    n = len(dec)
    while i < n - 1:
        b0 = dec[i]
        start = None
        if 4 <= b0 <= 250:
            if i + 2 < n and SJIS_LEAD(dec[i + 2]) and (dec[i + 1] == 0):
                start = i + 2
            elif i + 1 < n and SJIS_LEAD(dec[i + 1]):
                start = i + 1
        if start is not None:
            run, jend = read_run(dec, start)
            s = try_cp932(run)
            if s is not None and is_text(s):
                s = s.replace('\n', '')
                if s in EXCLUDE:
                    i = jend
                    continue
                if s not in seen:
                    seen.add(s)
                    lines.append(s)
                i = jend
                continue
        i += 1
    return lines
if __name__ == '__main__':
    wbc = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else None
    lines = extract(wbc)
    print('extracted lines:', len(lines), file=sys.stderr)
    if out:
        with io.open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
            for ln in lines:
                f.write(ln + '\n')
        print('written:', out, file=sys.stderr)
    else:
        for ln in lines[:30]:
            print(ln)
