"""宵闇 Update v1.1.1：不依赖 romfs 表，直接在解密后的 IVFC 段里扫 zstd 帧 → 找 BIN_ 文本池。

起因：Update NCA 是 BKTR 压缩型，romfs 头声明 4.57 GB（>NCA 1.19 GB），
      W4/P2/W5 三个工具都读不出文件表。但我们要的是**文本**，不是文件结构：
      Bezel 的 `.nx.bea` = 单 zstd 帧，帧内负载含 `BIN_` 字符串池 ⇒ 直接扫帧即可。

用法：
  python tools/UPD1_scan.py <nsp> [--pools <outdir>]
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nsp_plainromfs as W
import zstandard as zstd
ZSTD_MAGIC = b'(\xb5/\xfd'
CHUNK = 1 << 24

def read_tik(nsp, ents):
    e = next((x for x in ents if x[0].endswith('.tik')), None)
    if not e:
        return None
    f = open(nsp, 'rb')
    f.seek(e[1])
    d = f.read(e[2])
    f.close()
    return d

def iter_frames(nca, total):
    """线性扫 zstd 帧；用 decompressobj.unused_data 精确定界。产出 (abs_off, frame_len, data)。"""
    pos = 0
    buf = b''
    base = 0
    while pos < total or buf:
        if pos < total:
            n = min(CHUNK, total - pos)
            buf += nca.read(pos, n)
            pos += n
        while True:
            i = buf.find(ZSTD_MAGIC)
            if i < 0:
                base += max(0, len(buf) - 3)
                buf = buf[-3:]
                break
            dobj = zstd.ZstdDecompressor().decompressobj()
            try:
                out = dobj.decompress(buf[i:])
            except Exception:
                base += i + 4
                buf = buf[i + 4:]
                continue
            if not dobj.eof:
                if pos >= total:
                    base += i
                    buf = buf[i:]
                    break
                base += i
                buf = buf[i:]
                break
            used = len(buf) - i - len(dobj.unused_data)
            yield (base + i, used, out)
            base += i + used
            buf = buf[i + used:]
        if pos >= total and ZSTD_MAGIC not in buf:
            break

def parse_pool(b):
    """BIN_ 池：0x00 magic, 0x0C=N, 0x18=字符串区 base, 0x1C 起 N×u32 偏移；闭合 0x1C+N*4==base。"""
    h = b.find(b'BIN_')
    if h < 0 or h + 28 > len(b):
        return None
    n = struct.unpack_from('<I', b, h + 12)[0]
    base = struct.unpack_from('<I', b, h + 24)[0]
    if not 0 < n < 200000 or base != 28 + n * 4:
        return None
    offs = struct.unpack_from('<%dI' % n, b, h + 28)
    out = []
    for o in offs:
        s = h + base + o
        e = b.find(b'\x00', s)
        if e < 0:
            e = len(b)
        try:
            out.append(b[s:e].decode('utf-8'))
        except UnicodeDecodeError:
            out.append('')
    return out

def jp(s):
    return any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in s))

def main():
    nsp = sys.argv[1]
    keys = W.SN.load_keys('_sw/merged.keys')
    ents = W.pfs0(nsp)
    tik = read_tik(nsp, ents)
    nca_e = max((x for x in ents if x[0].endswith('.nca')), key=lambda x: x[2])
    print('[i] NCA %s %d B' % (nca_e[0], nca_e[2]))
    nca = W.Nca(nsp, nca_e[1], keys, tik)
    st = nca.secs[nca.sid][0]
    total = nca.secs[nca.sid][1] - st
    print('[i] IVFC 段%d @0x%x 长度 %d B (%.2f GB)' % (nca.sid, st, total, total / 1000000000.0))
    outdir = None
    if '--pools' in sys.argv:
        outdir = sys.argv[sys.argv.index('--pools') + 1]
        os.makedirs(outdir, exist_ok=True)
    nf = npool = nlines = 0
    idx = 0
    for off, sz, d in iter_frames(nca, total):
        nf += 1
        pool = parse_pool(d)
        if pool:
            npool += 1
            jl = [x for x in pool if jp(x)]
            nlines += len(jl)
            if npool <= 12:
                print('[+] @0x%08x 帧 %6d B → 池 %5d 串（日文 %4d）｜%s' % (off, sz, len(pool), len(jl), jl[:2]))
            if outdir:
                idx += 1
                open(os.path.join(outdir, 'p%04d_0x%08x.txt' % (idx, off)), 'w', encoding='utf-8').write('\n'.join(jl))
        if nf % 200 == 0:
            print('[i] ...帧 %d｜池 %d｜日文串 %d' % (nf, npool, nlines))
    print('\n=== zstd 帧 %d｜含 BIN_ 池 %d｜日文串 %d' % (nf, npool, nlines))
if __name__ == '__main__':
    main()
