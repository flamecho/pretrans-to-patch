"""生成「旧条目号索引」：把 references/ 里 `**A14. …**` 这类定义抽成一张表。

为什么需要它（2026-10-27）：手册里到处写「（A14）」「见 B22」，但**没有任何地方能查出
A14 是什么**——这些编号定义散在 S5-basics / S3-archive* / S6-lines* / S7-deliver-pitfalls
等十几本册子里，读者只能一册册翻。

口径（务必分清，这是历史上最容易混的一处）：
  · `A-decode.md` / `B-encoding-lines.md` 这类**带扩展名的是册名**；
  · 裸 `A14` / `B22` 是**条目号**，多册共用一套，同号可能被两册各用一次（合册遗留）。

用法：
  python tools/gen_legacy_ids.py                 # 刷新 skill 侧那份（工作版）
  python tools/gen_legacy_ids.py --out X.md      # 写到指定路径（构建期用）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
import collections
import io
import os
import re
SKILL = os.path.join(os.path.expanduser('~'), _ptp_config.value('input_ed4acdf0fc'), 'skills', 'vn-custom-bytecode-text')
DEFAULT_OUT = os.path.join(SKILL, 'references', '00-legacy-ids.md')
PAT = re.compile('^\\*\\*([ABCE])(\\d{1,2})[\\.．]\\s*(.+?)(?:\\*\\*|。|$)')

def collect(refs_dir):
    """→ {编号: [(册, 行号, 标题), …]}，同号多定义按册名排序。"""
    defs = collections.defaultdict(list)
    for dp, dn, fn in os.walk(refs_dir):
        for f in sorted(fn):
            if not f.endswith('.md'):
                continue
            rel = os.path.relpath(os.path.join(dp, f), refs_dir).replace('\\', '/')
            if rel == '00-legacy-ids.md':
                continue
            p = os.path.join(dp, f)
            for i, line in enumerate(io.open(p, encoding='utf-8', errors='replace'), 1):
                m = PAT.match(line)
                if m:
                    title = re.sub('^★+\\s*', '', m.group(3).strip().replace('**', ''))
                    defs[m.group(1) + m.group(2)].append((rel, i, title))
    return defs

def render(defs):
    order = {'A': 0, 'B': 1, 'C': 2, 'E': 3}
    rows, dup = ([], 0)
    for k in sorted(defs, key=lambda x: (order[x[0]], int(x[1:]))):
        lst = defs[k]
        if len(lst) > 1:
            dup += 1
        for j, (rel, _ln, title) in enumerate(lst):
            num = k if j == 0 else '%s·%d' % (k, j + 1)
            rows.append('| `%s` | %s | `%s` |' % (num, title.replace('|', '\\|'), rel))
    L = ['# 旧条目号索引（A / B / C / E + 数字）', '', '> **自动生成**（构建期重建）—— 不要手改：条目一改这张表就会过期。', '>', '> 解决的问题：手册里到处写「（A14）」「见 B22」，但**没有地方能查出 A14 是什么**。', '> 这些编号**不是册号**——册名一律写全文件名（`B-encoding-lines.md`），裸 `B4` 是条目号。', '> 同一编号可能被两册各用一次（历史合册遗留），重复的列成 `A14` / `A14·2`，**按上下文判断**。', '', '## 用法', '', '1. 看到 `（A14）` ⇒ 在本表搜 `A14`，得标题与所在册；', '2. 要点是「那条判据」不是编号 —— 编号只是历史锚点，老报告靠它对齐；', '3. 新写文档**优先写「册名 + 一句话」**，不要只写编号。', '', '## 一览（%d 种编号 / %d 处定义，其中 %d 种重号）' % (len(defs), sum((len(v) for v in defs.values())), dup), '', '| 编号 | 标题 | 定义于 |', '|---|---|---|'] + rows + ['']
    return ('\n'.join(L), len(defs), dup)

def generate(refs_dir, out_path):
    """→ (编号种数, 重号种数)。构建期调用入口。"""
    defs = collect(refs_dir)
    txt, n, dup = render(defs)
    io.open(out_path, 'w', encoding='utf-8', newline='\n').write(txt)
    return (n, dup)

def main():
    ap = argparse.ArgumentParser(description='生成旧条目号索引')
    ap.add_argument('--refs', default=os.path.join(SKILL, 'references'))
    ap.add_argument('--out', default=DEFAULT_OUT)
    a = ap.parse_args()
    n, dup = generate(a.refs, a.out)
    print('旧编号 %d 种（重号 %d 种）→ %s' % (n, dup, a.out))
if __name__ == '__main__':
    main()
