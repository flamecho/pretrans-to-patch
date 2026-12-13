raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter
import sys, json, re, hashlib
sys.stdout.reconfigure(encoding='utf-8')
work = Path(_ptp_config.value('input_eb1953e517'))
src = (work / 'scriptDatas_Asset.json').read_text(encoding='utf-8').encode('utf-8')
points = json.loads((work / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
print('bytes', len(src), 'entries', len(points), 'first', list(points.items())[:3])
ends = []
bad = []
dups = Counter()
byoff = []
for k, (a, b) in points.items():
    dups[a, b] += 1
    byoff.append((a, b, k))
    if not 0 <= a <= b <= len(src):
        bad.append((k, a, b, 'out-of-range'))
        continue
    seg = src[a:b + 1]
    if not seg.startswith(k.encode('ascii')):
        bad.append((k, a, b, seg[:64].decode('utf-8', 'replace')))
    ends.append((a, b, k))
print('invalid ranges', len(bad), 'head', bad[:12])
print('duplicate source ranges', sum((v > 1 for v in dups.values())))
ordered = sorted(ends)
print('start/end first', ordered[:8])
print('start/end last', ordered[-5:])
gaps = []
over = []
cursor = 0
for a, b, k in ordered:
    if a > cursor:
        gaps.append((cursor, a, src[cursor:a][:64].decode('utf8', 'replace')))
    if a < cursor:
        over.append((a, cursor, k, src[a:cursor][:64].decode('utf8', 'replace')))
    cursor = max(cursor, b + 1)
print('coverage cursor', cursor, 'gaps', len(gaps), gaps[:20], 'overlaps', len(over), over[:10])
text = src.decode('utf-8')
commands = re.findall('(?m)^@@([A-Za-z0-9_]+)(?:\\{([^\\n]*)\\})?\\s*$', text)
cc = Counter((n for n, _ in commands))
print('commands', cc.most_common())
print('message records', cc.get('message', 0), 'message_lines', sum((1 for l in text.splitlines() if l.startswith('\t'))))
print('non-indented non-command lines', sum((1 for l in text.splitlines() if l and (not l.startswith(('@@', '\t', '//', '__'))))))
for n in ('message', 'choice', 'select', 'selects', 'selectMessage', 'selection', 'branch', 'jump', 'menu', 'scenario', 'message_base', 'name', 'label'):
    ex = [args for cmd, args in commands if cmd.lower() == n.lower()][:12]
    print('examples', n, ex)
for a, b, k in ordered[:8]:
    seg = src[a:b + 1].decode('utf8')
    print('SCENE', k, a, b, 'bytes', len(seg.encode()), 'start', repr(seg[:180]), 'end', repr(seg[-120:]))
