# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""花咲くまにまに (PSV, PCSG00366, MAGES. / SC3) 文本提取。

链路：
  1) PKG 层 → psvpfsparser 解密得明文 MPK（本脚本不负责，见报告）
  2) MPK 容器 (magic "MPK\\0", 每文件 zlib) → 解出 .scr
  3) SC3 脚本：header = "SC3\\0" + i32 OffsetStart + i32 OffsetEnd；
     偏移表 = [OffsetStart, OffsetEnd) 的 u32 绝对偏移；字符串 = 到下一偏移。
  4) 文本编码：自定义 16bit 码表 = eboot.elf 内联 Unicode 表（起于 ELF 0x751D0，
     码 = 0x8025 + 表内索引）。0x8000-0x8024 与 0x20xx 为控制码。

用法：
  python tools/manimani_extract.py charset <eboot.elf> <out.tbl>
  python tools/manimani_extract.py extract <mpkdir> <eboot.elf> <outdir>
"""

class _PretransRequiredProfile:
    """Lazy caller-owned literal/JSON profile; no file access during import."""

    def __init__(self, variable):
        self.variable = variable
        self.value = None

    def _load(self):
        if self.value is None:
            import os, json, ast
            path = os.environ.get(self.variable)
            if not path:
                raise ValueError('Provide caller-owned profile path in ' + self.variable)
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.value = json.loads(text) if path.lower().endswith('.json') else ast.literal_eval(text)
        return self.value

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        return key in self._load()

    def get(self, *args):
        return self._load().get(*args)

    def items(self):
        return self._load().items()

    def keys(self):
        return self._load().keys()

    def values(self):
        return self._load().values()
import os, sys, struct, zlib
MPK_MAGIC = b'MPK\x00'
TBL_START = 479696
TBL_BASE = 32805

def mpk_extract(path, outdir):
    d = open(path, 'rb').read()
    assert d[:4] == MPK_MAGIC
    n = struct.unpack('<Q', d[8:16])[0]
    os.makedirs(outdir, exist_ok=True)
    for i in range(n):
        e = 64 + i * 256
        flag, off, csize, usize = struct.unpack('<IIII', d[e:e + 16])
        name = d[e + 32:e + 256].split(b'\x00')[0].decode('utf8')
        blk = d[off:off + csize]
        data = zlib.decompress(blk) if flag == 1 else blk
        assert len(data) == usize, (name, len(data), usize)
        open(os.path.join(outdir, name), 'wb').write(data)
    return n

def sc3_strings(path):
    d = open(path, 'rb').read()
    if d[:4] != b'SC3\x00':
        return []
    a, b = struct.unpack('<ii', d[4:12])
    if a == b:
        return []
    offs = [struct.unpack('<I', d[o:o + 4])[0] for o in range(a, b, 4)]
    return [d[offs[i]:offs[i + 1] if i + 1 < len(offs) else len(d)] for i in range(len(offs))]
OVERRIDE = {36671: '澤', 36672: '跪', 36673: '躱', 36674: '巫'}

def build_charset(elf_path, max_slot=4200):
    d = open(elf_path, 'rb').read()

    def T(i):
        o = TBL_START + i * 2
        if i < 0 or o + 2 > len(d):
            return 0
        return d[o] | d[o + 1] << 8
    cs = {}
    for code in range(32768, 32768 + max_slot):
        if 32857 <= code <= 32893:
            continue
        idx = code - 32768 if code <= 32856 else code - 32805
        v = T(idx)
        if v:
            cs[code] = chr(v)
    cs.update(OVERRIDE)
    return cs
NOARG = {3, 5, 6, 8, 9, 10, 11, 14, 15, 24, 30, 31, 255}
ARG2 = {12, 17, 18, 19, 20, 22, 25, 26}
LINEBREAK = {32768}
NAMEMACRO = {8192: '望月', 8193: '七緒'}
UNRESOLVED = '〔未解析〕'

def _chars(s, i, n, cs):
    """读一个字符，返回 (text, new_i)。"""
    if i + 1 >= n:
        return (UNRESOLVED, n)
    c = s[i] << 8 | s[i + 1]
    return (cs.get(c, UNRESOLVED if c < 32805 else '[%04X]' % c), i + 2)

def decode(s, cs, want_name=False):
    """返回 (name, text)。name 为名札（无则 None）；text 已合并框内换行、内联主角名。"""
    out = []
    name = None
    i, n = (0, len(s))
    while i < n:
        b = s[i]
        if b == 1:
            i += 1
            nm = []
            while i < n and s[i] != 2:
                if s[i] >= 128 or s[i] == 32:
                    t, i = _chars(s, i, n, cs)
                    nm.append(t)
                else:
                    nm.append('{%02X}' % s[i])
                    i += 1
            i += 1
            name = ''.join(nm)
            if want_name:
                out.append('〔%s〕' % name)
        elif b == 2:
            i += 1
        elif b in NOARG:
            i += 1
        elif b == 4:
            i += 4
        elif b == 7:
            i += 2
        elif b in ARG2:
            i += 3
        elif b == 21:
            j = i + 1
            while j < n:
                c = s[j]
                if c == 0:
                    j += 1
                    break
                j += 1 + (c >> 5 & 3) if c & 128 else 1
            i = j
        elif b == 27:
            i += 2
        else:
            if i + 1 >= n:
                break
            c = s[i] << 8 | s[i + 1]
            i += 2
            if c in LINEBREAK:
                pass
            elif c in NAMEMACRO:
                out.append(NAMEMACRO[c])
            else:
                out.append(cs.get(c, UNRESOLVED if c < 32805 else '[%04X]' % c))
    return (name, ''.join(out))
STORY = ('hm00_', 'hm01_', 'hm02_', 'hm03_', 'hm04_', 'hm05_', 'hmv_')
FIXES = _PretransRequiredProfile('PRETRANS_PROFILE_03269D579A99')
if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'charset':
        cs = build_charset(sys.argv[2])
        with open(sys.argv[3], 'w', encoding='utf8') as f:
            for c in sorted(cs):
                f.write('%04X=%s\n' % (c, cs[c]))
        print('charset entries', len(cs))
    elif cmd == 'extract':
        print('extracted', mpk_extract(sys.argv[2], sys.argv[3]))
    elif cmd == 'dump':
        cs = build_charset(sys.argv[3])
        for k, s in enumerate(sc3_strings(sys.argv[2])):
            nm, tx = decode(s, cs)
            print('%4d %s| %s' % (k, '[%s]' % nm if nm else '', tx))
    elif cmd == 'text':
        srcdir, elf, out = (sys.argv[2], sys.argv[3], sys.argv[4])
        withnames = '--with-names' in sys.argv
        cs = build_charset(elf)
        lines = []
        files = sorted((f for f in os.listdir(srcdir) if f.endswith('.scr')))
        story = [f for f in files if f.startswith(STORY)]
        for f in story:
            for s in sc3_strings(os.path.join(srcdir, f)):
                nm, tx = decode(s, cs, want_name=withnames)
                tx = tx.strip()
                tx = FIXES.get(tx, tx)
                if tx:
                    lines.append(tx)
        with open(out, 'w', encoding='utf-8-sig', newline='\n') as fp:
            fp.write('\n'.join(lines) + '\n')
        print('files', len(story), 'lines', len(lines))
