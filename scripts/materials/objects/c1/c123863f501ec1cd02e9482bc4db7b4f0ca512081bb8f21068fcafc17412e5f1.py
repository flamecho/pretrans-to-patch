# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""メサイア～パラノイア・パラドックス～（PC 2008 / GsWin「DataPack5」+ Scw5.x）文本提取器。

容器与脚本格式见 `tools/gspak.py`（PAK 头 0x48 + LZSS 索引；SCW 头 0x3C + LZSS 体，
体＝instr/string/label 三张表 + 三段数据）。

文本单位（L1：记录自定界 ＋ 交叉验证）：
    SCW 的 **string 表**按脚本书写顺序排列，一条消息＝一条串：
      `#F【名前】#F
本文`（台词；名字与正文在同一条串里，引擎没有独立名字字段）
      纯本文（地の文／游戏内说明）
    交叉验证（均为结构量，不看语感）：
      ① 4,425 条台词串中 4,264 条其后紧跟一条**语音 id 串**（与 VOICE.PAK 条目同名）；
      ② 4,425 条台词串里 4,424 条只有 1 个 `
`（名字段分隔），仅 1 条含 2 个「」（源文如此）；
      ③ 地の文串 2,497 条中 2,426 条以句读收尾（其余 71 条＝章节标题卡／游戏内说明，逐条人工核对）；
      ④ 引擎类名 `CSsMessage` / `CSsMessageHistory`（回看一条一行）。
    ⇒ 一条串 = 一个 `CSsMessage` = 一次点击 = 一个文本框 = 一行。

取舍（全部按类型字段／结构量，不按内容相似度）：
    · 台词串（`#F【…】#F` 前缀）→ 收，名字印在正文框内 ⇒ 保留并接在同行（`【名前】「…」`）
    · 地の文／说明串（含日文且非标记前缀）→ 收
    · 章节标题卡：位于该脚本 string 表**第 0 条**且为纯 ASCII（`one night satisfaction` 等）→ 收
    · 稿件标记串（以 `■□◆◇※◎★` 或 `①〜⑳` 开头）→ 剔（作者批注，不上屏）
    · 语音 id / 立绘·背景·音效·BGM 名 / label / 脚本名 / 纯 ASCII 资源名 → 剔
    · 整个脚本不收：`Sys*`（系统 UI）、`_BG*`／`_Fog*`／`_Morning`／`_Night`（演出辅助）、
      `AAA`／`AHO`／`Test`（调试）

用法：
    python tools/messiah_pp_extract.py <Scr.pak> <out.txt> [--graphic ...] [--voice ...] [--se ...] [--bgm ...]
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
import struct
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib.gspak import Pak, Scw
NAME_TAG = re.compile('^#F(【[^】]*】)#F\\n?')
CTRL = re.compile('#[A-Za-z]')
RUBY = re.compile('#<[^>]*>')
MARK = re.compile('^[①-⑳㉑-㉟■□◆◇※◎★]')
ANNOT = _PretransRequiredProfile('PRETRANS_PROFILE_20FD7F4AEA66')
ASCII_ONLY = re.compile('^[\\x20-\\x7e]*$')
JP = re.compile('[^\\x00-\\x7f]')
SKIP_SCRIPT = re.compile('^(Sys|_|AAA$|AHO$|Test$|CardGameMain$|CardGameOld$)')

def classify_scripts(pak):
    """返回 (参与脚本列表, 被剔脚本列表)。"""
    keep, drop = ([], [])
    for name, off, ln in pak.entries:
        (drop if SKIP_SCRIPT.match(name) else keep).append(name)
    return (keep, drop)

def script_strings(pak, name):
    return Scw(pak.read(name))

def main():
    src, dst = (sys.argv[1], sys.argv[2])
    args = sys.argv[3:]

    def opt(flag):
        return args[args.index(flag) + 1] if flag in args else None
    gp = opt('--graphic')
    vp = opt('--voice')
    sp = opt('--se')
    bp = opt('--bgm')
    gnames = {n.upper() for n, o, l in Pak(gp).entries} if gp else set()
    vnames = {n.upper() for n, o, l in Pak(vp).entries} if vp else set()
    snames = {n.upper() for n, o, l in Pak(sp).entries} if sp else set()
    bnames = {n.upper() for n, o, l in Pak(bp).entries} if bp else set()
    pak = Pak(src)
    scrnames = {n.upper() for n, o, l in pak.entries}
    keep, drop_scripts = classify_scripts(pak)
    lines = []
    stats = []
    total_drop = {'voice': 0, 'graphic': 0, 'se': 0, 'bgm': 0, 'label': 0, 'mark': 0, 'annot': 0, 'symbol': 0, 'empty': 0}
    total_keep = 0
    for fname in keep:
        try:
            scw = script_strings(pak, fname)
        except Exception as e:
            print('FAIL %s %s' % (fname, e))
            continue
        labels = {x.upper() for x in scw.labels}
        kept = 0
        drop = dict.fromkeys(total_drop, 0)
        for idx, raw in enumerate(scw.strings):
            t = raw.strip()
            if not t:
                drop['empty'] += 1
                continue
            u = t.upper()
            if u in vnames:
                drop['voice'] += 1
                continue
            if u in gnames:
                drop['graphic'] += 1
                continue
            if u in snames:
                drop['se'] += 1
                continue
            if u in bnames:
                drop['bgm'] += 1
                continue
            if u in labels or u in scrnames:
                drop['label'] += 1
                continue
            if MARK.match(t):
                drop['mark'] += 1
                continue
            if t in ANNOT:
                drop['annot'] += 1
                continue
            if ASCII_ONLY.match(t):
                if idx == 0 and u not in labels and (u not in scrnames):
                    lines.append(t.replace('\n', ''))
                    kept += 1
                else:
                    drop['symbol'] += 1
                continue
            m = NAME_TAG.match(t)
            if m:
                body = RUBY.sub('', CTRL.sub('', t[m.end():]))
                lines.append(m.group(1) + body.replace('\n', ''))
            else:
                body = RUBY.sub('', CTRL.sub('', t))
                lines.append(body.replace('\n', ''))
            kept += 1
        for k in total_drop:
            total_drop[k] += drop[k]
        total_keep += kept
        stats.append((fname, kept, drop, len(scw.strings)))
    with open(dst, 'w', encoding='utf-8-sig', newline='\n') as fp:
        fp.write('\n'.join(lines) + '\n')
    for n, k, d, tot in stats:
        print('%-18s 收 %-5d / 串 %-5d 剔 %s' % (n, k, tot, d))
    print('参与脚本 %d（剔脚本 %d 个: %s）' % (len(keep), len(drop_scripts), ' '.join(drop_scripts[:8])))
    print('收 %d 行；剔 %s' % (total_keep, total_drop))
    print('TOTAL lines=%d bytes=%d chars=%d' % (len(lines), os.path.getsize(dst), sum((len(x) for x in lines))))
if __name__ == '__main__':
    main()
