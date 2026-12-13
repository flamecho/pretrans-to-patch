"""クランク・イン (PSV / PCSG00941) 剧本行分类/校验。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, re, sys, glob
EXT = 'ext/cmp'
PUNCT = set('「」『』（）()、。！？…―～♪ー' + chr(92) + '/’“”')

def rd(p):
    d = open(p, 'rb').read()
    return d.decode('utf-16-le', 'replace')

def rd_swap(p):
    return open(p, 'rb').read().decode('utf-16-be', 'replace')
ROLE_WORDS = set(_ptp_config.value('text_data_5740f3fa28').split())
EXTRA_NAMES = set(['？？？', '???'])

def load_cmds():
    cmds = set()

    def add(f, col, sw=False):
        s = rd_swap(f) if sw else rd(f)
        for l in s.replace('\r\n', '\n').split('\n'):
            if not l:
                continue
            p = l.split(',')
            if len(p) > col:
                cmds.add(p[col])
    add(f'{EXT}/data/bg.txt', 0)
    add(f'{EXT}/data/bgm.txt', 0)
    add(f'{EXT}/data/se.txt', 0)
    add(f'{EXT}/data/change.txt', 0)
    add(f'{EXT}/data/chara.txt', 1)
    add(f'{EXT}/data/flag.txt', 0, True)
    add(f'{EXT}/data/chart.txt', 0)
    s = rd(f'{EXT}/data/scrlst.txt')
    for l in s.split('\r\n'):
        p = l.split(',')
        if p and p[0]:
            cmds.add(p[0])
    for f in glob.glob(f'{EXT}/script/*_l.txt'):
        for l in rd(f).replace('\r\n', '\n').split('\n'):
            if ':' in l:
                cmds.add(l.split(':', 1)[1].strip())
    return cmds
CMDS = load_cmds()

def has_punct(l):
    return any((c in PUNCT for c in l))

def is_name(l):
    if l in EXTRA_NAMES or l in ROLE_WORDS:
        return True
    if has_punct(l):
        return False
    if '\u3000' in l and len(l) <= 14:
        return True
    return False

def classify_line(l):
    if not l.strip():
        return 'blank'
    if l in CMDS:
        return 'cmd'
    if re.match('^\\d+:', l):
        return 'label'
    if is_name(l):
        return 'name'
    return 'text'
if __name__ == '__main__':
    rows = [l.split(',') for l in rd(f'{EXT}/data/scrlst.txt').split('\r\n') if l]
    ok = 0
    bad = []
    for r in rows:
        if len(r) < 4 or not r[3].isdigit():
            continue
        name = r[1]
        exp = int(r[3]) - int(r[2])
        p = f'{EXT}/script/{name}.txt'
        if not os.path.exists(p):
            continue
        ls = [l for l in rd(p).split('\n') if l.strip()]
        kinds = [classify_line(l) for l in ls]
        nlab = 0
        for l in reversed(ls):
            if classify_line(l) == 'cmd' and l in CMDS and re.match('^[A-Za-z0-9_]+$', l):
                nlab += 1
            else:
                break
        txt = [l for l, k in zip(ls, kinds) if k == 'text']
        if len(txt) + (1 if nlab >= 2 else 0) == exp:
            ok += 1
        else:
            bad.append((name, exp, len(txt), nlab))
    print('match', ok, 'of', ok + len(bad))
    for x in bad[:35]:
        print(' ', x)
