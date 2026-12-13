# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
5人の恋プリンス ~ヒミツの契約結婚~ (PSV, PCSG00590) 文本提取

引擎：自定义 ADV（文本型脚本 .TAT；<TAG> 指令 + [LABEL] + 正文行；<KW><WinClear> = 一次点击）
链路：NoNpDrm zip -> psvpfsparser(-z games.json[PCSG00590]) -> 解密后 script_tat/*.TAT 为 UTF-8-BOM 明文

用法:
    python tools/prince5_extract.py [--src <解密后 script_tat 目录>] [--out <输出txt>]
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
import argparse
DEFAULT_SRC = __import__('os').environ.get('PRETRANS_PATH_85A40E6C89DF', 'work')
DEFAULT_OUT = __import__('os').environ.get('PRETRANS_PATH_8581CAFF7193', 'input/[PSV-JP]5人の恋プリンス ~ヒミツの契約結婚~_全文本.txt')
NAME_FIRST = 'ひなた'
NAME_FAMILY = '小野寺'
TAG_RE = re.compile('<[^>]*>')
CTRL_RE = re.compile('#[SC][0-9A-Za-z]')
SLTADD_RE = re.compile('^<SltAdd\\s+(\\d+)\\s*,\\s*(.*?)\\s*,\\s*(.*?)>$')
FIX_LINES = _PretransRequiredProfile('PRETRANS_PROFILE_384FE47FC567')

def read_text(path):
    raw = open(path, 'rb').read()
    return raw.decode('utf-8-sig', errors='strict')

def clean(piece):
    piece = TAG_RE.sub('', piece)
    piece = CTRL_RE.sub('', piece)
    piece = piece.replace('{firstname}', NAME_FIRST).replace('{familyname}', NAME_FAMILY)
    piece = piece.replace('｢', '「').replace('｣', '」')
    piece = piece.replace('(', '（').replace(')', '）')
    return piece.strip()

def emit(boxes, buf):
    t = ''.join(buf)
    boxes.append(FIX_LINES.get(t, t))

def parse_file(path, boxes, choices):
    """按「积攒物理行 -> 遇 <KW> 收框」成行；顺带收集选项。"""
    buf = []
    for line in read_text(path).split('\n'):
        s = line.strip()
        if not s:
            continue
        if s.startswith('//'):
            continue
        if s.startswith('['):
            continue
        if s.startswith('【') and s.endswith('】'):
            continue
        if s.startswith('<'):
            m = SLTADD_RE.match(s)
            if m:
                txt = clean(m.group(3))
                if txt:
                    if buf:
                        emit(boxes, buf)
                        buf = []
                    boxes.append(txt)
                    choices.append(txt)
            if '<KW>' in s:
                if buf:
                    emit(boxes, buf)
                    buf = []
            continue
        if '//《' in s or '*:' in s or '》' in s:
            continue
        has_kw = '<KW>' in s
        head = s.split('<KW>')[0]
        t = clean(head)
        if t:
            buf.append(t)
        if has_kw:
            if buf:
                emit(boxes, buf)
                buf = []
    if buf:
        emit(boxes, buf)

def route_dir_order():
    return ['01_HIBIKI', '02_TAKERU', '03_NOZOMU', '04_KAEDE', '05_SYOU', '06_MAKI']

def script_order(src):
    """PRO -> 每条线 01..29（_h 紧跟本篇） -> end_a..d；排除 _m(回想副本)/CERO/000_test/misc。"""
    files = []

    def add(p):
        if os.path.isfile(p):
            files.append(p)
    add(os.path.join(src, '00_PRO', 'SCR_PRO_A.TAT'))
    add(os.path.join(src, '00_PRO', 'SCR_PRO_B.TAT'))
    for d in route_dir_order():
        base = os.path.join(src, d)
        if not os.path.isdir(base):
            continue
        for i in range(1, 40):
            add(os.path.join(base, 'SCR_%s_%02d.TAT' % (d.split('_', 1)[1], i)))
            add(os.path.join(base, 'SCR_%s_%02d_h.TAT' % (d.split('_', 1)[1], i)))
        for e in 'abcd':
            add(os.path.join(base, 'SCR_%s_end_%s.TAT' % (d.split('_', 1)[1], e)))
    return files

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=DEFAULT_SRC)
    ap.add_argument('--out', default=DEFAULT_OUT)
    args = ap.parse_args()
    files = script_order(args.src)
    boxes, choices, stat = ([], [], [])
    for f in files:
        b, c = ([], [])
        parse_file(f, b, c)
        boxes.extend(b)
        choices.extend(c)
        stat.append((os.path.relpath(f, args.src), len(b), len(c)))
    out = boxes
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write('\n'.join(out) + '\n')
    print('files %d  boxes %d  choices %d  lines %d' % (len(files), len(boxes), len(choices), len(out)))
    for r, nb, nc in stat:
        print('  %-34s %5d %3d' % (r, nb, nc))
    print('-> %s' % args.out)
if __name__ == '__main__':
    main()
