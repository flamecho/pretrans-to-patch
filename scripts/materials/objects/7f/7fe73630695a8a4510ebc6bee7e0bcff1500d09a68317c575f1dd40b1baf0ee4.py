raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
import json, re, sys
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_3e23883a2c'))
raw = (w / 'scriptDatas_Asset.json').read_bytes()
p = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
sc = {k: raw[a:b].decode('utf8') for k, (a, b) in p.items()}
g = {k: [] for k in p}
refs = []
for k, s in sc.items():
    for l in s.splitlines():
        if l.startswith('@@call') or l.startswith('@@selectlabel'):
            d = json.loads(l[l.index('{'):])
            target = d.get('id') if l.startswith('@@call') else d.get('call')
            if target:
                g[k].append(target)
                refs.append((k, target))
roots = ['__NewGame::badegg', '__NewGame::as01bernardo', '__NewGame::as02luchino', '__NewGame::as03giulio', '__NewGame::as04ivan']
seen = set()
order = []

def walk(n):
    if n in seen:
        return
    seen.add(n)
    order.append(n)
    for m in g.get(n, []):
        walk(m)
for r in roots:
    walk(r)
print('roots', roots, 'reachable', len(seen), 'physical', len(p), 'edges', len(refs), 'unique_edges', len(set(refs)), 'missing', sorted(seen - set(p)))
un = [k for k in p if k not in seen]
print('unreachable', len(un))
for k in sorted(un):
    n = sum((1 for i, l in enumerate(sc[k].splitlines()) if l.startswith('\t') and (i == 0 or not sc[k].splitlines()[i - 1].startswith('\t'))))
    print(k, 'runs', n, 'calls', g[k][:10])
lab = Counter()
label_ex = {}
all_text = []
rune = Counter()
ext = Counter()
for k, s in sc.items():
    for i, l in enumerate(s.splitlines()):
        if l.startswith('@@message'):
            d = json.loads(l[l.index('{'):])
            label = d.get('label', '')
            lab[label] += 1
            if label and label not in label_ex:
                label_ex[label] = (k, i, l)
        if l.startswith('\t'):
            all_text.append(l[1:])
            rune.update(l[1:])
print('label count', len(lab))
print('labels all', list(lab.items()))
print('sample alphabet labels', [(x, label_ex[x]) for x in lab if re.search('[A-Za-z0-9]', x)][:25])
print('source specials', [(f'U+{ord(c):04X}', c, n) for c, n in rune.items() if ord(c) < 32 or ord(c) == 127 or 57344 <= ord(c) <= 63743 or (c in '�〓')])
print('halfwidth kana', [(c, n) for c, n in rune.items() if 65377 <= ord(c) <= 65439])
print('backslash', rune.get('\\', 0), 'dollar', rune.get('$', 0), 'LT', rune.get('<', 0), 'GT', rune.get('>', 0))
print('markup samples', [(k, i, l) for k, s in sc.items() for i, l in enumerate(s.splitlines()) if l.startswith('\t') and re.search('<[/A-Za-z]|\\\\[A-Za-z]|\\$\\{', l)][:30])
(w / 'scene_graph.json').write_text(json.dumps({'roots': roots, 'source_order': list(p), 'dfs_order': order, 'edges': refs, 'unreachable': un}, ensure_ascii=False, indent=2), encoding='utf-8')
