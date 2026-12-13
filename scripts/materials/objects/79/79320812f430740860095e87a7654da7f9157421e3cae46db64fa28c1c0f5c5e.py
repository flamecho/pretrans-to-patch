# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""srxfd_extract.py —— スカーレッドライダーゼクス STARDUST LOVERS (PSP)
Rejet ADV `PACK` 容器 ＋ `YOX` 字节码脚本（明文 CP932 串池）。

链路：image.bin(PACK) → USRDIR 条目 → *.SCE(YOX) → 串池 → 一次点击 = 一行
用法：
  python tools/srxfd_extract.py unpack <image.bin> <outdir>
  python tools/srxfd_extract.py text   <outdir> <out.txt>
"""
import os
import re
import struct
import sys

def unpack(path, outdir):
    f = open(path, 'rb')
    head = f.read(16)
    assert head[:4] == b'PACK', head[:8]
    cnt = struct.unpack_from('<I', head, 4)[0]
    hdr = head + f.read(12 + cnt * 144 - 16)
    os.makedirs(outdir, exist_ok=True)
    n = 0
    for i in range(cnt):
        o = 12 + i * 144
        off, size = struct.unpack_from('<II', hdr, o + 8)
        name = hdr[o + 16:o + 144].split(b'\x00')[0].decode('cp932')
        p = os.path.join(outdir, name.replace('/', '_'))
        f.seek(off)
        with open(p, 'wb') as g:
            g.write(f.read(size))
        n += 1
    print('unpacked', n, 'files ->', outdir)

def _valid_cp932(b):
    """整串能否按 CP932（含半角片假名）线性解完。"""
    i, n = (0, len(b))
    while i < n:
        c = b[i]
        if 32 <= c <= 126 or 161 <= c <= 223:
            i += 1
        elif 129 <= c <= 159 or 224 <= c <= 239:
            if i + 1 >= n:
                return False
            t = b[i + 1]
            if not (64 <= t <= 252 and t != 127):
                return False
            i += 2
        else:
            return False
    return True

def pool_of(d):
    """YOX 文件尾部是连续 NUL 分隔的明文串池 ⇒ 取「到文件尾为止的最长合法后缀」。"""
    segs = d.split(b'\x00')
    k = len(segs)
    while k > 0 and (_valid_cp932(segs[k - 1]) or not segs[k - 1]):
        k -= 1
    return [s for s in segs[k:]]
RE_CODE = re.compile('@[A-Za-z][0-9A-Za-z]*')
PROTAG_FAMILY = '麻黄'
PROTAG_GIVEN = 'アキラ'

def clean(t):
    t = t.replace('\r', '').replace('\n', '')
    t = t.replace('@Vs00', PROTAG_FAMILY).replace('@Vs01', PROTAG_GIVEN)
    t = t.replace('@L', '')
    t = RE_CODE.sub('', t)
    t = t.replace('@', '')
    t = ''.join((ch for ch in t if ch >= ' ' and ch != '\x7f'))
    return t.strip()
STORY = ['SRXFD_01_010', 'SRXFD_01_020', 'SRXFD_01_020_HIJIRI', 'SRXFD_01_020_HIRO', 'SRXFD_01_020_KAZUKI', 'SRXFD_01_020_TAKUTO', 'SRXFD_01_020_YOUSUKE', 'SRXFD_01_020_YUJI', 'SRXFD_01_030', 'SRXFD_01_040', 'SRXFD_01_040_HIJIRI', 'SRXFD_01_040_HIRO', 'SRXFD_01_040_KAZUKI', 'SRXFD_01_040_SOICHIRO', 'SRXFD_01_040_TAKUTO', 'SRXFD_01_040_YOUSUKE', 'SRXFD_01_040_YUJI', 'SRXFD_02_010', 'SRXFD_02_020', 'SRXFD_02_020_GOMAKASHI', 'SRXFD_02_020_JIKAN_AMAKASU', 'SRXFD_02_020_JIKAN_OTHER', 'SRXFD_02_020_MIMAWARI', 'SRXFD_02_020_YOFUKASHI', 'SRXFD_02_030', 'SRXFD_02_040', 'SRXFD_02_050', 'SRXFD_03_010', 'SRXFD_03_020', 'SRXFD_03_020_GRUNBACH', 'SRXFD_03_020_HIJIRI', 'SRXFD_03_020_HIRO', 'SRXFD_03_020_KAZUKI', 'SRXFD_03_020_SOICHIRO', 'SRXFD_03_020_SUBSTANCE', 'SRXFD_03_020_TAKT', 'SRXFD_03_020_YOSUKE', 'SRXFD_03_020_YUJI', 'SRXFD_03_030_HIJIRI', 'SRXFD_03_030_HIRO', 'SRXFD_03_030_KAZUKI', 'SRXFD_03_030_SOICHIRO', 'SRXFD_03_030_SUBSTANCE', 'SRXFD_03_030_TAKT', 'SRXFD_03_030_YOSUKE', 'SRXFD_03_030_YUJI', 'SRXFD_03_040', 'TR_01_CM_000', 'TR_01_CM_009', 'TR_01_CM_010_C', 'TR_01_CM_010_HIRO', 'TR_01_CM_010_KAZUKI', 'TR_01_CM_010_TAKUTO', 'TR_01_CM_010_YOUSUKE', 'TR_01_CM_010_YUJI', 'TR_01_CM_Z_01', 'TR_01_CM_Z_02', 'TR_01_CM_Z_99', 'SRXFD_ED_01', 'SRXFD_ED_02', 'SRXFD_ED_03', 'SRXFD_ED_04', 'SRXFD_ED_05', 'SRXFD_ED_06', 'SRXFD_ED_07', 'SRXFD_ED_08', 'SRXFD_ED_09', 'SRXFD_ED_10']

def file_text(path):
    d = open(path, 'rb').read()
    if d[:3] != b'YOX':
        return []
    out = []
    for s in pool_of(d):
        if b'@I' not in s:
            continue
        t = clean(s.decode('cp932', 'replace'))
        if t:
            out.append(t)
    return out

def build_text(imgdir, out):
    lines = []
    for name in STORY:
        p = os.path.join(imgdir, 'SCRIPT_GAME_%s.SCE' % name)
        if not os.path.exists(p):
            print('MISSING', p)
            continue
        got = file_text(p)
        print('%-26s %5d' % (name, len(got)))
        lines.extend(got)
    p = os.path.join(imgdir, 'SCRIPT_LIB_SELECT_SPECIAL_LV.SCE')
    if os.path.exists(p):
        seen = []
        for s in pool_of(open(p, 'rb').read()):
            if b'@I' not in s:
                continue
            for part in re.split('@L', s.decode('cp932', 'replace')):
                t = clean(part)
                if t and t not in seen:
                    seen.append(t)
        print('%-26s %5d' % ('SELECT_SPECIAL_LV', len(seen)))
        lines.extend(seen)
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('total lines', len(lines))
if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'unpack':
        unpack(sys.argv[2], sys.argv[3])
    elif cmd == 'text':
        build_text(sys.argv[2], sys.argv[3])
