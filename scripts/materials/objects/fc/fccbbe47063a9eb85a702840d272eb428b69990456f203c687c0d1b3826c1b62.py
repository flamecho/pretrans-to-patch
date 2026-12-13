raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import json, re, sys, collections
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_7aa575d942'))
r = (w / 'scriptDatas_Asset.json').read_bytes()
p = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
graph = json.loads((w / 'scene_graph.json').read_text(encoding='utf-8'))
cmds = {}
defs = []
notes = {}
for sid, (a, b) in p.items():
    cc = []
    for i, l in enumerate(r[a:b].decode('utf8').splitlines()):
        if not l.startswith('@@'):
            continue
        z = l.find('{')
        c = l[2:z] if z >= 0 else l[2:]
        d = json.loads(l[z:]) if z >= 0 else {}
        cc.append((i + 1, c, d))
        if c == 'params' and any((k in d.get('parameter', {}) for k in ('DayPrison', 'ActionPrison'))):
            defs.append((sid, i + 1, d['parameter']))
    cmds[sid] = cc
print('assigners', [(sid, ln, {k: v for k, v in d.items() if k in ('DayPrison', 'ActionPrison')}) for sid, ln, d in defs])
inputs = {sid: set() for sid in p}
queue = collections.deque()
for root in graph['roots']:
    inputs[root].add((None, None))
    queue.append((root, (None, None)))
steps = 0
notevalues = collections.defaultdict(set)
while queue:
    sid, state = queue.popleft()
    steps += 1
    day, act = state
    for ln, c, d in cmds[sid]:
        if c == 'params':
            par = d.get('parameter', {})
            if 'DayPrison' in par:
                day = par['DayPrison']
            if 'ActionPrison' in par:
                act = par['ActionPrison']
            for key, value in par.items():
                if key.lower().startswith('memo_') and '${' in value:
                    notevalues[sid, ln, key, value].add((day, act))
        if c in ('call', 'selectlabel'):
            dst = d.get('id') if c == 'call' else d.get('call')
            if not dst:
                continue
            nxt = (day, act)
            if nxt not in inputs[dst]:
                inputs[dst].add(nxt)
                queue.append((dst, nxt))
print('steps', steps, 'max_states', max(map(len, inputs.values())))
for (sid, ln, key, value), states in sorted(notevalues.items()):
    print(sid, ln, 'states', sorted(states, key=str), 'raw', value)
(w / 'note_macro_resolutions.json').write_text(json.dumps([{'scene': sid, 'line': ln, 'key': key, 'raw': val, 'states': list(states)} for (sid, ln, key, val), states in notevalues.items()], ensure_ascii=False, indent=2), encoding='utf-8')
