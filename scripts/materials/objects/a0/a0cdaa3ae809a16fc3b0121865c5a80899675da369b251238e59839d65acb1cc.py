# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""明治活劇 ハイカラ流星組 (NS-JP) テキスト抽出.

【正文】Data/SCD/CHAP####.lzs を LZSS 解凍したもの:
    [0x00] u32x4 ヘッダ, [0x10] 名前(0xFF pad), [u32@0x04]=b から
    コマンド列 <u16 tag><u16 size(自身含む)><payload>
    tag 0x10/0x11 = メッセージノード:
        payload = <u32 話者ID> + <u16 len><utf8> x3 = [ボイスID][名札][本文]
【選択肢】CORE (Data/CORE.lzs 解凍, 161MB) の 0x99e7000 付近:
    レコード <u32 len><u32 スロットID><utf8 len バイト> が連続。
本文中の制御: '%'=姓(芳川), '&'=名(けい), '\\'=框内改行(合并),
             '$'/'#'=用語マーカー, '+'=姓名区切り。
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
import struct, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import meiji_lzs
SURNAME = '芳川'
GIVEN = 'けい'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, __import__('os').environ.get('PRETRANS_PATH_402224A66A5E', 'work'))
SCD_DIR = os.path.join(WORK, 'scd')
CORE = os.path.join(WORK, 'CORE')
OUT = os.path.join(ROOT, '提取结果', '[NS-JP]明治活劇 ハイカラ流星組_全文本.txt')
LINE_FIX = _PretransRequiredProfile('PRETRANS_PROFILE_33D943635919')
CORE_OPT_START = 161378304
CORE_OPT_END = 161394688

def cmds(o):
    b = struct.unpack('<I', o[4:8])[0]
    p = b
    out = []
    while p + 4 <= len(o):
        tag, size = struct.unpack('<HH', o[p:p + 4])
        if size < 4 or p + size > len(o):
            break
        out.append((p, tag, size))
        p += size
    return out

def read_strs(o, p, end):
    r = []
    while p + 2 <= end:
        L = struct.unpack('<H', o[p:p + 2])[0]
        if L < 1 or p + 2 + L > end:
            break
        try:
            t = o[p + 2:p + 2 + L].decode('utf-8')
        except UnicodeDecodeError:
            break
        if '�' in t:
            break
        r.append(t.rstrip('\x00'))
        p += 2 + L
    return r

def clean(t):
    t = t.replace('%', SURNAME).replace('&', GIVEN)
    t = t.replace('\\', '')
    t = t.replace('$', '').replace('#', '')
    t = t.replace('+', '')
    return t.strip('\x00')

def extract_scd(path):
    o = open(path, 'rb').read()
    lines = []
    for p, tag, size in cmds(o):
        if tag not in (16, 17):
            continue
        ss = read_strs(o, p + 14, p + size)
        if len(ss) < 3:
            continue
        t = clean(ss[2])
        t = LINE_FIX.get(t, t)
        if t:
            lines.append(t)
    return lines

def extract_core_options():
    o = open(CORE, 'rb').read()
    end = min(CORE_OPT_END, len(o))
    out = []
    i = CORE_OPT_START
    while i < end - 8:
        L, slot = struct.unpack('<II', o[i:i + 8])
        if 2 <= L <= 400 and i + 8 + L <= end:
            b = o[i + 8:i + 8 + L]
            try:
                t = b.decode('utf-8')
            except UnicodeDecodeError:
                t = None
            if t and (not any((ord(c) < 32 for c in t))) and any(('\u3040' <= c <= 'ヿ' or '一' <= c <= '鿿' for c in t)):
                out.append(clean(t))
                i += 8 + L
                continue
        i += 1
    return out

def main():
    files = sorted(glob.glob(os.path.join(SCD_DIR, 'CHAP*')), key=lambda f: int(os.path.basename(f)[4:] or 0))
    lines = []
    for f in files:
        lines.extend(extract_scd(f))
    opts = extract_core_options()
    lines.extend(opts)
    with open(OUT, 'wb') as fp:
        fp.write(b'\xef\xbb\xbf')
        fp.write(('\n'.join(lines) + '\n').encode('utf-8'))
    print('scd files', len(files), 'body', len(lines) - len(opts), 'options', len(opts), 'total', len(lines))
if __name__ == '__main__':
    main()
