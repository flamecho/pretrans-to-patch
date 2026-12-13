raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
pass
import io
import os
import re
import shutil
import sys
SKILL = os.path.expanduser(_ptp_config.value('input_4842e1f582'))
MEM = _ptp_config.value('input_8cd9e13370')
MAP = {'03h2b': 'engines/unity.md', '03h2': 'engines/unity.md', '03h': 'engines/unity.md', '03d5': 'layout.md', '03d4': 'names-and-macros.md', '03d3': 'names-and-macros.md', '03d2': 'layout.md', '03d': 'layout.md', '03g': 'script-structure.md', '03f2': 'names-and-macros.md', '03f': 'decode.md', '03c2': 'archives.md', '03c': 'archives.md', '03b2': 'archives.md', '03b': 'archives.md', '03a2': 'decode.md', '03a': 'decode.md', '02d': 'script-structure.md', '02c': 'script-structure.md', '02b': 'engines/stcm2l.md', '01e': 'engines/images.md', '01d': 'platforms/switch-nca.md', '01c': 'decode.md', '01b': 'platforms/psv-pfs.md', '04c': 'verification.md', '04b': 'verification.md', '04a': 'verification.md', '05b': 'workspace.md', '00c3': 'layout-cases.md', '00c2': 'script-cases.md', '00c': 'layout-cases.md', '00b2': 'verification-cases.md', '00b': 'verification.md', '00d': 'decode-cases.md', '00e': 'script-cases.md', '00f': 'layout-cases.md', '00i': 'decode-cases.md', '00j': 'decode-cases.md'}
ALT = '|'.join(sorted(MAP, key=len, reverse=True))
RX_NUM = re.compile('(?<![%\\w\\-.])(?:' + ALT + ')(?![\\w\\-])')
RX_TITLE = re.compile('^(#+ )0[0-9][a-z]\\d?[a-z]? · ', re.M)
RX_HIST = [(re.compile('^> (?:由|从) `[^`]+`[^。\\n]*?拆出（[^）]*）[。，]?\\s*', re.M), '> ')]

def clean_text(t):
    n = {'num': 0, 'title': 0, 'hist': 0, 'ws': 0}
    t, k = re.subn('^# 项目 _trans —— ', '# ', t, flags=re.M)
    n['hist'] += k
    t2 = RX_TITLE.sub('\\1', t)
    if t2 != t:
        n['title'] += len(RX_TITLE.findall(t))
        t = t2
    for pat, rep in RX_HIST[:1]:
        t, k = pat.subn(rep, t)
        n['hist'] += k
    t, k = re.subn('（20\\d\\d-\\d\\d-\\d\\d[^）]*拆出[^）]*）', '', t)
    n['hist'] += k
    t, k = re.subn('（已拆出[^）]*）', '', t)
    n['hist'] += k
    t, k = re.subn('^(#{1,6} .*?)⇒ 已拆出\\s*$', '\\1', t, flags=re.M)
    n['hist'] += k
    t, k = re.subn('> ★ \\*\\*本节已拆出\\*\\*（[^）]*）⇒ ', '> ', t)
    n['hist'] += k
    t, k = re.subn('\\*\\*已拆到 `([^`]+)`\\*\\*（[^）]*）', '**见 `\\1`**', t)
    n['hist'] += k
    t, k = re.subn('⇒ 已拆到 \\*\\*`([^`]+)`\\*\\*（[^）]*）', '⇒ 见 **`\\1`**', t)
    n['hist'] += k
    t, k = re.subn('⇒ 已拆至 \\*\\*`([^`]+)`\\*\\*（[^）]*）', '⇒ 见 **`\\1`**', t)
    n['hist'] += k
    t, k = re.subn('已拆出 ⇒ `([^`]+)`', '见 `\\1`', t)
    n['hist'] += k
    t, k = re.subn('（⇒ 已拆到 \\*\\*`([^`]+)`\\*\\*，[^）]*）', '（⇒ 见 **`\\1`**）', t)
    n['hist'] += k
    t, k = re.subn('已拆出，避免本册超 10 KB', '', t)
    n['hist'] += k
    t, k = re.subn('^> 20\\d\\d-\\d\\d-\\d\\d 拆分：[^\\n]*?已移入 `([^`]+)`[^\\n]*$', '> 见 `\\1`。', t, flags=re.M)
    n['hist'] += k
    t, k = re.subn('^> 20\\d\\d-\\d\\d-\\d\\d 拆分：[^\\n]*$', '', t, flags=re.M)
    n['hist'] += k

    def rep(m):
        return '`%s`' % MAP[m.group(0)]

    def sub(m):
        before = m.string[max(0, m.start() - 1):m.start()]
        return MAP[m.group(0)] if before == '`' else rep(m)
    t = re.sub('`(0[0-9][a-z0-9]*)/(0[0-9][a-z0-9]*)`', lambda m: '`%s` / `%s`' % (MAP.get(m.group(1), m.group(1)), MAP.get(m.group(2), m.group(2))), t)
    t = re.sub('`(0[0-9][a-z0-9]*)`/(0[0-9][a-z0-9]*)', lambda m: '`%s` / `%s`' % (MAP.get(m.group(1), m.group(1)), MAP.get(m.group(2), m.group(2))), t)
    t2 = RX_NUM.sub(sub, t)
    if t2 != t:
        n['num'] += len(RX_NUM.findall(t))
        t = t2
    t = re.sub('(?<!`)``(?!`)', '`', t)
    return (t, n)
WS_REPL = [('（本工作区犯过）', '（真实事故）'), ('（本工作区真踩过 36 处）', '（实测踩过 36 处）'), ('（本工作区已成功；旧记录曾失败）', '（实测已成功；旧记录曾失败）'), ('（本工作区首次成功；OZMAFIA 失败过）', '（实测成功；OZMAFIA 这套做法失败）'), ('⚠ **本工作区实测', '⚠ **实测'), ('**D3. 本工作区有并行 agent**', '**D3. 工作区可能同时有别的 agent 在跑**'), ('**反例（本工作区实际踩过）**', '**反例（实际踩过）**'), ('**并行 agent**：本工作区可能同时有别的 agent 在跑', '**并行 agent**：若工作区同时有别的 agent 在跑'), ('本项目里只对应 1 作的自研引擎', '只对应单一作品的自研引擎')]
FENCE = re.compile('^\\s*`{3,}')

def _fix_fences(ls):
    """把 `lang / 单独 ` 还原成三反引号。只改行内容，不改行数。"""
    n = 0
    for i, l in enumerate(ls):
        m = re.match('^(\\s*)(`{1,2})([a-zA-Z]+)\\s*$', l)
        if m:
            ls[i] = m.group(1) + '```' + m.group(3)
            n += 1
        elif l.strip() in ('`', '``'):
            ls[i] = (l[:len(l) - len(l.lstrip())] or '') + '```'
            n += 1
    return (ls, n)

def _fix_blank(ls):
    """表格 / 标题 / 围栏前补空行（围栏内不处理）。"""
    out = [ls[0]] if ls else []
    in_f = bool(FENCE.match(ls[0])) if ls else False
    n = 0
    for l in ls[1:]:
        prev = out[-1]
        s = l.strip()
        need = False
        if not in_f:
            if FENCE.match(l):
                in_f = True
                need = bool(prev.strip()) and (not FENCE.match(prev))
            elif s.startswith('|') and (not prev.strip().startswith('|')):
                need = bool(prev.strip())
            elif re.match('^#{1,6} ', s) and prev.strip() and (not prev.startswith('#')):
                need = True
        elif FENCE.match(l):
            in_f = False
        if need:
            out.append('')
            n += 1
        out.append(l)
    return (out, n)

def _fix_tail(ls):
    n = 0
    for i, l in enumerate(ls):
        if l != l.rstrip(' \t') and l.strip():
            ls[i] = l.rstrip()
            n += 1
    return (ls, n)

def layout(ls):
    """三段独立 pass：围栏 → 空行 → 行尾。每段自身幂等。"""
    total = 0
    ls, k = _fix_fences(ls)
    total += k
    ls, k = _fix_blank(ls)
    total += k
    ls, k = _fix_tail(ls)
    total += k
    if sum((1 for l in ls if FENCE.match(l))) % 2:
        pass
    return (ls, total)

def process(base, dry=False):
    tot = {'num': 0, 'title': 0, 'hist': 0, 'ws': 0, 'layout': 0, 'files': 0}
    for dp, dn, fn in os.walk(base):
        if os.path.basename(dp) in ('scripts', '__pycache__'):
            continue
        for f in sorted(fn):
            if not f.endswith('.md'):
                continue
            if re.match('20\\d\\d-\\d\\d-\\d\\d\\.md$', f):
                continue
            p = os.path.join(dp, f)
            raw = io.open(p, encoding='utf-8', errors='replace').read()
            t, n = clean_text(raw)
            for a, b in WS_REPL:
                if a in t:
                    t = t.replace(a, b)
                    n['ws'] += 1
            ls, nl = layout(t.split('\n'))
            n['layout'] = nl
            new = '\n'.join(ls)
            if new != raw:
                tot['files'] += 1
                for k in ('num', 'title', 'hist', 'ws', 'layout'):
                    tot[k] += n.get(k, 0)
                if not dry:
                    io.open(p, 'w', encoding='utf-8', newline='').write(new)
    return tot

def main():
    dry = '--dry-run' in sys.argv
    bak = _ptp_config.value('input_088ac992ed')
    if not dry and (not os.path.isdir(bak)):
        os.makedirs(bak, exist_ok=True)
        shutil.copytree(SKILL, os.path.join(bak, 'skill'))
        for f in os.listdir(MEM):
            if re.fullmatch('(MEMORY|WORKS|TOOLS|ENGINES[-0-9a-z]*)\\.md', f):
                shutil.copy2(os.path.join(MEM, f), os.path.join(bak, f))
        print('已备份源 →', bak)
    targets = [(SKILL, 'skill')]
    for base, label in targets:
        if not os.path.isdir(base):
            continue
        tot = process(base, dry)
        print('== %s' % label)
        print('   改动 %d 册｜旧编号 %d｜标题 %d｜沿革 %d｜措辞 %d｜排版 %d' % (tot['files'], tot['num'], tot['title'], tot['hist'], tot['ws'], tot['layout']))
    return 0
if __name__ == '__main__':
    sys.exit(main())
