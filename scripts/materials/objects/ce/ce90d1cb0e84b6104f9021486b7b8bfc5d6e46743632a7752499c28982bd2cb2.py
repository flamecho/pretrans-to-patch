raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
import json, re, bisect, sys
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_4f582f0fca'))
r = (w / 'scriptDatas_Asset.json').read_bytes()
p = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
print('ROOTS', [(k, p.get(k)) for k in ['__NewGame::badegg', '__NewGame::as01bernardo', '__NewGame::as02luchino', '__NewGame::as03giulio', '__NewGame::as04ivan']])
for k in ['__NewGame::badegg', '__NewGame::as01bernardo', '__NewGame::as02luchino', '__NewGame::as03giulio', '__NewGame::as04ivan']:
    if k in p:
        a, b = p[k]
        print('\nROOT SCENE', k, r[a:b].decode('utf8'))
c = Counter()
labelvals = Counter()
mattrs = Counter()
un = Counter()
runs = 0
implicit = 0
lines = 0
exceptions = []
calls = []
sel = []
paramvalues = defaultdict(set)
macrotexts = []
for k, (a, b) in p.items():
    ss = r[a:b].decode('utf8')
    ls = ss.split('\n')
    i = 0
    while i < len(ls):
        l = ls[i]
        j = i
        if l.startswith('@@'):
            brace = l.find('{')
            cmd = l[2:brace] if brace >= 0 else l[2:]
            dat = json.loads(l[brace:]) if brace >= 0 else {}
            c[cmd] += 1
            if cmd == 'message':
                for at, v in dat.items():
                    mattrs[at] += 1
                labelvals[dat.get('label')] += 1
            if cmd == 'call':
                calls.append({'scene': k, 'i': i, 'data': dat})
            if cmd == 'selectlabel':
                sel.append({'scene': k, 'i': i, 'data': dat})
            if cmd == 'params':
                for key, value in dat.get('parameter', {}).items():
                    if isinstance(value, str):
                        paramvalues[key].add(value)
        if l.startswith('\t') and (i == 0 or not ls[i - 1].startswith('\t')):
            runs += 1
            is_implicit = i == 0 or not ls[i - 1].startswith('@@message')
            implicit += is_implicit
            while j < len(ls) and ls[j].startswith('\t'):
                j += 1
            lines += j - i
            after = ls[j] if j < len(ls) else None
            if is_implicit and after:
                exceptions.append((k, i, j, after))
            flat = ''.join((ls[x][1:] for x in range(i, j)))
            if re.search('\\$\\{[^{}]*\\}|<[A-Za-z]|\\\\[A-Za-z]', flat):
                macrotexts.append((k, i, flat))
        i += 1
print('c', c, 'text_runs', runs, 'implicit', implicit, 'payload_lines', lines)
print('explicit_attrs', mattrs, 'explicit label vals', len(labelvals), 'labels sample', labelvals.most_common(10))
print('nonempty-lookahead-after-implicit', len(exceptions), exceptions[:30])
print('TEXT_MACROS', len(macrotexts), macrotexts[:20])
print('staticcalltargets', len({x['data'].get('id') for x in calls}), 'calls', len(calls), 'clearAfter', Counter((x['data'].get('clearAfter', True) for x in calls)))
missing = [x for x in calls if '${' not in x['data'].get('id', '') and x['data'].get('id') not in p]
print('staticmissing', len(missing), missing[:20])
dyn = [x for x in calls if '${' in x['data'].get('id', '')]
print('dynamiccalls', len(dyn), 'unique', Counter((x['data'].get('id') for x in dyn)))
for name in sorted({x for call in dyn for x in re.findall('\\$\\{([^{}]*)\\}', call['data'].get('id', ''))}):
    print('MACRO', name, 'values', sorted(paramvalues.get(name, set()))[:80])
print('selection_examples', sel[:12])
