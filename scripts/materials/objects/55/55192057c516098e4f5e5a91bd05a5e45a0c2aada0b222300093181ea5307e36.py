# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""
King of Beast 成品构建器
=======================
读取 director_text.extract_file 的提取结果，按 skill 口径清洗并落盘：
  - 排除 character.cxt（二进制乱码误判）
  - system.dxr 仅排除纯系统 UI（存档/读取/退出/提示），保留日程叙事
  - g_over.dxr 排除 UI 提示
  - 文本框内换行 \r 已在 extract 阶段转空格；此处二进制写出纯 LF + BOM
用法: python director_build.py <data_dir> <out_txt>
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
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.director_text import extract_file
EXCLUDE_FILES = {'character.cxt'}
SYSTEM_UI = _PretransRequiredProfile('PRETRANS_PROFILE_5089EC7BCFB7')
GAME_OVER_UI = {'画面をクリックするとタイトル画面に戻ります'}

def build(data_dir, out_txt):
    collected = []
    per_file = {}
    for fn in sorted(os.listdir(data_dir)):
        if not fn.lower().endswith(('.dxr', '.cxt', '.cst')):
            continue
        lines = extract_file(os.path.join(data_dir, fn))
        per_file[fn] = len(lines)
        for s in lines:
            if fn in EXCLUDE_FILES:
                continue
            if fn == 'system.dxr' and s in SYSTEM_UI:
                continue
            if fn == 'g_over.dxr' and s in GAME_OVER_UI:
                continue
            if s:
                collected.append((fn, s))
    seen = set()
    uniq = []
    for fn, s in collected:
        if s not in seen:
            seen.add(s)
            uniq.append(s)
    os.makedirs(os.path.dirname(out_txt), exist_ok=True)
    with open(out_txt, 'wb') as f:
        f.write(b'\xef\xbb\xbf')
        f.write('\n'.join(uniq).encode('utf-8'))
        f.write(b'\n')
    excl = os.path.join(os.path.dirname(out_txt), '..', __import__('os').environ.get('PRETRANS_PATH_D55357646CE0', 'work'), 'excluded.txt')
    with open(excl, 'w', encoding='utf-8') as f:
        for fn in sorted(os.listdir(data_dir)):
            pass
    print('per_file:', per_file)
    print('TOTAL unique lines:', len(uniq))
    return (uniq, per_file)
if __name__ == '__main__':
    data_dir = sys.argv[1]
    out_txt = sys.argv[2]
    build(data_dir, out_txt)
