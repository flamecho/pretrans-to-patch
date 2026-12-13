"""Extract verified Japanese story pages from Riddle Garden's original scripts."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
from collections import Counter, defaultdict
import hashlib, json, re, shutil
ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent
TITLE = '[PC-JP]Riddle Garden'
MAIN = ['scenario.sc', 'scenario02.sc', 'scenario_elick.sc', 'scenario_keith.sc', 'scenario_orlando.sc', 'scenario_phil.sc', 'scenario_bradley.sc', 'scenario_azeru01.sc', 'scenario_azeru02.sc']
LETTERS = ['lv_er.sc', 'lv_ks.sc', 'lv_or.sc', 'lv_fl.sc', 'lv_bd.sc', 'lv_az.sc']
DEBUG = {('scenario.sc', 5794): '9409', ('scenario.sc', 8530): '13679', ('scenario02.sc', 12241): '20579', ('scenario02.sc', 19499): '34291', ('scenario02.sc', 19547): '34292', ('scenario_elick.sc', 12365): '30839'}
EXPECTED_UNIQUE = {('replay_fl.sc', 1048), ('replay_or.sc', 4014)}
scripts = {p.name: p.read_bytes().decode('cp932') for p in sorted((ROOT / 'scripts').glob('*.sc'))}
assert len(scripts) == 64
records = {}
file_audit = []
commands = Counter()
for f, s in scripts.items():
    rs = []
    local = Counter()
    for n, l in enumerate(s.splitlines(), 1):
        if not l.startswith('.'):
            continue
        cmd = l.split()[0]
        commands[cmd] += 1
        local[cmd] += 1
        if cmd == '.message':
            cols = l.split('\t')
            assert len(cols) == 5, (f, n, cols)
            _, ident, voice, speaker, body = cols
            assert body and set(re.findall('\\\\.', body)) <= {'\\n'}, (f, n, body)
            assert set(re.findall('\\$[A-Za-z_][A-Za-z_0-9]*', speaker + body)) <= {'$p'}, (f, n)
            rs.append(dict(file=f, line=n, command=cmd, id=ident, voice=voice, speaker=speaker, body=body))
        if cmd == '.select':
            choices = [c.rsplit(':', 1) for c in l.split()[1:]]
            assert 1 <= len(choices) <= 5 and all((len(c) == 2 and c[0] and c[1] for c in choices)), (f, n, l)
            rs.append(dict(file=f, line=n, command=cmd, choices=choices))
    records[f] = rs
    file_audit.append(dict(file=f, bytes=len(s.encode('cp932')), commands=dict(local)))
original = defaultdict(list)
original_choices = defaultdict(list)

def signature(r):
    return (r['voice'], r['speaker'], r['body'])
for f in MAIN:
    for r in records[f]:
        if r['command'] == '.message':
            original[signature(r)].append([f, r['line']])
        else:
            for text, label in r['choices']:
                original_choices[text].append([f, r['line'], label])
copies = []
unique = []
for f, rs in records.items():
    if f in MAIN + LETTERS or f == 'startup.sc':
        continue
    for r in rs:
        if r['command'] == '.message':
            matches = original.get(signature(r))
            if matches:
                copies.append(dict(file=f, line=r['line'], command=r['command'], matches=matches))
            else:
                unique.append(r)
        else:
            assert all((t in original_choices for t, label in r['choices'])), (f, r)
            copies.append(dict(file=f, line=r['line'], command=r['command'], matches=[original_choices[t] for t, label in r['choices']]))
assert {(r['file'], r['line']) for r in unique} == EXPECTED_UNIQUE, unique
semantics = json.loads((ROOT / 'semantics_audit.json').read_text(encoding='utf8'))
panel = {(r['file'], r['line']): r['states'] for r in semantics['messages']}
out = []
source_map = []
excluded = []
stats = Counter()
transforms = Counter()

def expand(s):
    transforms['name_macros'] += s.count('$p')
    return s.replace('$p', 'コレット')

def emit(r, group):
    if r['command'] == '.message':
        key = (r['file'], r['line'])
        if key in DEBUG:
            assert r['id'] == DEBUG[key] and (not r['speaker'])
            excluded.append(dict(**r, reason='debug_error_fallthrough'))
            return
        assert 10 in panel[key], (key, panel[key])
        speaker = expand(r['speaker'])
        body = expand(r['body'])
        transforms['soft_newlines'] += body.count('\\n')
        text = speaker + body.replace('\\n', '')
        assert text and (not any((c in text for c in ('\r', '\n', '\t', '�', '\\', '$'))))
        out.append(text)
        source_map.append(dict(**r, output_line=len(out), group=group, visible_panel=10))
        stats[group] += 1
    else:
        for j, (choice, label) in enumerate(r['choices'], 1):
            text = expand(choice).replace('\\n', '')
            assert text and '\n' not in text
            out.append(text)
            source_map.append(dict(file=r['file'], line=r['line'], command=r['command'], choice=j, label=label, body=choice, output_line=len(out), group='choices'))
            stats['choices'] += 1
for f in MAIN:
    for r in records[f]:
        emit(r, 'main_messages')
    corresponding = {'scenario_orlando.sc': 'replay_or.sc', 'scenario_phil.sc': 'replay_fl.sc'}.get(f)
    if corresponding:
        for r in unique:
            if r['file'] == corresponding:
                emit(r, 'unique_replay_messages')
for f in LETTERS:
    for r in records[f]:
        emit(r, 'letter_messages')
assert len(excluded) == 6
assert stats['main_messages'] == 37009 and stats['letter_messages'] == 65 and (stats['unique_replay_messages'] == 2)
assert sum(stats.values()) == len(out)
assert commands['.message'] == stats['main_messages'] + 65 + 2 + 6 + sum((c['command'] == '.message' for c in copies))
assert commands['.select'] == sum((r['command'] == '.select' for f in MAIN for r in records[f])) + sum((c['command'] == '.select' for c in copies))
payload = ('\n'.join(out) + '\n').encode('utf-8-sig')
target = WORKSPACE / '提取结果' / f'{TITLE}.txt'
target.parent.mkdir(exist_ok=True)
backup = ROOT / 'previous_partial'
backup.mkdir(exist_ok=True)
for old in [target, WORKSPACE / '解析报告' / f'{TITLE}_解析报告.md', WORKSPACE / '解析报告' / 'allow' / f'{TITLE}.charset']:
    if old.exists() and (not (backup / old.name).exists()):
        shutil.copy2(old, backup / old.name)
target.write_bytes(payload)
(ROOT / 'source_map.json').write_text(json.dumps(source_map, ensure_ascii=False, indent=2), encoding='utf8')
(ROOT / 'copy_provenance.json').write_text(json.dumps(copies, ensure_ascii=False, indent=2), encoding='utf8')
audit = {'title': TITLE, 'rows': len(out), 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), 'counts': dict(stats), 'transform_counts': dict(transforms), 'script_files': file_audit, 'command_counts': dict(commands), 'debug_exclusions': excluded, 'unique_replay_records': unique, 'duplicate_message_count': sum((c['command'] == '.message' for c in copies)), 'duplicate_select_command_count': sum((c['command'] == '.select' for c in copies)), 'source_order': MAIN + LETTERS, 'all_source_bytes': sum((len(s.encode('cp932')) for s in scripts.values()))}
(ROOT / 'extraction_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf8')
characters = Counter(''.join(out))
ascii_rows = [dict(output_line=i + 1, text=t, source=source_map[i]) for i, t in enumerate(out) if any((ord(c) < 128 for c in t))]
special = [dict(character=c, codepoint=f'U+{ord(c):04X}', count=v, first_output_line=next((i + 1 for i, t in enumerate(out) if c in t))) for c, v in characters.items() if not (12288 <= ord(c) <= 12543 or 19968 <= ord(c) <= 40959 or 65281 <= ord(c) <= 65376)]
(ROOT / 'character_audit.json').write_text(json.dumps(dict(ascii_rows=ascii_rows, special_characters=special), ensure_ascii=False, indent=2), encoding='utf8')
print(json.dumps({k: v for k, v in audit.items() if k not in ['script_files', 'debug_exclusions', 'command_counts']}, ensure_ascii=False, indent=2))
print('ASCII', ascii_rows)
print('SPECIAL', special)
