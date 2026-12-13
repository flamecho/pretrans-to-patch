raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from pathlib import Path
from collections import defaultdict, Counter, deque
import json, sys, functools
sys.stdout.reconfigure(encoding='utf-8')
w = Path(_ptp_config.value('input_e8a9281ad8'))
raw = (w / 'scriptDatas_Asset.json').read_bytes()
points = json.loads((w / 'scriptPoints_Asset.json').read_text(encoding='utf-8'))
graph = json.loads((w / 'scene_graph.json').read_text(encoding='utf-8'))
base = {}
for sid, (a, b) in points.items():
    items = []
    off = a
    for i, rb in enumerate(raw[a:b].split(b'\n')):
        l = rb.decode('utf8')
        p = l.find('{')
        cmd = l[2:p] if p >= 0 else l[2:]
        d = json.loads(l[p:]) if l.startswith('@@') and p >= 0 else {}
        items.append({'scene': sid, 'line': i + 1, 'offset': off, 'text': l, 'cmd': cmd if l.startswith('@@') else None, 'data': d})
        off += len(rb) + 1
    base[sid] = items

@functools.lru_cache(None)
def expand(sid, stack=()):
    if sid in stack:
        raise RuntimeError(('recursive_inline', sid, stack))
    out = []
    for x in base[sid]:
        if x['cmd'] == 'call' and x['data'].get('clearAfter', True) == False:
            out.extend(expand(x['data']['id'], stack + (sid,)))
        else:
            out.append(x)
    return tuple(out)

def struct(items):
    out = []
    i = 0
    while i < len(items):
        x = items[i]
        if x['cmd'] == 'if':
            depth = 1
            j = i + 1
            else_at = None
            while j < len(items):
                if items[j]['cmd'] == 'if':
                    depth += 1
                elif items[j]['cmd'] == 'endif':
                    depth -= 1
                    if not depth:
                        break
                elif items[j]['cmd'] == 'else' and depth == 1:
                    else_at = j
                j += 1
            if j == len(items):
                raise RuntimeError(('if_unclosed', x))
            mid = else_at if else_at is not None else j
            out.append(('if', x, struct(items[i + 1:mid]), struct(items[else_at + 1:j]) if else_at is not None else []))
            i = j + 1
            continue
        if x['cmd'] == 'select':
            j = i + 1
            while j < len(items) and items[j]['cmd'] != 'endselect':
                j += 1
            if j == len(items):
                raise RuntimeError(('select_unclosed', x))
            out.append(('select', x, struct(items[i + 1:j])))
            i = j + 1
            continue
        if x['cmd'] in ('else', 'endif', 'endselect'):
            raise RuntimeError(('stray-struct', x))
        out.append(('line', x))
        i += 1
    return out
ast = {sid: struct(expand(sid)) for sid in points}
inputs = defaultdict(set)
queue = deque()
seen_nodes = set()
notevalues = defaultdict(set)
arrivals = defaultdict(set)
call_edges = set()

def schedule(dst, state):
    if state not in inputs[dst]:
        inputs[dst].add(state)
        queue.append((dst, state))

def run(seq, states, request):
    st = set(states)
    for node in seq:
        typ, x, *extra = node
        if not st:
            break
        for state in st:
            arrivals[x['scene'], x['line']].add(state)
        if typ == 'if':
            st = run(extra[0], st, request) | run(extra[1], st, request)
            continue
        if typ == 'select':
            run(extra[0], st, request)
            continue
        c = x['cmd']
        d = x['data']
        if c == 'params':
            par = d.get('parameter', {})
            new = set()
            for day, act in st:
                day = par.get('DayPrison', day)
                act = par.get('ActionPrison', act)
                new.add((day, act))
                for k, v in par.items():
                    if k.lower().startswith('memo_'):
                        notevalues[x['scene'], x['line'], k, v].add((day, act))
            st = new
        elif c in ('call', 'selectlabel'):
            dst = d['id'] if c == 'call' else d.get('call')
            if dst:
                for state in st:
                    schedule(dst, state)
                    call_edges.add((request, dst))
            if c == 'call':
                st = set()
    return st
for root in graph['roots']:
    schedule(root, (None, None))
steps = 0
while queue:
    sid, state = queue.popleft()
    steps += 1
    run(ast[sid], {state}, sid)
print('request_contexts', steps, 'requested_scenes', len(inputs), 'max_states', max(map(len, inputs.values())), 'inlined_source_scenes', len({x for x, _ in arrivals}))
result = []
for (sid, line, key, val), states in sorted(notevalues.items()):
    d = {'scene': sid, 'line': line, 'key': key, 'raw': val, 'states': sorted(states, key=str)}
    if '${' in val:
        print('MULTI', sid, line, sorted(states, key=str)) if len(states) > 1 else None
        day, act = next(iter(sorted(states, key=str)))
        assert day is not None and act is not None, (sid, line, states)
        d['expanded_variants'] = [val.replace('${DayPrison}', ds).replace('${ActionPrison}', ac) for ds, ac in sorted(states, key=str)]
        d['expanded'] = d['expanded_variants'][0]
    else:
        d['expanded'] = val
        d['expanded_variants'] = [val]
    result.append(d)
print('notes', len(result), 'macro_notes', sum(('${' in x['raw'] for x in result)))
for d in result:
    if '${' in d['raw']:
        print(d['scene'], d['line'], d['states'], d['expanded'])
(w / 'note_macro_resolutions_native.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
(w / 'native_flow_audit.json').write_text(json.dumps({'request_contexts': steps, 'requested_scenes': len(inputs), 'inlined_source_scenes': len({x for x, _ in arrivals}), 'source_scenes_missing': sorted(set(points) - {x for x, _ in arrivals}), 'max_states': max(map(len, inputs.values())), 'states_by_requested_scene': {k: sorted(v, key=str) for k, v in inputs.items()}}, ensure_ascii=False, indent=2), encoding='utf-8')
