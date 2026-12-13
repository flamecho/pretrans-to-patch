# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Butterfly Rouge (PC / WillPlus-AdvHD) text extractor.

Source disc : DKRDISC1.ISO  (UDF, no encryption)
Script arc  : Rio.arc       (ext-group container, 182 x WSC; 151 x BR_* story)
Engine      : WillPlus / AdvHD   (see tools/advhd.py)

Output      : <caller-supplied output> Rouge_全文本.txt
                 narration (op41) + dialogue (op42) + choices (op02)
                 one message box == one line ; UTF-8 BOM ; pure LF

Usage:
    python tools/brouge_extract.py <caller-work-directory>/Rio.arc 提取结果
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
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import advhd
STORY_RE = re.compile('^BR_(\\d+)')

def order_key(name):
    m = STORY_RE.match(name)
    return int(m.group(1)) if m else -1
POSTFIX = _PretransRequiredProfile('PRETRANS_PROFILE_CF79632785C4')

def main():
    arc = sys.argv[1]
    outdir = sys.argv[2] if len(sys.argv) > 2 else '提取结果'
    lines = advhd.extract_arc(arc, order_key)
    fixed = 0
    for i, l in enumerate(lines):
        if l in POSTFIX:
            lines[i] = POSTFIX[l]
            fixed += 1
    print('source-typo fixes applied:', fixed)
    os.makedirs(outdir, exist_ok=True)
    out = os.path.join(outdir, 'Butterfly Rouge_全文本.txt')
    advhd.write_txt(out, lines)
    print('lines:', len(lines), '->', out)
if __name__ == '__main__':
    main()
