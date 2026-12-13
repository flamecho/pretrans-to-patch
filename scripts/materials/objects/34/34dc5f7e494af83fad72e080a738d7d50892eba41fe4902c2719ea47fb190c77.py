# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""ニル・アドミラリの天秤 色ドリ撫子 (Switch) —— 全文本提取器

作品: Otomate / Idea Factory, NS 合集（『帝都幻惑綺譚』＋『クロユリ炎陽譚』）
引擎: Idea Factory **STCM2L**（Switch / **CP932**）—— 与「猛獣」「BWS」「GHP」同族但**记录框架自成一型**。

链路:
  XCI → hactool -t nca --romfsdir → RomFS/CONTENTS/{GAME01,GAME02}.cpk（CRI CPK）
  → script/NNNN（STCM2L）
  GAME01 = 帝都幻惑綺譚（本体） / GAME02 = クロユリ炎陽譚（FD）

脚本格式（本作实证）:
  * 文件头 `STCM2L <date>\\0`；`CODE_START_\\0` 之后为节点区。
  * 节点通用布局: `[KIND][k][size][p1][2.0][2.0][p2...][0][L/4][1][L][cp932 text][pad]`
    - k=1 头 40B（2 个指针组）/ k=2 头 52B（3 组）/ k=3 头 64B（4 组）…  头长 = 28+12k, L 字段 = off+24+12k
    - L = align4(byte_len + 1)；`1` 字段 = L 字段前一格，`0` 字段再前一格（强签名）
  * 文本载体（本作全库统计）:
    - **k=1 KIND=0x4BA = 正文/台词**（收）           - **k=1 KIND=0x4BC = 話者名**（丢）
    - **k=3 KIND=0x4CF = 选项**（收，一行一条）      - k=2 KIND=0x4C0 = シーン/回想タイトル 131 项（本作＝画廊元数据 ⇒ 剔）
    - k=1 KIND=0x3C = `処理開始` 调试日志（剔）      - 其余 = 资源名/flag/switch（剔）
  * **一次点击（＝一个文本框）＝ [可选名札] ＋ 1〜n 个「地址连续」的正文节点**，
    由 **`[0][0x4BB][0][0x10]`（16B 终止记录）** 分隔。框内多节点 = 软换行 ⇒ **直接拼接成一行**。

用法:
  python tools/niladmirari_extract.py <script目录[,script目录...]> <out.txt> [--name ツグミ]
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
import os
import re
import sys
import glob
import struct
import collections
A4 = lambda n: n + 3 & ~3
BODY, NAMEK, TITLEK, OPTK, DEBUGK = (1210, 1212, 1216, 1231, 60)
TERM = bytes.fromhex(__import__('os').environ.get('PRETRANS_SECRET_487436A8838A', ''))
BOX_GAP = 8
NAME_MACRO = {1: 'ツグミ'}
RE_RUBY = re.compile('#Ruby\\[([^,\\]]+),[^\\]]*\\]')
RE_NAME = re.compile('#Name\\[(\\d)\\]')
RE_STYLE = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')
FIXES = _PretransRequiredProfile('PRETRANS_PROFILE_DA9F5389DA20')

def scan(d):
    """返回 [(off, KIND, k, text)]，按字节序。文本载体之外的 KIND 也一并返回（供框判定）。"""
    n = len(d)
    out = []
    i = 0
    while i + 40 <= n:
        k = struct.unpack_from('<I', d, i + 4)[0]
        if 1 <= k <= 6:
            iL = i + 24 + 12 * k
            if iL + 4 <= n:
                L = struct.unpack_from('<I', d, iL)[0]
                if 4 <= L <= 131072 and L % 4 == 0 and (iL + 4 + L <= n) and (struct.unpack_from('<I', d, iL - 8)[0] == L // 4) and (struct.unpack_from('<I', d, iL - 4)[0] == 1) and (struct.unpack_from('<I', d, iL - 12)[0] == 0) and (struct.unpack_from('<I', d, i + 16)[0] == 1073741824) and (struct.unpack_from('<I', d, i + 20)[0] == 1073741824):
                    txt = d[iL + 4:iL + 4 + L].rstrip(b'\x00').decode('cp932', 'replace')
                    out.append((i, struct.unpack_from('<I', d, i)[0], k, iL + 4 + L, txt))
                    i = iL + 4 + L
                    continue
        i += 1
    return out

def transform(txt, name):
    txt = RE_RUBY.sub(lambda m: m.group(1), txt)
    txt = RE_NAME.sub(lambda m: name.get(int(m.group(1)), m.group(0)), txt)
    txt = RE_STYLE.sub('', txt)
    return txt.replace('\\n', '')

def build_lines(d, name):
    nodes = scan(d)
    bodies = [nd for nd in nodes if nd[1] == BODY]
    bset = {nd[0] for nd in bodies}
    lines = []
    i = 0
    while i < len(bodies):
        grp = [bodies[i]]
        j = i + 1
        while j < len(bodies):
            gap = bodies[j][0] - grp[-1][3]
            if 0 <= gap <= BOX_GAP:
                grp.append(bodies[j])
                j += 1
            else:
                break
        s = transform(''.join((g[4] for g in grp)), name).strip()
        if s:
            lines.append((grp[0][0], s))
        i = j
    for nd in nodes:
        if nd[1] == OPTK:
            s = transform(nd[4], name).strip()
            if s:
                lines.append((nd[0], s))
    lines.sort()
    out = []
    for off, s in lines:
        if s == '処理開始':
            continue
        if not JP.search(s) and (not re.search('[「」『』。、！？…—―]', s)):
            continue
        out.append(FIXES.get(s, s))
    return out

def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    srcs = sys.argv[1].split(',')
    out = sys.argv[2]
    name = dict(NAME_MACRO)
    if '--name' in sys.argv:
        name[1] = sys.argv[sys.argv.index('--name') + 1]
    files = []
    for src in srcs:
        files.extend(sorted(glob.glob(os.path.join(src, '*')), key=lambda p: int(os.path.basename(p))))
    all_lines = []
    nfiles = 0
    for f in files:
        d = open(f, 'rb').read()
        if d[:6] != b'STCM2L':
            continue
        nfiles += 1
        all_lines.extend(build_lines(d, name))
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as fh:
        for ln in all_lines:
            fh.write(ln + '\n')
    print('files=%d lines=%d -> %s' % (nfiles, len(all_lines), out))
    return 0
if __name__ == '__main__':
    sys.exit(main())
