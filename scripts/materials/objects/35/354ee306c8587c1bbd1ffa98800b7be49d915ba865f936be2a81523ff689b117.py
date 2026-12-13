# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""月ノ光太陽ノ影 (PC/ATL engine) 全文本提取

源：`scene.db` = SQLite（引擎 exe 内静态链 SQLite，SQL 形如
      SELECT text FROM talkText WHERE talkId=? AND sceneId=? ORDER BY phrase
      SELECT eval,text,no FROM choice WHERE sceneId=? AND choiceId=? ORDER BY no
      SELECT target,name FROM talk WHERE talkId=? and sceneId=?）
所以 scene.db 即运行时剧本库，无需解密 script.axr。

规则（见 skill §0）：
  · 一次点击 = 一行：按 scene → line.lineNo 顺序；type=1→talkText，type=6→choice
  · type=0(制作注记/SE)/2(二进制命令)/3,4(Lua脚本)/5(场景跳转) 全部跳过
  · 同一 talk 多 phrase（ORDER BY phrase）**顺序拼接**（本作 16 条有 phrase=1）
  · 行内 `\\i`（对话起始样式符，恒在 `「` 后 index==1）剥除
  · 主角名宏（可改名，NameEditOnStart=1）：%NA00%→藤原(姓) %NA03%→美希(名) %NA01%→空
  · 不加说话人前缀；保留日文原文；输出 UTF-8 BOM / 纯 LF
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
import sqlite3
import sys
NAME_MAP = {'%NA00%': '藤原', '%NA03%': '美希', '%NA01%': ''}
LINE_FIX = _PretransRequiredProfile('PRETRANS_PROFILE_6760CD8611FC')

def dec(b):
    if b is None:
        return ''
    if isinstance(b, str):
        return b
    if isinstance(b, (int, float)):
        return str(b)
    return b.decode('cp932')

def clean(s):
    s = s.replace('\\i', '')
    for k, v in NAME_MAP.items():
        s = s.replace(k, v)
    s = s.replace('\r', '').replace('\n', '')
    return LINE_FIX.get(s, s)

def main():
    db = sys.argv[1] if len(sys.argv) > 1 else 'scene.db'
    out = sys.argv[2] if len(sys.argv) > 2 else 'out.txt'
    c = sqlite3.connect('file:%s?mode=ro&immutable=1' % db, uri=True)
    c.text_factory = lambda b: b
    lines = []
    n_talk = n_choice = n_super = 0
    for sc, in c.execute('select sceneId from scene order by sceneId'):
        rows = c.execute('select lineNo,type,param from line where sceneId=? order by lineNo, type, param', (sc,)).fetchall()
        maxp = {}
        for _ln, ty, pa in rows:
            if ty == 1:
                maxp[_ln] = max(maxp.get(_ln, -1), int(dec(pa)))
        for _ln, ty, param in rows:
            if ty == 1:
                tid = int(dec(param))
                if tid != maxp[_ln]:
                    n_super += 1
                    continue
                rows2 = c.execute('select text from talkText where sceneId=? and talkId=? order by phrase', (sc, tid)).fetchall()
                if not rows2:
                    continue
                txt = clean(''.join((dec(r[0]) for r in rows2)))
                if txt:
                    lines.append(txt)
                    n_talk += 1
            elif ty == 6:
                cid = int(dec(param))
                seen = set()
                for t, in c.execute('select text from choice where sceneId=? and choiceId=? order by no', (sc, cid)):
                    ct = clean(dec(t))
                    if ct and ct not in seen:
                        seen.add(ct)
                        lines.append(ct)
                        n_choice += 1
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('talk %d / choice %d / 被覆盖行 %d / total %d -> %s' % (n_talk, n_choice, n_super, len(lines), out))
if __name__ == '__main__':
    main()
