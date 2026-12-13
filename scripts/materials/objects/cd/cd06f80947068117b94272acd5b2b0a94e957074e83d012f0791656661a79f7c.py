"""BKTR 更新档「改动面」审计包装器（**不改** tools/bktr_romfs.py，运行时打补丁）。

背景：部分作品的 BKTR 段里，relocation / subsection 这两张表本身要用**普通段 CTR** 读
（iv = hi<<64 | (段内偏移/16)），而 bktr_romfs.py 用 subsection 的 4+4 拆分式读，
症状：`_read_relocs` 的 `struct.unpack_from('<QQI', …)` 只读到 16 字节就 EOF。

三种模式（--mode）：
  hybrid（默认）：rel/sub 表用普通 CTR，数据块仍按 subsection（原逻辑）
  plain         ：全部用普通 CTR
  sub           ：原样（subsection），用于对照

用法同 bktr_romfs：
  python tools/W4_bktr_audit.py <update.nsp> --base <base.nsp|xci|nca> --changed [--mode hybrid]
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import sys, os, struct
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bktr_romfs as B
_orig_reader_read = B.SecReader.read
_orig_relocs = B.Bktr._read_relocs
_orig_subs = B.Bktr._read_subs
_orig_read = B.SecReader.read
_orig_pl_init = B.PlainReader.__init__
_orig_pl_read = B.PlainReader.read

def _pl_init(self, path, keys=None, tik=None):
    """base 的 romfs 并不一定从段首开始（多数作品从 IVFC level5 起）
    ⇒ 记下 base romfs 起点的段内偏移，read 时补上。"""
    _orig_pl_init(self, path, keys, tik)
    self.l5 = 0
    sec = getattr(self, 'nca', None)
    if sec is not None and hasattr(sec, 'nca'):
        try:
            fsh = sec.nca.fsh[sec.idx]
            for i in range(6):
                a, b, _ = struct.unpack_from('<QQQ', fsh, 24 + i * 24)
                if b and struct.unpack('<Q', sec.read(a, 8))[0] == 80:
                    self.l5 = a
                    break
        except Exception:
            pass

def _pl_read(self, off, n):
    return _orig_pl_read(self, self.l5 + off, n)

class PlainReader:
    """只用普通段 CTR 的段内读（给 rel/sub 表用）。"""

    def __init__(self, nca, idx):
        self.nca, self.idx = (nca, idx)
        self.base, self.end = nca.secs[idx]
        self.key = nca.keys_by_sec.get(idx)
        if self.key is None and nca.alt_keys:
            self.key = nca.alt_keys[0]
        self.hi = nca.sec_hi(idx)

    def read(self, rel, n):
        n = max(0, min(n, self.end - self.base - rel))
        if n == 0:
            return b''
        if self.key is None:
            raise SystemExit('段 %d 没有内容密钥' % self.idx)
        return self.nca._ctr(self.key, self.hi, self.base + rel, n)

def _relocs_plain(self):
    real = self.reader
    self.reader = PlainReader(self.nca, self.idx)
    try:
        return _orig_relocs(self)
    finally:
        self.reader = real

def _subs_plain(self):
    real = self.reader
    self.reader = PlainReader(self.nca, self.idx)
    try:
        return _orig_subs(self)
    finally:
        self.reader = real

def _plain_all(self, rel, n):
    n = max(0, min(n, self.end - self.base - rel))
    if n == 0:
        return b''
    return self.nca._ctr(self.key, self.hi, self.base + rel, n)

def apply(mode):
    B.PlainReader.__init__ = _pl_init
    B.PlainReader.read = _pl_read
    B.Bktr._read_relocs = _relocs_plain if mode in ('hybrid', 'plain') else _orig_relocs
    B.Bktr._read_subs = _subs_plain if mode in ('hybrid', 'plain') else _orig_subs
    B.SecReader.read = _plain_all if mode == 'plain' else _orig_read

def main():
    args = sys.argv[1:]
    mode = os.environ.get('W4_BKTR_MODE', 'hybrid')
    if '--mode' in args:
        i = args.index('--mode')
        mode = args[i + 1]
        args = args[:i] + args[i + 2:]
    apply(mode)
    sys.argv = ['bktr_romfs.py'] + args
    return B.main()

def audit_from_base(update, base, keyset=None):
    """不走「更新 romfs 目录表」，改为：**本体 romfs 文件表 × 更新 patch 区间** 求交。
    适用于更新段目录表读不出（CTR/基准不合）但 rel 表可读的情形。
    坐标约定：文件绝对位 = base_level5 + file_offset；patch 区间 = 更新段内偏移（0=段首）。
    """
    apply('hybrid')
    keys, _ = B.pick_keys(keyset)
    r = B.BktrRomfs.__new__(B.BktrRomfs)
    r.nsp_ents = B.pfs0_list(update)
    r.tmp = []
    r.nca_path, r.tik = r._locate_nca(update, None)
    r.nca = B.Nca(r.nca_path, keys, r.tik)
    idx = next((i for i in range(4) if r.nca.fsh[i][4] == 4))
    r.idx = idx
    r.base = None
    bk = B.Bktr(r.nca, idx, None)
    ranges = []
    for i, (vo, po, ip) in enumerate(bk.relocs):
        if ip:
            end = bk.relocs[i + 1][0] if i + 1 < len(bk.relocs) else bk.relocs[-1][0] + 16777216
            ranges.append((vo, end))
    print('[i] 更新段 %d，patch 区间 %d 个，覆盖 %d 字节' % (idx, len(ranges), sum((b - a for a, b in ranges))))
    import nsp_plainromfs as P

    class View:

        def __init__(self, sec, l5):
            self.sec, self.l5 = (sec, l5)

        def read(self, off, n):
            return self.sec.read(self.l5 + off, n)
    cand = []
    sec_off = None
    if '--secure' in sys.argv:
        sec_off = int(sys.argv[sys.argv.index('--secure') + 1], 16)
    ents = B.pfs0_list(base)
    if ents:
        tik = next((x for x in ents if x[0].endswith('.tik')), None)
        tb = None
        if tik:
            with open(base, 'rb') as f:
                f.seek(tik[1])
                tb = f.read(tik[2])
        for nm, off, sz in ents:
            if nm.endswith('.nca') and 'cnmt' not in nm:
                cand.append((pathlib_name(nm), base, off, tb))
    elif sec_off is not None:
        with open(base, 'rb') as f:
            f.seek(sec_off)
            h = f.read(16)
            assert h[:4] == b'HFS0', h[:4]
            n, strsz = struct.unpack_from('<II', h, 4)
            ent = []
            for i in range(n):
                e = f.read(64)
                fo, sz, so = struct.unpack_from('<QQQ', e, 0)
                ent.append((fo, sz, so))
            nmt = f.read(strsz)
            data = sec_off + 16 + n * 64 + strsz
        best = max(ent, key=lambda e: e[1])
        cand.append(('secure-biggest', base, data + best[0], None))
    else:
        for sz, nm, off in sorted(B.xci_ncas(base), reverse=True):
            cand.append((nm, base, off, None))
    files = None
    l5 = 0
    tid = r.nca.title_id
    for nm, path, off, tb in cand:
        try:
            n = B.Nca(path, keys, tb, off=off)
            idx = next((i for i in range(4) if n.fsh[i][3] == 3), None)
            if idx is None:
                print('[i]   候选 %s: 无 romfs 段' % nm)
                continue
            sec = B.pick_romfs_reader(n, idx)
        except Exception as e:
            print('[i]   候选 %s 打开失败: %s' % (nm, str(e)[:60]))
            continue
        if n.title_id != tid:
            continue
        fsh = sec.nca.fsh[sec.idx]
        l5c = 0
        for i in range(6):
            a, b, _ = struct.unpack_from('<QQQ', fsh, 24 + i * 24)
            if b and struct.unpack('<Q', sec.read(a, 8))[0] == 80:
                l5c = a
                break
        try:
            comp = struct.unpack_from('<QQ', fsh, 376)
            if comp[0] or comp[1]:
                fl, fd = P.parse_romfs(CompRomfs(sec, fsh))
            else:
                fl, fd = P.parse_romfs(View(sec, l5c))
        except Exception as e:
            print('[i]   候选 %s 解析失败: %s' % (nm, str(e)[:60]))
            continue
        print('[i]   候选 NCA %s → %d 文件' % (nm, len(fl)))
        if files is None or len(fl) > len(files):
            files, l5 = (fl, l5c)
            sec_best = (sec, l5c)
    if files is None:
        raise SystemExit('base romfs 解析失败')
    print('[i] base romfs 起点（段内）%#x，文件 %d 个' % (l5, len(files)))
    ch = []
    for nm, off, sz in files:
        a, z = (l5 + off, l5 + off + sz)
        if any((a < y and x < z for x, y in ranges)):
            ch.append((nm, sz))
    print('[i] 与 patch 区间相交的文件 %d / %d' % (len(ch), len(files)))
    for nm, sz in sorted(ch, key=lambda x: -x[1]):
        print('%12d  %s' % (sz, nm))
    return ch

class CompRomfs:
    """压缩 romfs（LZ4 桶树）的就地读；offsets 相对 romfs 起点（=IVFC level5）。
    与 tools/handsome_nca.py 的 BucketRomfs 同构，只是读口改用 bktr 的 SecReader。"""

    def __init__(self, sec, fsh):
        import lz4.block
        self.lz4 = lz4.block
        self.sec = sec
        lv = [struct.unpack_from('<QQQ', fsh, 24 + i * 24) for i in range(6)]
        self.data_off = lv[5][0]
        self.comp = struct.unpack_from('<QQ', fsh, 376)
        self.cache = {}
        self.ents = []
        self.total = 0
        self._table()

    def _table(self):
        tbl = self.data_off + self.comp[0]
        h = self.sec.read(tbl, 16)
        nb = struct.unpack_from('<I', h, 4)[0]
        self.total = struct.unpack_from('<Q', h, 8)[0]
        for b in range(nb):
            bo = tbl + 16384 + b * 16384
            bh = self.sec.read(bo, 16)
            cnt = min(struct.unpack_from('<I', bh, 4)[0], 16384)
            raw = self.sec.read(bo + 16, cnt * 24)
            for k in range(len(raw) // 24):
                self.ents.append(struct.unpack_from('<QQII', raw, k * 24))
        self.ents.sort()

    def _block(self, i):
        if i in self.cache:
            return self.cache[i]
        v, p, t, sz = self.ents[i]
        end = self.ents[i + 1][0] if i + 1 < len(self.ents) else self.total
        n = end - v
        if t == 0:
            d = self.sec.read(self.data_off + p, n)
        else:
            d = self.lz4.decompress(self.sec.read(self.data_off + p, sz), uncompressed_size=n)
        if len(self.cache) > 256:
            self.cache.clear()
        self.cache[i] = d
        return d

    def read(self, off, n):
        out = bytearray()
        while n > 0:
            lo, hi = (0, len(self.ents))
            while lo + 1 < hi:
                mid = (lo + hi) // 2
                if self.ents[mid][0] <= off:
                    lo = mid
                else:
                    hi = mid
            v = self.ents[lo][0]
            b = self._block(lo)
            s = off - v
            take = min(len(b) - s, n)
            if take <= 0:
                raise RuntimeError('bad block')
            out += b[s:s + take]
            off += take
            n -= take
        return bytes(out)

def pathlib_name(p):
    return os.path.basename(p)

def main_from_base():
    args = sys.argv[1:]
    upd = args[0]
    base = args[args.index('--base') + 1]
    ks = args[args.index('--keys') + 1] if '--keys' in args else None
    return 0 if audit_from_base(upd, base, ks) is not None else 1
if __name__ == '__main__':
    if '--from-base' in sys.argv:
        sys.exit(main_from_base())
    sys.exit(main())
