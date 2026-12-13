import os, sys, glob
EXT = 'ext/cmp'

def rd(p):
    d = open(p, 'rb').read()
    if d[:2] in (b'\xff\xfe',):
        return d[2:].decode('utf-16-le', 'replace')
    try:
        s = d.decode('utf-16-le')
        if s.count('�') < len(s) * 0.05:
            return s
    except Exception:
        pass
    return d.decode('cp932', 'replace')

def rd_swap(p):
    d = open(p, 'rb').read()
    return d.decode('utf-16-be', 'replace')

def load_tables():
    cmds = set()

    def add_col(f, col, sw=False):
        s = rd_swap(f) if sw else rd(f)
        for l in s.replace('\r\n', '\n').split('\n'):
            if not l:
                continue
            parts = l.split(',')
            if len(parts) > col:
                cmds.add(parts[col])
    add_col(f'{EXT}/data/bg.txt', 0)
    add_col(f'{EXT}/data/bgm.txt', 0)
    add_col(f'{EXT}/data/se.txt', 0)
    add_col(f'{EXT}/data/change.txt', 0)
    add_col(f'{EXT}/data/chara.txt', 1)
    add_col(f'{EXT}/data/flag.txt', 0, sw=True)
    add_col(f'{EXT}/data/chart.txt', 0)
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
if __name__ == '__main__':
    cmds = load_tables()
    print('command entries:', len(cmds))
    print(sorted(list(cmds))[:20])
    for name in ['script1', 'script2', 'script3', 'script10', 'script1000']:
        s = rd(f'{EXT}/script/{name}.txt')
        lines = s.split('\n')
        nonempty = [l for l in lines if l.strip()]
        c = [l for l in nonempty if l in cmds]
        rest = [l for l in nonempty if l not in cmds]
        print(name, 'total', len(lines), 'nonempty', len(nonempty), 'cmds', len(c), 'rest', len(rest))
