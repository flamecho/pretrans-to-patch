# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""BLACK WOLVES SAGA -Weiß und Schwarz- (Switch, STCM2L) 剧本提取器.

【格式实证结论】
容器: XCI -> NCA -> RomFS -> CONTENTS/DATA.cpk -> SCRIPT/*.DAT (+ SCRIPT_fd/*.DAT)
脚本: STCM2L (Idea Factory) — 字符串对象 = [u32 L][utf8][NUL pad], L=align4(len+1)。
对象头固定后缀（4 字段）:
    u32(i-0x18)==0x61  u32(i-0x10)==0x10  u32(i-0x0c)==0  u32(i-0x04)==1
类型字段 u32(i-0x34):
    0x4ba=正文（台词/旁白）、0x4bc=名札、0x4be='<'符号、
    0xb8c/0xbac等=资源名（her01/cck）、0x44e='sureNN'、0x1fb1c='switch'
章题/场景题：u32(i-0x1c)==0x62 且类型不是 0x4ba/0x4bc（即头部为指针类）。
选项：u32(i-0x1c) ∈ [0x6b,0x78] 且头部为指针类；其中 'BWS*'/好感度/判定/清楚等为内部 flag（排除）。

【成行】框 = 连续 id（i-0x14）的正文记录；名札（id = 首文本 id − 1）
为该框话者（丢弃不输出）。一次点击 = 一行。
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
import struct
import re
import os
import glob
import sys
import io
A4 = lambda n: n + 3 & ~3
NAME_TYP = 1212
TEXT_TYP = 1210
TITLE_KIND = 98
OPTION_KINDS = set(range(107, 121))
HEROINE = {1: 'フィオナ'}
RE_INLINE_NAME = re.compile('#Name\\[(\\d+)\\]')
RE_COLOR = re.compile('#Color\\[\\d+\\]')
RE_KANA = re.compile('[\\u3040-\\u30ff]')
RE_HAS_JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
RE_FLAG = re.compile('^(?:BWS|.*(?:フラグ|好感度|判定|クリア|BAD|TRUE|ED|ルート選択|キャラルート選択))$')
RE_DEBUGLINE = re.compile('^(?:[-－─―=＝]{4,}|★|※|動作確認|作成者)')
LINE_FIX = _PretransRequiredProfile('PRETRANS_PROFILE_FB2AAF10AA41')
MARKER_TEXTS = {'＠', '<pb>'}
PLAIN_SKIP = {'仮', '－', '-'}
EXCLUDE_FILES = {'901.DAT', '910.DAT', '1000.DAT', '1100.DAT', '3000.DAT', '10000.DAT'}

def find_breaks(d):
    """テキストブロックの終端レコード (typ=0x4bb) の位置一覧。
    構造: [0x4bb][0][0x20][0x0a][0x61][id][0x10][0]  —— 同じ框内の続きには現れず、
    框の最後の行の直後に必ず現れる（実証）。"""
    pat = b'\xbb\x04\x00\x00\x00\x00\x00\x00 \x00\x00\x00\n\x00\x00\x00'
    out = []
    st = 0
    while True:
        j = d.find(pat, st)
        if j < 0:
            break
        out.append(j)
        st = j + 1
    return out

def scan(path):
    """返回按偏移順の記録 [(off, role, id, text)]。
    role ∈ {'TEXT','NAME','TITLE','OPTION'}。"""
    d = open(path, 'rb').read()
    breaks = find_breaks(d)
    n = len(d)
    out = []
    bi = 0

    def has_break(a, b):
        nonlocal bi
        while bi < len(breaks) and breaks[bi] < a:
            bi += 1
        return bi < len(breaks) and breaks[bi] < b
    i = 0
    while i < n - 8:
        L = struct.unpack_from('<I', d, i)[0]
        if 4 <= L <= 16384 and L % 4 == 0 and (i + 4 + L <= n) and (i >= 52):
            t = d[i + 4:i + 4 + L].rstrip(b'\x00')
            if t:
                try:
                    s = t.decode('utf-8')
                except Exception:
                    s = None
                if s and all((ord(c) >= 32 for c in s)) and (A4(len(t) + 1) == L):
                    if struct.unpack_from('<I', d, i - 24)[0] == 97 and struct.unpack_from('<I', d, i - 16)[0] == 16 and (struct.unpack_from('<I', d, i - 12)[0] == 0) and (struct.unpack_from('<I', d, i - 4)[0] == 1):
                        typ = struct.unpack_from('<I', d, i - 52)[0]
                        kind = struct.unpack_from('<I', d, i - 28)[0]
                        rid = struct.unpack_from('<I', d, i - 20)[0]
                        role = None
                        if typ == NAME_TYP:
                            role = 'NAME'
                        elif typ == TEXT_TYP:
                            role = 'TEXT'
                        elif typ > 4096 and kind == TITLE_KIND and RE_KANA.search(s):
                            role = 'TITLE'
                        elif typ > 4096 and RE_HAS_JP.search(s) and (s not in PLAIN_SKIP) and (not RE_FLAG.match(s)):
                            role = 'OPTION'
                        if role:
                            out.append((i - 52, role, rid, s))
        i += 4
    res = []
    prev_off = -1
    for off, role, rid, s in out:
        res.append((off, role, rid, s, has_break(prev_off, off)))
        prev_off = off
    return res

def subst(s):
    s = RE_INLINE_NAME.sub(lambda m: HEROINE.get(int(m.group(1)), m.group(0)), s)
    s = RE_COLOR.sub('', s)
    s = s.strip()
    return LINE_FIX.get(s, s)

def build(path):
    recs = scan(path)
    lines = []
    buf = []

    def flush():
        if buf:
            txt = subst(''.join((x[1] for x in buf)))
            if txt and (not RE_DEBUGLINE.match(txt)):
                lines.append(txt)
            buf.clear()
    for off, r, rid, s, brk in recs:
        if r == 'NAME':
            flush()
            continue
        if r == 'TEXT':
            if s in MARKER_TEXTS:
                flush()
                continue
            if buf and brk:
                flush()
            buf.append((rid, s))
            continue
        flush()
        txt = subst(s)
        if txt and (not RE_DEBUGLINE.match(txt)):
            lines.append(txt)
    flush()
    return lines

def main():
    srcs = sys.argv[1:-1]
    out = sys.argv[-1]
    files = []
    for src in srcs:
        if os.path.isfile(src):
            files.append(src)
        else:
            files.extend(sorted(glob.glob(os.path.join(src, '*.DAT')), key=lambda p: int(os.path.basename(p).split('.')[0])))
    files = [f for f in files if os.path.basename(f) not in EXCLUDE_FILES]
    all_lines = []
    for f in files:
        all_lines.extend(build(f))
    with io.open(out, 'w', encoding='utf-8-sig', newline='\n') as fh:
        for ln in all_lines:
            ln = ln.strip()
            if ln:
                fh.write(ln + '\n')
    print('files=%d lines=%d -> %s' % (len(files), len(all_lines), out))
if __name__ == '__main__':
    main()
