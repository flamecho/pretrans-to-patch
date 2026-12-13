raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
from collections import Counter, deque
import json
ROOT = Path(__file__).resolve().parent
files = {p.name: p.read_bytes().decode('cp932').splitlines() for p in (ROOT / 'scripts').glob('*.sc')}
commands = {f: [(n, l, l.split()) for n, l in enumerate(lines, 1) if l.startswith('.')] for f, lines in files.items()}
labels = {f: {c[2][1]: i for i, c in enumerate(rows) if c[2][0] == '.label'} for f, rows in commands.items()}
print('control command samples')
for cmd in ('.chain', '.select'):
    rows = [(f, n, l) for f, ls in commands.items() for n, l, c in ls if c[0] == cmd]
    print(cmd, len(rows), rows[:8])
debug = [('scenario.sc', 5794), ('scenario.sc', 8530), ('scenario02.sc', 12241), ('scenario02.sc', 19499), ('scenario02.sc', 19547), ('scenario_elick.sc', 12365)]
contexts = []
for f, n in debug:
    lines = files[f]
    context = '\n'.join((f'{i + 1}: {lines[i]}' for i in range(max(0, n - 14), min(len(lines), n + 8))))
    print(f, n, context)
    contexts.append({'file': f, 'line': n, 'context': context})
states = {}
todo = deque()
missing = []

def push(f, i, state):
    if i >= len(commands[f]):
        return
    key = (f, i)
    if state not in states.setdefault(key, set()):
        states[key].add(state)
        todo.append((f, i, state))
for f, ls in commands.items():
    if not f.startswith('scenario') or f == 'scenario.sc':
        push(f, 0, -1)
    if f.startswith('replay_'):
        for label, i in labels[f].items():
            if label.startswith('scene_'):
                push(f, i, -1)

def jump(f, label, state):
    if label not in labels[f]:
        missing.append([f, label])
        return
    push(f, labels[f][label], state)
while todo:
    f, i, state = todo.popleft()
    n, l, c = commands[f][i]
    cmd = c[0]
    if cmd == '.panel':
        state = int(c[1])
    if cmd == '.goto':
        jump(f, c[1], state)
        continue
    if cmd == '.if':
        jump(f, c[-1], state)
    if cmd == '.select':
        for choice in c[1:]:
            jump(f, choice.rsplit(':', 1)[1], state)
        continue
    if cmd == '.chain':
        target, sep, label = c[1].partition('#')
        target = target.lower()
        if target not in commands:
            missing.append([f, target])
            continue
        push(target, labels[target][label] if sep else 0, state)
        continue
    if cmd == '.end':
        continue
    push(f, i + 1, state)
messages = []
for f, rows in commands.items():
    for i, (n, l, c) in enumerate(rows):
        if c[0] == '.message':
            messages.append({'file': f, 'line': n, 'states': sorted(states.get((f, i), set())), 'text': l})
exceptions = [r for r in messages if r['states'] != [10]]
print('panel states', Counter((tuple(r['states']) for r in messages)), 'missing labels', missing, 'exceptions', exceptions[:10])
(ROOT / 'semantics_audit.json').write_text(json.dumps({'debug': contexts, 'missing_targets': missing, 'messages': messages, 'exceptions': exceptions}, ensure_ascii=False, indent=2), encoding='utf8')
