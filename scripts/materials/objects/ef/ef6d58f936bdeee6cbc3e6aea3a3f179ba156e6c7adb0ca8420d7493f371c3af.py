"""カレイドイヴ (PSV / PCSG00520) HuneX 脚本文本提取器"""
import _ptp_source_config_e4007157ff as _ptp_config
import struct, io, re, sys, os
DATA = _ptp_config.value('input_7181563cda')
HERO_SURNAME = '葉山'
HERO_GIVEN = '翼'

def mzx0(data, inlen, exlen, xorff=True):
    key = 255
    out = bytearray()
    ring = [b'\xff\xff'] * 64 if xorff else [b'\x00\x00'] * 64
    rw = 0
    f = io.BytesIO(data)
    cl = 0
    last = b'\xff\xff' if xorff else b'\x00\x00'
    while len(out) < exlen:
        if f.tell() >= inlen:
            break
        if cl <= 0:
            cl = 4096
            last = b'\xff\xff' if xorff else b'\x00\x00'
        fl = f.read(1)[0]
        cl -= 1 if fl & 3 == 2 else fl // 4 + 1
        if fl & 3 == 0:
            out += last * (fl // 4 + 1)
        elif fl & 3 == 1:
            k = 2 * (f.read(1)[0] + 1)
            for _ in range(fl // 4 + 1):
                last = bytes(out[len(out) - k:len(out) - k + 2])
                out += last
        elif fl & 3 == 2:
            last = ring[fl // 4]
            out += last
        else:
            for _ in range(fl // 4 + 1):
                b = f.read(2)
                b = bytes((x ^ key for x in b)) if xorff else b
                last = bytes(b)
                ring[rw] = last
                rw = (rw + 1) % 64
                out += last
    del out[exlen:]
    return bytes(out)

def gen(b):
    ol, oh, ss, sl = struct.unpack('<HHHH', b)
    off = 2048 * ((oh & 61440) << 4 | ol)
    size = 2048 * ss if sl == 0 else 2048 * (ss - 1) & 4294901760 | sl
    return (off, size)

def load_scripts():
    h = open(DATA + 'allscr.hed', 'rb').read()
    m = open(DATA + 'allscr.mrg', 'rb').read()
    names = []
    i = 0
    while i + 32 <= len(m):
        r = m[i:i + 32]
        if r[30:32] == b'\r\n':
            names.append(r[:30].rstrip(b'\x00').decode('cp932', 'replace'))
            i += 32
        else:
            break
    out = []
    for k in range(len(h) // 8):
        off, size = gen(h[k * 8:k * 8 + 8])
        if m[off:off + 4] == b'MZX0':
            sig, exlen = struct.unpack('<LL', m[off:off + 8])
            txt = mzx0(m[off + 8:off + size], size - 8, exlen).decode('cp932', 'replace')
            out.append((names[len(out)], txt))
    return out
EFF = re.compile('@[whe]\\d*')

def clean(t):
    t = t.replace('＊Ａ', HERO_SURNAME).replace('＊Ｂ', HERO_GIVEN)
    t = EFF.sub('', t)
    t = t.replace('^', '')
    return t

def extract():
    lines = []
    for nm, tx in load_scripts():
        if '_EVCG_' in nm or nm == 'TEST_SCRIPT':
            continue
        buf = ''
        toks = tx.split(';')
        for tok in toks:
            tok = tok.strip()
            if not tok.startswith('_'):
                continue
            mm = re.match('^_([A-Za-z0-9]+)\\(', tok)
            if not mm:
                continue
            cmd = mm.group(1)
            args = tok[mm.end():].rstrip(')')
            if cmd.startswith('ZM'):
                if buf:
                    lines.append(buf)
                    buf = ''
                segs = clean(args).split('@n')
                for k, s in enumerate(segs):
                    buf += s
                    if k < len(segs) - 1:
                        if buf != '':
                            lines.append(buf)
                        buf = ''
            elif cmd == 'MSAD':
                segs = clean(args).split('@n')
                for k, s in enumerate(segs):
                    buf += s
                    if k < len(segs) - 1:
                        if buf != '':
                            lines.append(buf)
                        buf = ''
            elif cmd == 'SELR':
                if buf:
                    lines.append(buf)
                    buf = ''
                if ',' in args:
                    lines.append(args.split(',', 1)[1])
                else:
                    lines.append(args)
            elif cmd == 'LVSV':
                if buf:
                    lines.append(buf)
                    buf = ''
                lines.append(args)
        if buf:
            lines.append(buf)
    return lines
if __name__ == '__main__':
    lines = extract()
    print('total lines', len(lines))
    outp = sys.argv[1] if len(sys.argv) > 1 else _ptp_config.value('input_d2f78e3a65')
    with open(outp, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('written', outp)
    for l in lines[:16]:
        print('  ', l)
    print('...')
    for l in lines[-8:]:
        print('  ', l)
