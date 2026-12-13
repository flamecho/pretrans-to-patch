# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""鉄葉のカフネ: WOLF Pro event text extraction. See the extraction report.

Usage: cafune_extract.py DATA_DIRECTORY OUTPUT [--audit-dir DIRECTORY]
DATA_DIRECTORY contains decrypted BasicData and original MapData.
Dependencies: the public-domain wolftrans_py reader in scripts/_lib/wolfrpg.
"""
import argparse
import contextlib
import copy
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / '_lib'))
if not (HERE / '_lib' / 'wolfrpg').exists():
    sys.path.insert(0, str(HERE.parent / 'tools' / 'wolftrans_py'))
import wolfrpg.filecoder as fc
from wolfrpg.common_events import CommonEvents
from wolfrpg.databases import Database
from wolfrpg.maps import Map
DEFAULTS = {3000000: '', 3000001: '菫鈴', 3000002: '叶雨', 3000003: '蒼泉', 3000004: 'かなぴょん', 3000005: '少年', 3000006: '所長', 3000010: '菫鈴', 3000011: '', 3000023: ''}
STORY_COMMON = (349, 390, 392, 393, 394, 395, 420, 426, 445, 448, 452)
INTERFACE = '○◆メッセージウィンドウ[ｲﾝﾀﾌｪｰｽ]'
TYPEWRITER = 'タイプライターっぽいコモン'
CHATWRITER = 'タイプライターっぽいコモン2'
PICTURE_STORY = {'CE392': {3341, 3352, 3361}, 'Main_Scenario.mps:9:0': {4004, 4015, 4024}, 'Main_Scenario.mps:13:0': {1279, 1314, 1321}}
EXCLUDED_CHOICES = {('Map001[Start].mps:0:0', 252), ('CE393', 243)}
EXCLUDED_MESSAGES = {('Map001[Start].mps:0:0', 239), ('Map001[Start].mps:0:0', 249)}
EXCLUDED_MAPS = {'Title_1.mps', 'Map022.mps', 'Map006[ED].mps'}
EXCLUDED_EVENTS = {('Map001[Start].mps', 3)}

def load_data(data):
    fc.USE_UTF8_STRINGS = True
    base = data / 'BasicData'
    with contextlib.redirect_stdout(io.StringIO()):
        dbs = {n: Database(str(base / (n + '.project')), str(base / (n + '.dat'))) for n in ('SysDatabase', 'DataBase', 'CDataBase')}
        raw = (base / 'CommonEvent.dat').read_bytes()
        assert raw[:10] == b'\x00W\x00\x00OLUFC\x00'
        CommonEvents.COMMON_MAGIC3 = raw[:11]
        ce = CommonEvents(str(base / 'CommonEvent.dat'))
        with fc.FileCoder.open(str(base / 'CommonEvent.dat'), 'r') as coder:
            coder.is_utf8 = True
            coder.verify(raw[:11])
            count = coder.read_u4()
            seen = set()
            for _ in range(count):
                event = CommonEvents.Event(coder)
                assert event.id not in seen
                seen.add(event.id)
            assert coder.read_u1() in (143, 144)
            assert coder.eof, 'Unconsumed CommonEvent.dat bytes'
            assert seen == set(range(count))
        paths = [s for t in dbs['SysDatabase'].types for d in t.data for s in d.string_values if s.lower().endswith('.mps')]
        assert len(paths) == len(set(paths)) == 15
        maps = [Map(str(data / path)) for path in paths]
        for m, path in zip(maps, paths):
            m.filename = path
        for m in maps:
            assert len({e.id for e in m.events}) == len(m.events)
    return (ce, dbs, maps)

class State:

    def __init__(self, name='', values=None):
        self.values = dict(DEFAULTS)
        if values:
            self.values.update(values)
        self.name = name
        self.numbers = {}
        self.numbers[2200039] = 0

    def clone(self):
        return copy.deepcopy(self)

class Extractor:

    def __init__(self, ce, dbs, maps):
        self.ce, self.dbs, self.maps = (ce, dbs, maps)
        self.rows = []
        self.stats = Counter()
        self.exclusions = []
        self.raw_counts = Counter()
        self.unresolved = []
        self.name_counts = Counter()
        self.source_counts = Counter()
        self.by_name = defaultdict(list)
        for e in ce.events:
            self.by_name[e.name].append(e.id)

    def clean(self, text, state, source, index, name=False):
        for _ in range(12):
            old = text
            text = re.sub('\\\\s\\[(\\d+)\\]', lambda m: state.values.get(3000000 + int(m[1]), m[0]), text)
            text = re.sub('\\\\cself\\[(\\d+)\\]', lambda m: state.values.get(1600000 + int(m[1]), m[0]), text)
            text = re.sub('\\\\v2\\[39\\]', str(state.numbers[2200039]), text)
            text = re.sub('\\\\r\\[([^\\[\\],]*),[^\\[\\]]*\\]', lambda m: m[1], text, flags=re.I)
            if text == old:
                break
        text = re.sub('\\\\(?:font|f|c|sp|my|mx|wE)\\[-?\\d+\\]', '', text, flags=re.I)
        text = re.sub('\\\\[.\\^>]', '', text)
        text = re.sub('\\\\i\\[\\d+\\]', '', text)
        text = re.sub('<(?:C|R|L)>', '', text, flags=re.I)
        text = text.replace('\r', '').replace('\n', '')
        if name:
            text = text.strip(' \u3000\t')
        if '\\' in text:
            self.unresolved.append({'source': source, 'index': index, 'text': text})
        return text

    def emit(self, raw, state, source, index, kind='message', explicit_name=None, extra=None):
        name = state.name if explicit_name is None else explicit_name
        name = self.clean(name, state, source, index, name=True)
        text = self.clean(raw, state, source, index)
        if not text.strip(' \u3000\t'):
            self.stats['empty'] += 1
            return
        if name:
            self.name_counts[name] += 1
            if not text.startswith(('「', '『', '（', '(')) and (not text.endswith(('」', '』', '）', ')'))):
                text = name + '「' + text + '」'
            else:
                text = name + text
        row = {'line': len(self.rows) + 1, 'text': text, 'source': source, 'index': index, 'kind': kind, 'name': name, 'raw': raw}
        if extra:
            row.update(extra)
        self.rows.append(row)
        self.stats[kind] += 1
        self.source_counts[source] += 1

    def exclude(self, source, index, reason, count=1):
        self.exclusions.append({'source': source, 'index': index, 'reason': reason, 'count': count})
        self.stats['excluded_' + reason] += count

    def run_commands(self, commands, source, state, ignore=False):
        branches = []
        for index, c in enumerate(commands):
            args, strings, cid = (c.args, c.string_args, c.cid)
            if cid in (101, 102):
                self.raw_counts['messages' if cid == 101 else 'choice_groups'] += 1
            if cid in (111, 112, 102):
                branches.append({'indent': c.indent, 'incoming': state.clone(), 'outgoing': [], 'active': False})
            elif cid in (401, 420):
                b = next((b for b in reversed(branches) if b['indent'] == c.indent), None)
                if b:
                    if b['active']:
                        b['outgoing'].append(state.clone())
                    state = b['incoming'].clone()
                    b['active'] = True
            elif cid == 499:
                b = next((b for b in reversed(branches) if b['indent'] == c.indent), None)
                if b:
                    b['outgoing'].append(state.clone())
                    merged = b['incoming'].clone()
                    states = b['outgoing']
                    for key in set().union(*(s.values for s in states)):
                        vals = [s.values.get(key) for s in states]
                        if all((v == vals[0] for v in vals)):
                            merged.values[key] = vals[0]
                    if all((s.name == states[0].name for s in states)):
                        merged.name = states[0].name
                    state = merged
                    branches = branches[:branches.index(b)]
            if cid == 122 and len(args) >= 2:
                dest, mode = args[:2]
                if mode in (0, 256) and strings:
                    value = self.clean(strings[0], state, source, index)
                    if dest in (3000001, 3000002, 3000003, 3000004, 3000005, 3000006, 3000010):
                        value = value.strip(' \u3000\t')
                    if mode == 256:
                        value = state.values.get(dest, '') + value
                    state.values[dest] = value
                elif mode in (1, 257) and len(args) >= 3 and (args[2] in state.values):
                    value = state.values[args[2]]
                    state.values[dest] = state.values.get(dest, '') + value if mode == 257 else value
            elif cid == 121 and len(args) >= 4:
                if args[3] == 0 and args[2] == 0 and (args[1] < 1000000):
                    state.numbers[args[0]] = args[1]
                elif args[3] == 0 and args[2] == 0 and (args[1] in state.numbers):
                    state.numbers[args[0]] = state.numbers[args[1]]
            elif cid == 300 and strings:
                target = strings[0]
                if target == INTERFACE:
                    value = args[5]
                    state.name = state.values.get(value, '') if value else strings[2] if len(strings) > 2 else ''
                elif not ignore and target == TYPEWRITER:
                    if source == 'Schedule.mps:0:0':
                        self.exclude(source, index, 'help')
                    else:
                        textslot = args[7] if len(args) == 9 else args[6]
                        if textslot not in state.values:
                            self.unresolved.append({'source': source, 'index': index, 'slot': textslot})
                        else:
                            self.emit(state.values[textslot], state, source, index, 'typewriter', explicit_name='')
                elif not ignore and target == '●選ぶと消える選択肢':
                    for text in ('\u3000“CAFUNE”って？', '\u3000スキンシップできるの？', '\u3000返品できないの？'):
                        self.emit(text, state, source, index, 'choice', explicit_name='', extra={'common_source': 'CE408:18'})
                elif not ignore and target == '画像選択肢製作':
                    rowid = args[2]
                    captions = self.dbs['DataBase'].types[38].data[rowid].string_values[6:11]
                    if rowid in (0, 1, 2, 13, 14, 15, 16, 19):
                        if rowid in (0, 1, 2):
                            captions = [x for x in captions if x == 'おはようのキスして']
                        else:
                            captions = []
                    elif rowid in (4, 5, 6, 7, 8, 20):
                        captions = [x for x in captions if x and x != '？？？']
                    if source.startswith(('Day01_Garden.mps:38:', 'Day03_Sweets.mps:3:', 'Day03_Sweets.mps:4:', 'Day03_Sweets.mps:5:', 'Day05_Art.mps:1:')):
                        captions = []
                    promptslot = args[6] if len(args) > 7 else 0
                    prompt = state.values.get(promptslot, '')
                    if captions and prompt.strip('\u3000 '):
                        self.emit(prompt, state, source, index, 'choice_prompt', explicit_name='')
                    for text in captions:
                        if text:
                            self.emit(text, state, source, index, 'choice', explicit_name='', extra={'database': f'DataBase:38:{rowid}'})
                elif not ignore and target == CHATWRITER and (source == 'CE393'):
                    stamp = args[3]
                    stamp = state.numbers.get(stamp, stamp)
                    raw = state.values.get(args[6], '')
                    if raw.startswith(('1@', '2@')) and stamp == 4294967295:
                        speaker, text = raw.split('@', 1)
                        self.emit(text, state, source, index, 'chat_reply', explicit_name=DEFAULTS[3000000 + int(speaker)])
                    elif raw.startswith(('1@', '2@')) and stamp < 10:
                        self.exclude(source, index, 'stamp_only')
            elif cid == 101:
                if ignore or (source, index) in EXCLUDED_MESSAGES:
                    self.exclude(source, index, 'template_or_system')
                else:
                    self.emit(strings[0], state, source, index)
            elif cid == 102:
                if ignore or (source, index) in EXCLUDED_CHOICES or (source == 'CE393' and index in (585, 606)):
                    self.exclude(source, index, 'ui_or_relocated_choice', len(strings))
                else:
                    for text in strings:
                        self.emit(text, state, source, index, 'choice', explicit_name='')
            elif cid == 150 and index in PICTURE_STORY.get(source, ()) and (not ignore):
                self.emit(strings[0], state, source, index, 'picture_text', explicit_name='')
        return state

    def chat_database(self):
        state = State()
        for recordid, d in enumerate(self.dbs['CDataBase'].types[37].data):
            for fieldid, raw in enumerate(d.string_values):
                if not raw:
                    continue
                code, text = raw.split('@', 1)
                source = f'CDataBase:37:{recordid}'
                if code in ('1', '2'):
                    if text.isdecimal() and 301 <= int(text) <= 309:
                        self.exclude(source, fieldid, 'stamp_only')
                        continue
                    self.emit(text, state, source, fieldid, 'chat_database', explicit_name=DEFAULTS[3000000 + int(code)])
                elif code == '3':
                    lines = text.splitlines()
                    assert len(lines) == 3 and re.fullmatch('\\d+/\\d+', lines[2])
                    for choice in lines[:2]:
                        self.emit(choice, state, source, fieldid, 'choice', explicit_name='')
                elif code == '4':
                    for choice in self.ce.events[393].commands[606].string_args:
                        self.emit(choice, state, source, fieldid, 'choice', explicit_name='')
                elif code in ('5', '6'):
                    self.exclude(source, fieldid, 'chat_jump')
                else:
                    raise ValueError(f'Unknown chat code {code}')

    def reference_database(self):
        state = State()
        for tid in (2, 3, 4):
            for recordid, d in enumerate(self.dbs['DataBase'].types[tid].data):
                if len(d.string_values) < 2:
                    continue
                title = self.clean(d.string_values[0], state, f'DataBase:{tid}:{recordid}', 0)
                desc = self.clean(d.string_values[1], state, f'DataBase:{tid}:{recordid}', 1)
                if not title.strip() or not desc.strip():
                    continue
                self.emit('【' + title + '】' + desc, state, f'DataBase:{tid}:{recordid}', 1, 'reference', explicit_name='')

    def run(self):
        for m in self.maps:
            basename = Path(m.filename).name
            for e in m.events:
                event_values = {}
                if basename == 'Main_Scenario.mps' and e.id == 20:
                    event_values[3000006] = '神々廻 千遠'
                for pageid, page in enumerate(e.pages):
                    source = f'{basename}:{e.id}:{pageid}'
                    ignore = basename in EXCLUDED_MAPS or (basename, e.id) in EXCLUDED_EVENTS
                    state = State(values=event_values)
                    if basename.startswith('Touch[Kaname]'):
                        state.name = '叶雨'
                    final = self.run_commands(page.commands, source, state, ignore)
                    for key in (3000001, 3000002, 3000003, 3000004, 3000005, 3000006):
                        if final.values.get(key) != DEFAULTS.get(key):
                            event_values[key] = final.values[key]
        for eid in STORY_COMMON:
            state = State(name='叶雨' if eid in (349, 445) else '')
            self.run_commands(self.ce.events[eid].commands, f'CE{eid}', state)
            if eid == 393:
                self.chat_database()
        for e in self.ce.events:
            if e.id not in STORY_COMMON:
                for i, c in enumerate(e.commands):
                    if c.cid in (101, 102):
                        self.raw_counts['messages' if c.cid == 101 else 'choice_groups'] += 1
                        self.exclude(f'CE{e.id}', i, 'stock_system_or_old_sample', len(c.string_args))
        self.reference_database()
        self.unresolved = [u for u in self.unresolved if any((r['source'] == u['source'] and r['index'] == u['index'] for r in self.rows))]
        leftovers = [r for r in self.rows if '\\' in r['text'] or '�' in r['text']]
        if leftovers or self.unresolved:
            raise ValueError(f'Unresolved display text: {leftovers[:5]} {self.unresolved[:5]}')
        return self.rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit-dir', type=Path)
    options = parser.parse_args()
    ce, dbs, maps = load_data(options.data)
    extractor = Extractor(ce, dbs, maps)
    rows = extractor.run()
    options.output.parent.mkdir(parents=True, exist_ok=True)
    with options.output.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join((r['text'] for r in rows)) + '\n')
    summary = {'rows': len(rows), 'counts': dict(extractor.stats), 'raw': dict(extractor.raw_counts), 'names': dict(extractor.name_counts), 'sources': dict(extractor.source_counts), 'unresolved': extractor.unresolved, 'maps': len(maps), 'common_events': len(ce.events), 'commands': sum((len(pg.commands) for m in maps for e in m.events for pg in e.pages)) + sum((len(e.commands) for e in ce.events))}
    if options.audit_dir:
        options.audit_dir.mkdir(parents=True, exist_ok=True)
        for name, data in [('rows.jsonl', rows), ('exclusions.jsonl', extractor.exclusions)]:
            with (options.audit_dir / name).open('w', encoding='utf-8', newline='\n') as f:
                for record in data:
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
        (options.audit_dir / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in summary.items() if k != 'sources'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
