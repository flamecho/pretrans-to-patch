"""Read-only bounded binary candidate inspection: magic, entropy, strings, hex, integer windows and file-type totals. Entropy and signatures are observations, never decoder or encryption proof."""
import os, re, sys, math, struct, collections
MAXLINES = int(os.environ.get('PROBE_MAXLINES', '80'))
DEFAULT_SCAN_BYTES = 16 * 1024 * 1024
MAX_SCAN_BYTES = 64 * 1024 * 1024

def _cap(rows, top):
    top = min(top, MAXLINES)
    out = rows[:top]
    if len(rows) > top:
        out.append('... (共 %d 行，已截断；用 --top 调大)' % len(rows))
    print('\n'.join(out))

def read(p, n=None, off=0):
    with open(p, 'rb') as f:
        if off:
            f.seek(off)
        return f.read(n) if n is not None else f.read()
MAGICS = [(b'XP3\r\n  ', 'KiriKiri XP3'), (b'XP3', 'KiriKiri XP3'), (b'@UTF', 'CRI CPK'), (b'pf8', 'Artemis Engine (PFS)'), (b'ROM2', 'Kalmia8 ACTGS 容器 ROM2'), (b'SNR ', 'Kalmia8 ACTGS 脚本 SNR'), (b'TXA4', 'Kalmia8 纹理 TXA4'), (b'BUP4', 'Kalmia8 立绘 BUP4'), (b'CDAR', 'Koei CDAR'), (b'STCM2L', 'Idea Factory STCM2L'), (b'UNI2', 'CRI UNI2 (STCM2L/PS2 侧)'), (b'LIBP', 'Malie LIBP'), (b'ARC!', 'MNP (KoiGIG)'), (b'PackFile', 'BGI/Ethornell'), (b'NSAr', 'NScripter nsa'), (b'PSAR', 'PSARC'), (b'NSAC', 'NIS-NML NSAC'), (b'MZX0', 'HuneX MZX0'), (b'AFS\x00', 'CRI AFS'), (b'mrgd00', 'HuneX mrg 容器'), (b'NPA\x01', 'Nitroplus NPA'), (b'allscr', 'HuneX allscr'), (b'PFS0', 'NSP (Switch)'), (b'NCA3', 'Switch NCA3'), (b'HEAD', 'Switch XCI'), (b'NFSO', 'Switch NFS0'), (b'CRPT', 'Madoka GScript CRPT'), (b'DDP2', 'Daisy2 DDP2'), (b'DDP3', 'Daisy2 DDP3'), (b'scene', 'Siglus? (scene 片段)'), (b'Gameexe', 'SiglusEngine Gameexe.dat'), (b'SPTHEADER', 'System-NNN spt'), (b'0x78', '?'), (b'Rar!\x1a\x07\x01', 'RAR5'), (b'Rar!\x1a\x07\x00', 'RAR4'), (b'PK\x03\x04', 'ZIP'), (b"7z\xbc\xaf'\x1c", '7-Zip'), (b'\x1f\x8b', 'gzip'), (b'BZh', 'bzip2'), (b'\xfd7zXZ', 'xz'), (b'\x89PNG', 'PNG'), (b'GIM', 'PS GIM 图像'), (b'DDS ', 'DDS 图像'), (b'\xff\xd8\xff', 'JPEG'), (b'RIFF', 'RIFF (WAV/AT9-hdr)'), (b'OggS', 'Ogg'), (b'\x7fELF', 'ELF'), (b'SCE\x00', 'PSV/PSP SELF (需 self2elf)'), (b'MZ', 'PE (exe/dll)'), (b'CD001', 'ISO9660'), (b'Inno Setup Setup Data', 'Inno Setup 安装包'), (b'InstallShield', 'InstallShield 安装包')]
_TEXT_EXT = {'.png': 'PNG', '.jpg': 'JPEG', '.dds': 'DDS', '.gim': 'GIM'}

def cmd_magic(p):
    if os.path.isdir(p):
        raise ValueError('Use the tree subcommand for a directory')
    d = read(p, 1 << 20)
    rows = []
    for mg, name in MAGICS:
        i = d.find(mg)
        if i >= 0:
            rows.append('  hit @0x%-8x %-28s %s' % (i, name, mg[:12]))
    if os.path.isdir(p):
        print('(目录，用 tree 命令)')
        return
    if len(d) > 512 and d[32769:32774] == b'CD001':
        rows.append('  hit @0x8001   ISO9660 (标准偏移)')
    print('== %s  size=%d ==' % (os.path.basename(p), os.path.getsize(p)))
    print('\n'.join(rows) if rows else '  (前 1 MB 无已知魔数)')
    e = entropy_of(d[:1 << 16])
    print('  首 64 KB 熵 = %.3f  %s' % (e, 'bits per byte; compression/encryption not established'))

def entropy_of(b):
    if not b:
        return 0.0
    c = collections.Counter(b)
    n = len(b)
    return -sum((v / n * math.log2(v / n) for v in c.values()))

def cmd_entropy(p, win):
    sz = os.path.getsize(p)
    if not 1 <= win <= MAX_SCAN_BYTES:
        raise ValueError('window must be in 1..64 MiB')
    if not sz:
        print('== empty file: entropy=0 ==')
        return
    n = min(24, max(1, sz // win + 1))
    rows = []
    with open(p, 'rb') as f:
        for i in range(n):
            f.seek(min(i * (sz // n), sz - 1))
            e = entropy_of(f.read(win))
            rows.append('  @0x%-9x %.3f  %s' % (min(i * (sz // n), sz - 1), e, 'bits per byte; candidate observation only'))
    print('== %s  %d 窗口 ==' % (os.path.basename(p), n))
    _cap(rows, MAXLINES)

def _strings(p, minlen, top, off, enc, scan_bytes=DEFAULT_SCAN_BYTES):
    if not 1 <= minlen <= 4096 or top < 1 or not 1 <= scan_bytes <= MAX_SCAN_BYTES:
        raise ValueError('positive top, min in 1..4096 and scan-bytes in 1..64 MiB required')
    if enc not in {'ascii', 'cp932', 'utf16le'}:
        raise ValueError('encoding must be ascii, cp932 or utf16le')
    size = os.path.getsize(p)
    start, end = off or (0, None)
    end = size if end is None else end
    if not 0 <= start <= end <= size:
        raise ValueError('offset range must be inside file')
    length = min(end - start, scan_bytes)
    b = read(p, length, start)
    cps = re.compile(b'[\\x20-\\x7e]{%d,}' % minlen) if enc == 'ascii' else re.compile(b'(?:[\\x81-\\x9f\\xe0-\\xef][\\x40-\\xfc]){%d,}' % minlen if enc == 'cp932' else b'(?:[\\x20-\\x7e\\x00-\\xff][\\x30-\\xff]){%d,}' % minlen)
    rows, hits = [], 0
    for m in cps.finditer(b):
        hits += 1
        if len(rows) >= min(top, MAXLINES):
            continue
        s = m.group()
        try:
            s = s.decode('cp932' if enc == 'cp932' else 'utf-16-le' if enc == 'utf16le' else 'latin1')
        except Exception:
            s = repr(s)
        rows.append('  @0x%-9x %s' % (m.start() + start, s[:90]))
    print('== %s  区间 [0x%x,0x%x) 命中 %d 条（列出前 %d）==' % (os.path.basename(p), start, start + length, hits, min(top, MAXLINES)))
    if start + length < end:
        print('  范围已截断；用 --off 分窗继续，窗口边界可能截断字符串；候选扫描不证明覆盖。')
    _cap(rows, top)

def _parse_off(a):
    if not a:
        return None
    lo, _, hi = a.partition(':')
    return (int(lo, 0), int(hi, 0) if hi else None)


def cmd_jp_runs(p, top=40, off=None, scan_bytes=DEFAULT_SCAN_BYTES, min_jp=6):
    """在有界窗口中定位含日文的 CP932 候选串；不证明记录或文本覆盖。"""
    if not 1 <= top <= MAXLINES or not 1 <= scan_bytes <= MAX_SCAN_BYTES or min_jp < 1:
        raise ValueError('top/scan-bytes/min-jp outside supported bounds')
    size = os.path.getsize(p)
    start, end = off or (0, None)
    end = size if end is None else end
    if not 0 <= start <= end <= size:
        raise ValueError('offset range must be inside file')
    length = min(end - start, scan_bytes)
    data = read(p, length, start)
    pattern = re.compile(b'(?:[\x81-\x9f\xe0-\xef][\x40-\x7e\x80-\xfc]|[\x20-\x7e\xa1-\xdf])+')
    import heapq
    selected, hits = [], 0
    for match in pattern.finditer(data):
        try:
            text = match.group().decode('cp932')
        except UnicodeDecodeError:
            continue
        count = sum('ぁ' <= ch <= 'ゟ' or 'ァ' <= ch <= 'ヿ' or '一' <= ch <= '鿿' for ch in text)
        if count < min_jp:
            continue
        hits += 1
        item = (count, -(start + match.start()), text[:90])
        if len(selected) < top:
            heapq.heappush(selected, item)
        elif item[:2] > selected[0][:2]:
            heapq.heapreplace(selected, item)
    print('== %s 区间 [0x%x,0x%x) 日文候选 %d 条 ==' % (os.path.basename(p), start, start + length, hits))
    for count, negative_offset, text in sorted(selected, reverse=True):
        print('  @0x%x jp=%d %r' % (-negative_offset, count, text))
    if start + length < end:
        print('  范围已截断；用 --off 分窗继续，窗口边界可能截断字符串；候选扫描不证明覆盖。')

def cmd_hex(p, off, ln):
    if off < 0 or not 0 <= ln <= MAX_SCAN_BYTES:
        raise ValueError('nonnegative offset and len <=64 MiB required')
    b = read(p, min(ln, MAXLINES * 16), off)
    rows = []
    for i in range(0, len(b), 16):
        chunk = b[i:i + 16]
        asc = ''.join((chr(c) if 32 <= c < 127 else '.' for c in chunk))
        try:
            cp = chunk.decode('cp932', 'replace').replace('\n', '')
        except Exception:
            cp = ''
        rows.append('  %08x  %-47s  %s' % (off + i, ' '.join(('%02x' % c for c in chunk)), cp[:24]))
    print('== %s @0x%x len=%d ==' % (os.path.basename(p), off, len(b)))
    if ln > MAXLINES * 16:
        print('  输出窗口已限制为 PROBE_MAXLINES*16 字节；移动偏移继续查看。')
    _cap(rows, MAXLINES)

def cmd_u32(p, off, n):
    if off < 0 or not 1 <= n <= MAXLINES:
        raise ValueError('nonnegative offset and n in 1..PROBE_MAXLINES required')
    b = read(p, n * 4, off)
    vals = struct.unpack_from('<%dI' % n, b)
    print('== %s @0x%x ==' % (os.path.basename(p), off))
    print('  ' + ' '.join(('%08x' % v for v in vals)))
    print('  ' + ' '.join((str(v) for v in vals)))

def cmd_find(p, pat, top):
    mg = bytes.fromhex(pat.replace(' ', ''))
    if not mg or len(mg) > 4096 or not 1 <= top <= MAXLINES:
        raise ValueError('nonempty pattern <=4096 bytes and top in 1..PROBE_MAXLINES required')
    idx, tail, consumed = [], b'', 0
    with open(p, 'rb') as stream:
        while len(idx) <= top:
            chunk = stream.read(1024 * 1024)
            if not chunk:
                break
            data = tail + chunk
            base = consumed - len(tail)
            at = 0
            while len(idx) <= top:
                hit = data.find(mg, at)
                if hit < 0:
                    break
                idx.append(base + hit)
                at = hit + 1
            consumed += len(chunk)
            tail = data[-(len(mg) - 1):] if len(mg) > 1 else b''
    print('== find %s in %s ==' % (pat, os.path.basename(p)))
    print('  命中 %s%s' % (len(idx) if len(idx) <= top else '>%d' % top, '' if not idx else '  偏移: ' + ' '.join(('0x%x' % i for i in idx[:top]))))

def cmd_tree(d, top):
    cnt = collections.Counter()
    size = collections.Counter()
    nfile = 0
    nsize = 0
    for dp, dn, fn in os.walk(d):
        for f in fn:
            ext = os.path.splitext(f)[1].lower() or '(noext)'
            try:
                s = os.path.getsize(os.path.join(dp, f))
            except OSError:
                s = 0
            cnt[ext] += 1
            size[ext] += s
            nfile += 1
            nsize += s
    rows = ['  %-12s %6d 个  %10.1f MB' % (e, c, size[e] / 1048576) for e, c in cnt.most_common(top)]
    print('== %s  共 %d 文件 / %.1f MB ==' % (d, nfile, nsize / 1048576))
    _cap(rows, top)

def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return
    cmd, tgt = (a[0], a[1] if len(a) > 1 else '.')
    kw = {}
    for i, x in enumerate(a):
        if x.startswith('--'):
            kw[x[2:]] = a[i + 1] if i + 1 < len(a) and (not a[i + 1].startswith('--')) else True
    top = int(kw.get('top', 30))
    ln = int(kw.get('len', 256))
    n = int(kw.get('n', 16))
    win = int(kw.get('win', 65536))
    mn = int(kw.get('min', 6))
    off = _parse_off(kw.get('off'))
    if cmd == 'magic':
        cmd_magic(tgt)
    elif cmd == 'entropy':
        cmd_entropy(tgt, win)
    elif cmd == 'strings':
        _strings(tgt, int(kw.get('min', 4)), top, off, kw.get('enc', 'ascii'), int(kw.get('scan-bytes', DEFAULT_SCAN_BYTES)))
    elif cmd == 'jp':
        _strings(tgt, mn, top, off, 'cp932', int(kw.get('scan-bytes', DEFAULT_SCAN_BYTES)))
    elif cmd == 'jp-runs':
        cmd_jp_runs(tgt, top, off, int(kw.get('scan-bytes', DEFAULT_SCAN_BYTES)), int(kw.get('min-jp', 6)))
    elif cmd == 'hex':
        cmd_hex(tgt, int(a[2], 0) if len(a) > 2 and (not a[2].startswith('--')) else 0, ln)
    elif cmd == 'u32':
        cmd_u32(tgt, int(a[2], 0) if len(a) > 2 and (not a[2].startswith('--')) else 0, n)
    elif cmd == 'find':
        cmd_find(tgt, a[2], int(kw.get('top', 10)))
    elif cmd == 'tree':
        cmd_tree(tgt, top)
    else:
        print(__doc__)
if __name__ == '__main__':
    main()
