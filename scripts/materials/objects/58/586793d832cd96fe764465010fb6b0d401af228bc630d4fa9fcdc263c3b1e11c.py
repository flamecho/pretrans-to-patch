# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""あの夜からキミに恋してた: extract the registered Japanese Bezel stories.

Strict SCNE/ASST0, indexed SCB and Lua readers are shared with other Voltage
games. Validate this edition's bilingual story columns, five routes, old
prologue replacement, all command boundaries, local labels and message waits.
"""
import argparse
import collections
import hashlib
import json
import re
import struct
from pathlib import Path
from _lib.bezel_voltage import bin_strings, members, scb, unpack
from _lib.lua52 import parse, walk
ID = re.compile('\\d{9}')
JP = re.compile('[ぁ-ヿ一-鿿]')
HEROES = {1: '橘駿一朗', 2: '鬼島俊明', 3: '桐谷冬馬', 4: '葉山拓', 5: '大久保剛'}
COMMON = {'110000111': '本編プロローグ', '210000001': '背中合わせの夜編プロローグ'}
OLD = '310000001'
ARITY = {1: 1, 2: 5, 4: 2, 5: 3, 6: 1, 7: 1, 8: 0, 9: 0, 10: 1, 11: 0, 12: 0, 13: 1, 14: 24, 15: 0, 16: 0, 17: 1, 18: 0, 19: 1, 20: 0, 21: 4, 22: 0, 23: 4, 24: 0, 25: 4, 26: 0, 27: 0, 28: 0, 29: 0, 30: 0, 31: 0, 32: 0, 33: 0, 35: 1, 36: 9}
STRING_OPS = {1, 4, 6, 7, 13, 17, 19, 35}

def registration(raw):
    strings = bin_strings(raw)
    r = struct.unpack_from('<H', raw, 6)[0]
    padded = r + r % 2
    if strings[0] != 'sssssis' or len(strings) != 1 + 6 * r or struct.unpack_from('<I', raw, 8)[0] != padded or (struct.unpack_from('<I', raw, 20)[0] != 28 + 2 * padded):
        raise ValueError('changed bilingual story table layout')
    roles = struct.unpack_from('<%dH' % padded, raw, 28)
    if r % 2 and roles[-1] != 65535:
        raise ValueError('invalid story alignment')
    result = {}
    for i in range(r):
        values = [strings[1 + j * r + i] for j in range(6)]
        sid, title, chapter, en_title, en_chapter, display = values
        role = roles[i]
        if not ID.fullmatch(sid) or sid in result or role not in {0, *HEROES}:
            raise ValueError('invalid story ID or route')
        if role:
            if not title.startswith(HEROES[role] + ':'):
                raise ValueError('story route and Japanese title differ')
        elif COMMON.get(sid) != title:
            raise ValueError('unidentified common story')
        result[sid] = {'title': title, 'chapter': chapter, 'role': role, 'en_title': en_title, 'en_chapter': en_chapter, 'display': display}
    if len(result) != 357 or collections.Counter((r['role'] for r in result.values())) != collections.Counter({0: 2, 1: 71, 2: 71, 3: 71, 4: 71, 5: 71}):
        raise ValueError('edition story coverage changed')
    return result

def extract(src, out, audit=None):
    if 'VoltageMistakes' not in (src / 'assetsDirectoryPath').read_text(encoding='utf-8-sig'):
        raise ValueError('not the VoltageMistakes project')
    boot = (src / 'boot.lua').read_text(encoding='utf-8-sig')
    if 'BezelEngineInitializer' not in boot or 'SetDefaultCulture("jaJP")' not in boot:
        raise ValueError('unexpected engine or language bootstrap')
    static = {}
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        blob = path.read_bytes()
        entry = members(blob)
        if len(entry) != 1:
            raise ValueError('expected single static member')
        raw = unpack(blob, entry[0])
        static[path.name] = (raw, bin_strings(raw))
    rows = registration(static['static~script.bin.nx.bea'][0])
    registered = set(rows)

    def ids(key):
        return {s for s in static[key][1] if ID.fullmatch(s)}
    for key in ('static~openinfo.bin.nx.bea', 'static~storylist.bin.nx.bea'):
        if ids(key) != registered:
            raise ValueError('story availability differs: ' + key)
    if ids('static~flagsys.bin.nx.bea') != registered | {OLD}:
        raise ValueError('unexpected flag registration')
    for key in ('static~chapter.bin.nx.bea', 'static~ending.bin.nx.bea', 'static~still.bin.nx.bea', 'static~select.bin.nx.jaJP.bea', 'static~select.bin.nx.enUS.bea'):
        if not ids(key) <= registered:
            raise ValueError('unregistered story reference: ' + key)
    lua_blob = (src / 'Archive/lua.nx.bea').read_bytes()
    lua = {}
    fixed_ids = set()
    for entry in members(lua_blob):
        raw = unpack(lua_blob, entry)
        if raw[:4] != b'BZLA':
            raise ValueError('unexpected Lua wrapper')
        p = parse(raw[20:])
        lua[entry[0]] = p
        fixed_ids.update((s for _, part in walk(p) for s in part['consts'] if isinstance(s, str) and ID.fullmatch(s)))
    if not fixed_ids <= registered:
        raise ValueError('unregistered Lua story entry')
    chara = lua['lua/charasel.lua']['consts']
    if [s for s in chara if s in {'Shunichiro', 'Toshiaki', 'Toma', 'Taku', 'Go'}] != ['Shunichiro', 'Toshiaki', 'Toma', 'Taku', 'Go']:
        raise ValueError('changed character menu')
    if not any(('SetStartScript' in part['consts'] for _, part in walk(lua['lua/storyselect.lua']))):
        raise ValueError('missing story playback entry')
    loc = static['static~localize.bin.nx.bea'][1]
    stride = loc.index('名字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language stride differs')
    name_map = {}
    for key, macro, prompt in [('NAMEENTRY_LASTNAME', '#NAME[1]', '名字を入力してください'), ('NAMEENTRY_FIRSTNAME', '#NAME[2]', '名前を入力してください')]:
        default = loc[loc.index(key) + stride]
        if not default or default != loc[loc.index(prompt) + 2]:
            raise ValueError('default name differs')
        name_map[macro] = default
    pools = list((src / 'Archive').glob('script*.bea'))
    if len(pools) != 1 or pools[0].name != 'script.nx.bea':
        raise ValueError('audit additional script packages')
    blob = pools[0].read_bytes()
    entries = members(blob)
    scripts = {}
    langs = collections.defaultdict(set)
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script member')
        lang, sid = match.groups()
        parsed = scb(unpack(blob, entry))
        langs[lang].add(sid)
        if lang == 'ja':
            scripts[sid] = parsed
    if langs['ja'] != registered | {OLD} or langs['en'] != langs['ja']:
        raise ValueError('unexpected missing, foreign or additional stories')

    def message_sequence(sid):
        s, commands, _ = scripts[sid]
        name = None
        result = []
        for _, op, a in commands:
            if op == 6:
                name = s[a[0]]
            elif op == 7 and s[a[0]]:
                result.append((name, s[a[0]]))
        return result
    old = message_sequence(OLD)
    if len(old) != 5:
        raise ValueError('old prologue replacement changed')
    for role in HEROES:
        sid = f'310{role}00002'
        if sid not in registered or message_sequence(sid)[:len(old)] != old:
            raise ValueError('old prologue no longer replaced by route prologue')
    if any((OLD in s for key, (_, values) in static.items() if key != 'static~flagsys.bin.nx.bea' for s in values)):
        raise ValueError('old prologue gained a story reference')
    totals = collections.Counter()
    opcodes = collections.Counter()
    routes = collections.Counter()
    lines = []
    sources = []
    per_script = []
    names = collections.Counter()

    def expand(text):
        totals['layout_LF'] += text.count('\n')
        text = text.replace('\n', '')
        for macro, value in name_map.items():
            totals[macro] += text.count(macro)
            text = text.replace(macro, value)
        if re.search('#NAME|\\[\\d+\\]', text) or any((ord(ch) < 32 or 57344 <= ord(ch) <= 63743 or ord(ch) == 65533 for ch in text)):
            raise ValueError('unresolved macro, control character or encoding failure')
        return text
    for entry in entries:
        match = re.fullmatch('script/ja/(\\d{9})\\.scb', entry[0])
        if not match or match[1] not in registered:
            continue
        sid = match[1]
        strings, commands, labels = scripts[sid]
        row = rows[sid]
        role = row['role']
        name_values = {strings[a[0]] for _, op, a in commands if op == 6}
        if role and HEROES[role] not in name_values:
            raise ValueError('unverified story ownership: ' + sid)
        routes[HEROES.get(role, '共通')] += 1
        current_name = None
        pending = None
        used = set()
        start = len(lines)

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string operand: ' + sid)
            return strings[index]

        def emit(kind, text, off, click=None):
            if not text.strip():
                raise ValueError('empty display line: ' + sid)
            lines.append(text)
            sources.append({'line': len(lines), 'script': sid, 'kind': kind, 'text_offset': off, 'click_offset': click})
        for i, (off, op, a) in enumerate(commands):
            if op not in ARITY or len(a) != ARITY[op]:
                raise ValueError('unexpected command arity: ' + sid + ' / ' + str(op))
            opcodes[op] += 1
            if op in STRING_OPS:
                for index in a:
                    text = S(index)
                    used.add(index)
                    if op not in {6, 7} and JP.search(text):
                        raise ValueError('unclassified presentation text: ' + sid)
            elif op == 2:
                for index in a[:2]:
                    S(index)
                    used.add(index)
            elif op == 5:
                S(a[0])
                used.add(a[0])
            elif op == 36:
                for index in a[::3]:
                    S(index)
                    used.add(index)
            if op == 6:
                if current_name is not None or pending is not None:
                    raise ValueError('unconsumed message before name: ' + sid)
                current_name = S(a[0])
                totals['name_commands'] += 1
                names[current_name] += 1
            elif op == 7:
                if current_name is None or pending is not None or (not i) or (commands[i - 1][1] != 6):
                    raise ValueError('invalid paired name/text: ' + sid)
                pending = (off, S(a[0]))
                totals['text_commands'] += 1
            elif op == 12:
                totals['wait_commands'] += 1
                if pending is None:
                    if current_name is not None:
                        raise ValueError('wait without paired body: ' + sid)
                    totals['no_text_waits'] += 1
                else:
                    totals['text_waits'] += 1
                    text_off, body = pending
                    if body:
                        emit('text', expand(current_name) + expand(body), text_off, off)
                        totals['body_lines'] += 1
                        totals['named_body_lines'] += bool(current_name)
                    else:
                        if current_name:
                            raise ValueError('named empty message: ' + sid)
                        totals['empty_text_commands'] += 1
                    current_name = None
                    pending = None
            elif op == 13:
                if S(a[0]) not in labels:
                    raise ValueError('unresolved local jump: ' + sid)
                totals['local_jumps'] += 1
            elif op == 14:
                if pending is not None or current_name is not None:
                    raise ValueError('choice before message wait: ' + sid)
                totals['choice_groups'] += 1
                for j in range(0, 24, 3):
                    text, target, flag = (S(a[j]), S(a[j + 1]), a[j + 2])
                    used.update(a[j:j + 2])
                    totals['choice_slots'] += 1
                    if text:
                        if target not in labels:
                            raise ValueError('unresolved choice target: ' + sid)
                        emit('choice', expand(text), off)
                        totals['choice_lines'] += 1
                    else:
                        if target or flag:
                            raise ValueError('nonempty unused choice slot: ' + sid)
                        totals['empty_choice_slots'] += 1
        if pending is not None or current_name is not None:
            raise ValueError('unconsumed message at end: ' + sid)
        used.update((i for i, s in enumerate(strings) if s in labels))
        if any((JP.search(s) for i, s in enumerate(strings) if i not in used)):
            raise ValueError('unclassified Japanese string: ' + sid)
        totals['resource_strings'] += sum((bool(s) for i, s in enumerate(strings) if i not in used))
        per_script.append({'id': sid, **row, 'lines': len(lines) - start})
    totals['lines'] = len(lines)
    if len(lines) != totals['body_lines'] + totals['choice_lines'] or totals['text_commands'] != totals['text_waits']:
        raise ValueError('source-to-output count mismatch')
    gift = ids('static~gift.bin.nx.bea')
    if gift - registered & langs['ja']:
        raise ValueError('unregistered gift playback candidate')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join(lines) + '\n')
    summary = {'source': str(src), 'registered': len(rows), 'members': {k: len(v) for k, v in langs.items()}, 'old_prologue': {'id': OLD, 'messages': len(old), 'replaced_in': 5}, 'routes': dict(routes), 'protagonist': name_map, 'localization_stride': stride, 'static_tables': len(static), 'lua_members': len(lua), 'gift': {'IDs': len(gift), 'in_scope': len(gift & registered), 'absent': len(gift - registered)}, 'totals': dict(totals), 'opcodes': dict(opcodes), 'names': dict(names), 'bytes': out.stat().st_size, 'archive_sha256': hashlib.sha256(blob).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'validation': 'PASS: scope, ownership, code/label/pool boundaries, all messages paired with waits, Japanese string coverage'}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        for filename, value in [('summary.json', summary), ('scripts.json', per_script), ('layout.json', {'pages': []})]:
            (audit / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
            for row in sources:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'names', 'opcodes'}}, ensure_ascii=False, indent=2))
    return summary
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    extract(args.source, args.output, args.audit)
