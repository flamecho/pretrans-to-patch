# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""ラスト・エスコート 〜黒蝶スペシャルナイト〜 全文本生成
用法：python tools/build_text.py <adv目录> <输出txt>
规则：一次点击=一行（69/6A/6B/6C 合并）；名札不入正文；正文完全相同的文件折叠只留首次；
      过滤操作提示行。输出 UTF-8 BOM + LF。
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
import sys, os, glob, hashlib, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import lastescort_vml as L
UI = _PretransRequiredProfile('PRETRANS_TEXT_D229B4EE5E60')[0]

def main(root, out, stat_path=None):
    files = sorted(glob.glob(os.path.join(root, '*.VML')), key=L.natkey)
    lines, seen, dup, stat = ([], {}, [], {})
    for f in files:
        name = os.path.basename(f)
        txt = [t for t, n, k in L.load(f) if t.strip() and t != UI]
        key = hashlib.md5('\n'.join(txt).encode()).hexdigest()
        if txt and key in seen:
            dup.append((name, seen[key]))
            continue
        if txt:
            seen[key] = name
        stat[name] = len(txt)
        lines.extend(txt)
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write('\n'.join(lines) + '\n')
    if stat_path:
        json.dump({'files': stat, 'collapsed': dup, 'lines': len(lines)}, open(stat_path, 'w'), ensure_ascii=False)
    print(f'保留 {len(stat)} 个文件 / 折叠 {len(dup)} 个 / 行数 {len(lines)}')
if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
