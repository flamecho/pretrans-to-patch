# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""SCPT 目录 -> 最终全文本（一行 = 一次点击）

规则：
  - 控制码 ▼(0x81A5) ∋(0x81B9) ⊆(0x81BA) ∈(0x81B8) 视作 message box 分隔 -> 拆行
  - 行内 \\n 合并（同一框内换行）
  - 行首 [主人公] 删除（不加说话人前缀）
  - 行内 [主人公] 替换为主角名 エンジュ
  - 丢弃非日文行、空行
"""
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.etoile_text import LABEL
HEROINE = 'エンジュ'
CTRL = re.compile('[\\u25bc\\u220b\\u2286\\u2208]|#t\\d')
COLOR = re.compile('#c\\d+')
JP = re.compile('[\\u3040-\\u30ff\\u4e00-\\u9fff]')

def boxes(blob):
    """返回 [message_box_text, ...]"""
    out = []
    for m in LABEL.finditer(blob):
        st = m.end()
        en = blob.find(b'\x00', st)
        if en < 0:
            continue
        raw = blob[st:en]
        if not raw or b'\x00' in raw:
            continue
        try:
            s = raw.decode('cp932')
        except UnicodeDecodeError:
            continue
        for part in CTRL.split(s):
            t = ''.join((x.strip() for x in part.split('\n')))
            t = t.strip()
            if t.startswith('#c') and t.endswith('#c0') and (len(COLOR.sub('', t)) <= 12):
                continue
            t = COLOR.sub('', t)
            t = re.sub('^\\[主人公\\]', '', t)
            t = t.replace('[主人公]', HEROINE)
            t = t.strip()
            if not t:
                continue
            if not JP.search(t) and out and all((ch in '。、，．』」）！？…' for ch in t)):
                out[-1] += t
                continue
            if not JP.search(t):
                continue
            t = re.sub('^[。、，．]+', '', t)
            t = t.strip()
            if not t or 'システムメッセージ' in t or 'ﾎﾞﾘｭｰﾑ' in t or ('本編用アイテム' in t):
                continue
            while t.count('『') > t.count('』'):
                t = t[::-1].replace('『', '', 1)[::-1].strip()
            while t.count('「') > t.count('」'):
                t = t[::-1].replace('「', '', 1)[::-1].strip()
            if t:
                out.append(t)
    return out

def main():
    src = sys.argv[1] if len(sys.argv) > 1 else __import__('os').environ.get('PRETRANS_PATH_2B98663971C1', 'work')
    dst = sys.argv[2] if len(sys.argv) > 2 else __import__('os').environ.get('PRETRANS_PATH_06E84730DFDC', 'input/final.txt')
    total = 0
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as fp:
        for f in sorted(os.listdir(src)):
            if not f.endswith('.scpt'):
                continue
            for line in boxes(open(os.path.join(src, f), 'rb').read()):
                fp.write(line + '\n')
                total += 1
    print('lines=%d -> %s' % (total, dst))
if __name__ == '__main__':
    main()
