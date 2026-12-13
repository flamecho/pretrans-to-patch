# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Blackish House sideA-> -Retour- (NS) 压缩 NCA（LZ4 桶树）解包。

链路: XCI -> secure NCA -> section1(RomFS, AesCtr) -> IVFC level6 -> 压缩表 -> LZ4 -> RomFS

★ 本作校准结论（2026-10-23）：
  1) kek 索引 = max(hdr[0x206], hdr[0x220]) - 1 = 0x14-1 = 0x13（hactool 报 "Key Generation: 20"）。
  2) section 内容密钥 = key_area 槽 2（AES-ECB-dec(kek, key_area[2])）；槽 0/1/3 解出全 0。
  3) CTR 初值 = **0x02 前缀**（bytes[0:4]=00000002）| BE64(绝对文件偏移/16)。
     用压缩表 `{pad=0, bucket_count, total}` 与 romfs 头 0x50 双重锚定。
  4) 桶树: 表头 {u32 pad, u32 bucket_count, u64 total}；base_offsets @0x10；
     桶自表+0x4000 起每 0x4000: {u32 idx, u32 count, u64 end}；条目 @桶+0x10，0x18/条
     {u64 v, u64 p, u32 type, u32 size}；首条为哨兵(v=0,p=0,type=0,size=-1)，
     v<首条非哨兵 v 的前缀(0x200) 为 raw。块 0x10000，type 0=raw / 3=LZ4。

用法: python tools/blackish_nca.py <nca> --list | --extract <outdir> [--filter <substr>]
"""
import sys, os, struct, json
import lz4.block
from Crypto.Cipher import AES
from Crypto.Util import Counter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import switch_nca as SN
BLOCK = 65536

class Sec:

    def __init__(self, nca, keyset=__import__('os').environ.get('PRETRANS_PATH_ADDB3A5241C1', 'caller.keys')):
        self.f = open(nca, 'rb')
        keys = SN.load_keys(keyset)
        hdr = SN.xts_decrypt(bytes.fromhex(keys['header_key'][:32]), bytes.fromhex(keys['header_key'][32:64]), 0, self.f.read(4608))
        assert hdr[512:516] == b'NCA3'
        kg = max(hdr[518], hdr[544])
        kaek = bytes.fromhex(keys['key_area_key_application_%02x' % (kg - 1)])
        self.key = AES.new(kaek, AES.MODE_ECB).decrypt(hdr[768 + 2 * 16:768 + 3 * 16])
        self.hdr = hdr
        self.secs = [(int.from_bytes(hdr[576 + i * 16:580 + i * 16], 'little') * 512, int.from_bytes(hdr[580 + i * 16:584 + i * 16], 'little') * 512) for i in range(4)]
        self.levels = {}
        for sid in range(4):
            base = 1024 + sid * 512
            if hdr[base + 8:base + 12] != b'IVFC':
                continue
            lv = [struct.unpack_from('<QQI', hdr, base + 24 + i * 24) for i in range(6)]
            comp = struct.unpack_from('<QQ', hdr, base + 376)
            self.levels[sid] = (lv, comp)

    def read(self, sec, off, n):
        st = self.secs[sec][0]
        c = AES.new(self.key, AES.MODE_CTR, counter=Counter.new(128, initial_value=2 << 96 | (st + off) // 16))
        self.f.seek(st + off)
        return c.decrypt(self.f.read(n))

class BucketRomfs:

    def __init__(self, sec, sid):
        self.sec = sec
        lv, comp = sec.levels[sid]
        self.data_off = lv[5][0]
        self.data_size = lv[5][1]
        self.tbl = self.data_off + comp[0]
        h = sec.read(sid, self.tbl, 16)
        self.nbucket = struct.unpack_from('<I', h, 4)[0]
        self.total = struct.unpack_from('<Q', h, 8)[0]
        self.ents = []
        for b in range(self.nbucket):
            bh = sec.read(sid, self.tbl + 16384 + b * 16384, 16)
            cnt = struct.unpack_from('<I', bh, 4)[0]
            raw = sec.read(sid, self.tbl + 16384 + b * 16384 + 16, cnt * 24)
            for k in range(cnt):
                v, p, typ, sz = struct.unpack_from('<QQII', raw, k * 24)
                self.ents.append((v, p, typ, sz))
        self.ents.sort()
        self.cache = {}

    def block(self, i):
        if i in self.cache:
            return self.cache[i]
        v, p, typ, sz = self.ents[i]
        end = self.ents[i + 1][0] if i + 1 < len(self.ents) else self.total
        n = end - v
        if typ == 0:
            data = self.sec.read(self.sid, self.data_off + p, n)
        else:
            raw = self.sec.read(self.sid, self.data_off + p, sz)
            data = lz4.block.decompress(raw, uncompressed_size=n)
        if len(self.cache) > 512:
            self.cache.clear()
        self.cache[i] = data
        return data

    def read(self, off, ln):
        out = bytearray()
        while ln > 0:
            i = self._locate(off)
            v = self.ents[i][0]
            b = self.block(i)
            s = off - v
            take = min(len(b) - s, ln)
            if take <= 0:
                raise RuntimeError('block %d empty at off %d (v=%d len=%d)' % (i, off, v, len(b)))
            out += b[s:s + take]
            off += take
            ln -= take
        return bytes(out)

    def _locate(self, off):
        lo, hi = (0, len(self.ents))
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if self.ents[mid][0] <= off:
                lo = mid
            else:
                hi = mid
        return lo

def parse_romfs(v):
    hdr = v.read(0, 80)
    hs, dh_ofs, dh_sz, dm_ofs, dm_sz, fh_ofs, fh_sz, fm_ofs, fm_sz, fd_ofs = struct.unpack('<10Q', hdr)
    dm = v.read(dm_ofs, dm_sz)
    fm = v.read(fm_ofs, fm_sz)

    def dir_info(off):
        par, nxt, cd, cf, h, nl = struct.unpack_from('<IIIIII', dm, off)
        return (par, nxt, cd, cf, dm[off + 24:off + 24 + nl].decode('utf-8', 'replace'))

    def file_info(off):
        par, nxt, dofs, dsz, h, nl = struct.unpack_from('<IIQQII', fm, off)
        return (par, nxt, dofs, dsz, fm[off + 32:off + 32 + nl].decode('utf-8', 'replace'))
    files = []

    def walk(doff, prefix):
        _, _, cd, cf, _ = dir_info(doff)
        o = cf
        while o != 4294967295 and o < len(fm):
            par, nxt, dofs, dsz, nm = file_info(o)
            files.append((prefix + nm, fd_ofs + dofs, dsz))
            o = nxt
        o = cd
        while o != 4294967295 and o < len(dm):
            par, nxt, c2, f2, nm = dir_info(o)
            walk(o, prefix + nm + '/')
            o = nxt
    walk(0, '')
    return (files, fd_ofs)

def main():
    nca = sys.argv[1]
    mode = sys.argv[2] if len(sys.argv) > 2 else '--list'
    outdir = sys.argv[3] if len(sys.argv) > 3 and (not sys.argv[3].startswith('--')) else None
    filt = None
    for a in sys.argv[2:]:
        if a.startswith('--filter='):
            filt = a.split('=', 1)[1]
    sec = Sec(nca)
    print('[i] keygen=%d key=%s' % (max(sec.hdr[518], sec.hdr[544]), sec.key.hex()))
    print('[i] sections', [(hex(a), hex(b)) for a, b in sec.secs])
    print('[i] IVFC secs', sorted(sec.levels))
    b = BucketRomfs(sec, 1)
    b.sid = 1
    print('[i] buckets=%d entries=%d total=%d' % (b.nbucket, len(b.ents), b.total))
    files, fd = parse_romfs(b)
    print('[i] romfs files=%d data_base=0x%x' % (len(files), fd))
    os.makedirs(__import__('os').environ.get('PRETRANS_PATH_8A50C9D10BF0', 'work'), exist_ok=True)
    json.dump([{'name': n, 'offset': o, 'size': s} for n, o, s in files], open(__import__('os').environ.get('PRETRANS_PATH_3100832FBC6D', 'input/romfs_files.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if mode == '--list':
        for n, o, s in files:
            print('   %-70s %10d' % (n, s))
        return
    sel = [x for x in files if filt is None or filt.lower() in x[0].lower()]
    for n, o, s in sel:
        print('   -> %s (%d)' % (n, s), flush=True)
        p = os.path.join(outdir, n.replace('/', os.sep))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as w:
            step = 4194304
            for k in range(0, s, step):
                w.write(b.read(o + k, min(step, s - k)))
    print('[i] extracted %d files -> %s' % (len(sel), outdir))
if __name__ == '__main__':
    main()
