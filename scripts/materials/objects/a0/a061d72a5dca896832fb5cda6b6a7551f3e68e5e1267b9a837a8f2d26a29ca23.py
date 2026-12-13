# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""ビルシャナ戦姫 ～源平飛花夢想～ (NS, 本体) → 全文本

链路：romfs/common/{script.memfs,script.membody}
  memfs：`RSON` + 0x10 起重复 `{u32 tag=0x2002C800, u32 off, u32 size}`
  membody：每项 `RZ` + 2 字节长度 + zlib(deflate) → **UTF-8 BOM 纯文本脚本**
          （157/158 是 RZ；1 项是未压缩纯文本，两路都要吃）

脚本语法（本作实测，与 FD《一樹の風》同族）：
  纯文本行       ＝ 正文
  <KW> / #KW     ＝ 等待点击 ⇒ **一框结束**（两者同义，本作 #KW 59 处）
  <WinClear>     ＝ 清框（跟在 <KW> 后，不产生行）
  <命令 …>       ＝ 演出/控制；`//` 行注释；`/* */` 块注释；[label] 标签
  ｛名前｝       ＝ 行首名札（游戏另开名字窗 ⇒ 丢弃）
  #R(基底,よみ)  ＝ ルビ；只删标记，基底汉字保留
  #C(TR,0xff…)   ＝ 色标；整段删
  #T1 / #T2 / #T0 ＝ **名前差分の取词切换**（不是立绘标签！）
      #T1 ＝ 默认名版（正文里直接写「義経」）
      #T2 ＝ 改名版（正文写 ${FirstName} 宏）
      #T0 ＝ 共通段
      ⇒ 一次通关只显示一支，故**保留 #T1/#T0、丢弃 #T2**（默认名口径）
  ${FirstName} / ${FirstNameSub} ＝ 主角名宏，默认值 **義経**（证据见报告 §4）

判定：一条 <KW> ＝ 一次点击 ＝ 一行；框内真实换行与字面 \\n 一律合并。
"""
import os
import re
import sys
import zlib
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, 'tools')
from _lib.matsurika_extract import parse_memfs
PLACEHOLDERS = {'スクリプト中で使用されていません。'}
stats_note = {}
DEFAULT_NAME = '義経'
DEFAULT_NAME_SUB = DEFAULT_NAME
BLOCK = re.compile('<KW>|#KW')
TAG = re.compile('<[^<>]*>')
TAG_OPEN = re.compile('<[^<>\\n]*$')
NAMEPLATE = re.compile('｛[^｝\\n]*｝')
RUBY = re.compile('#R\\([^)]*\\)')
COLOR = re.compile('#C\\([^)]*\\)')
CHARA_TAG = re.compile('#[Tt]\\d+')
TAG_T = re.compile('^\\s*#T(\\d)\\s?(.*)$')
LABEL = re.compile('^\\[[^\\]]*\\]\\s*$')
COMMENT = re.compile('^\\s*//')
BLOCKCOMMENT = re.compile('/\\*.*?\\*/', re.S)
LINE_COMMENT = re.compile('\\s*//.*$')
SLTADD = re.compile('^<SltAdd\\s+\\d+\\s*,\\s*[^,]+,\\s*(.*?)\\s*>\\s*$')
MACRO = re.compile('\\$\\{(FirstNameSub|FirstName)\\}')

def read_entry(body, off, size):
    raw = body[off:off + size]
    if raw[:2] == b'RZ':
        return zlib.decompressobj().decompress(raw[6:])
    return raw

def clean_line(s):
    """单行去标记。

    ★ 顺序要紧：**先砍 `//` 行尾注释，再剥命令**。
      注释里会内嵌命令（`<Mov GAMEINT_CurrentRouteId,0>	// …共通ルートは<Mov …>として下さい)`），
      先剥标签会把注释里的命令当正文留下（残留 `として下さい)`）。
    ★ 行首命令按「最后一个 >」整段剥——条件式里有裸 `<`（`<If x,(GAMEINT_a < 140)`）。
    """
    if '//' in s:
        s = s[:s.index('//')].strip()
        if not s:
            return ''
    if s.startswith('<'):
        k = s.rfind('>')
        if k < 0:
            return ''
        s = s[k + 1:]
        s = s.lstrip('｛｝{} ')
    s = TAG.sub('', s)
    s = TAG_OPEN.sub('', s)
    s = NAMEPLATE.sub('', s)
    s = LINE_COMMENT.sub('', s)
    s = COLOR.sub('', s)
    s = RUBY.sub('', s)
    s = CHARA_TAG.sub('', s)
    return s.strip()

def slt_text(s):
    """`<SltAdd 序号,标签,选项文本>` → 选项文本（本作 181 条真选项）。"""
    m = SLTADD.match(s)
    if not m:
        return None
    return m.group(1).strip()

def blocks(text):
    """按 <KW>/#KW 切框，返回每框（含 #T 变体裁决、去标记、合并）的文本。"""
    text = BLOCKCOMMENT.sub('', text)
    text = re.sub('//[^\\n]*', '', text)
    for p in BLOCK.split(text):
        variant = None
        units, cur, dropped = ([], [], [])
        kept_any = False
        for raw_ln in p.split('\n'):
            s = raw_ln.strip()
            if not s:
                continue
            if COMMENT.match(s) or LABEL.match(s):
                continue
            if '/*' in s:
                s = s[:s.index('/*')].strip()
                if not s:
                    continue
            m = TAG_T.match(s)
            if m:
                variant = int(m.group(1))
                s = m.group(2).strip()
                if not s:
                    continue
            ch = slt_text(s)
            if ch is not None:
                if cur:
                    units.append(cur)
                    cur = []
                if variant != 2 and ch:
                    units.append([ch])
                    kept_any = True
                continue
            s = clean_line(s)
            if not s:
                continue
            if variant == 2:
                dropped.append(s)
            else:
                cur.append(s)
                kept_any = True
        if cur:
            units.append(cur)
        if not kept_any and dropped:
            units.append(dropped)
        for u in units:
            t = ''.join(u)
            t = MACRO.sub(lambda m: DEFAULT_NAME_SUB if m.group(1) == 'FirstNameSub' else DEFAULT_NAME, t)
            t = t.replace('\ufeff', '').strip()
            t = re.sub('[｛｝{}]', '', t).strip()
            if t == 'スクリプト中で使用されていません。':
                stats_note['placeholder'] = stats_note.get('placeholder', 0) + 1
                continue
            if t:
                yield t

def main():
    root = sys.argv[1] if len(sys.argv) > 1 else 'romfs/common'
    out_path = sys.argv[2] if len(sys.argv) > 2 else 'out.txt'
    ents = parse_memfs(os.path.join(root, 'script.memfs'))
    body = open(os.path.join(root, 'script.membody'), 'rb').read()
    out, stats = ([], {'scripts': len(ents), 'empty': 0, 'binary': 0, 't_only': 0})
    for off, size in ents:
        b = read_entry(body, off, size)
        if b.count(0) > 4:
            stats['binary'] += 1
            continue
        try:
            raw = b.decode('utf-8-sig')
        except UnicodeDecodeError:
            stats['binary'] += 1
            continue
        if raw.lstrip()[:1] == '{':
            stats['json'] = stats.get('json', 0) + 1
            continue
        for c in blocks(raw):
            if c.startswith('{"') or '�' in c:
                continue
            out.append(c)
    d = os.path.dirname(out_path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8-sig', newline='\n') as w:
        w.write('\n'.join(out) + '\n')
    print('scripts %(scripts)d / binary %(binary)d / lines' % stats, len(out))
if __name__ == '__main__':
    main()
