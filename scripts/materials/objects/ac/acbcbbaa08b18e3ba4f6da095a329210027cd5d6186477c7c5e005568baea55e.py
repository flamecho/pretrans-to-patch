# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""上司と秘密の２LDK（Switch）：按本作登记及实际 SCB 成员提取日文。

Source may be romfs or its Archive/script.nx.bea. Reuse strict SCNE, indexed
SCB and Lua 5.2 readers. Reject foreign or unexplained members, unresolved
name macros, invalid local branches and nonempty unconsumed messages.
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
HEROES = {'大河内湊': '湊', '桐島薫': '薫', '早川秀星': '秀星', '湯浅千晶': '千晶', '財前明慶': '明慶'}
COMMON = {'本編プロローグ', 'プロポーズ編プロローグ'}
ARITY = {1: 1, 4: 1, 5: 2, 10: 0, 11: 1, 12: 1, 13: 0, 14: 0, 15: 1, 16: 0, 17: 0, 18: 1, 19: 24, 20: 0, 21: 0, 22: 1, 32: 0, 33: 0, 36: 0, 38: 1}
STRING_OPS = {1, 4, 5, 11, 12, 18, 38}

def registration(raw):
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    ints_count = struct.unpack_from('<I', raw, 8)[0]
    table = struct.unpack_from('<I', raw, 20)[0]
    if strings[0] != 'sssiis' or len(strings) != 1 + count * 4 or ints_count != count * 2 or (table != 28 + count * 4):
        raise ValueError('unexpected sssiis registration')
    integers = struct.unpack_from('<%dH' % (count * 2), raw, 28)
    rows = {}
    for i in range(count):
        sid = strings[1 + i]
        if not ID.fullmatch(sid) or sid in rows:
            raise ValueError('invalid registered script ID')
        rows[sid] = {'title': strings[1 + count + i], 'chapter': strings[1 + count * 2 + i], 'display': strings[1 + count * 3 + i], 'character': integers[i], 'addon': integers[count + i]}
    return rows

def extract(src, out, audit=None):
    if src.is_file():
        if src.name != 'script.nx.bea':
            raise ValueError('expected script.nx.bea or romfs')
        src = src.parent.parent
    if 'BezelEngineInitializer' not in (src / 'boot.lua').read_bytes().decode('cp932'):
        raise ValueError('unexpected engine bootstrap')
    if 'Voltage2LDK' not in (src / 'assetsDirectoryPath').read_text(encoding='utf-8-sig'):
        raise ValueError('source does not identify the Voltage2LDK project')
    static = {}
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entries = members(data)
        if len(entries) != 1:
            raise ValueError('expected single static BIN_ member: ' + path.name)
        static[path.name] = unpack(data, entries[0])
    rows = registration(static['static~script.bin.nx.jaJP.bea'])
    english_rows = registration(static['static~script.bin.nx.enUS.bea'])
    if {sid: r['addon'] for sid, r in rows.items()} != {sid: r['addon'] for sid, r in english_rows.items()}:
        raise ValueError('Japanese and English story IDs or addon metadata differ')
    if any((r['character'] != 0 for r in rows.values())):
        raise ValueError('changed Japanese character-column convention')
    registered = set(rows)

    def ids(name):
        return {s for s in bin_strings(static[name]) if ID.fullmatch(s)}
    for name in ('static~storylist.bin.nx.bea', 'static~flagsys.bin.nx.bea', 'static~openinfo.bin.nx.jaJP.bea'):
        if ids(name) != registered:
            raise ValueError('story/open/flag registration differs: ' + name)
    for name in static:
        if not ids(name) <= registered:
            raise ValueError('unregistered static script reference: ' + name)
    lua_data = (src / 'Archive/lua.nx.bea').read_bytes()
    lua = {}
    for entry in members(lua_data):
        raw = unpack(lua_data, entry)
        if raw[:4] != b'BZLA':
            raise ValueError('unexpected Lua wrapper')
        lua[entry[0]] = parse(raw[20:])
    chara = lua['lua/charasel.lua']['consts']
    if [s for s in chara if s in {'Minato', 'Kaoru', 'Shusei', 'Chiaki', 'Akiyoshi'}] != ['Minato', 'Kaoru', 'Shusei', 'Chiaki', 'Akiyoshi']:
        raise ValueError('character menu differs from the verified edition')
    if not any(('SetStartScript' in p['consts'] for _, p in walk(lua['lua/storyselect.lua']))):
        raise ValueError('missing story playback entry')
    if not any(('110000011' in p['consts'] for _, p in walk(lua['lua/title.lua']))):
        raise ValueError('missing common prologue entry')
    loc = bin_strings(static['static~localize.bin.nx.bea'])
    stride = loc.index('名字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language stride differs')
    name_map = {}
    for key, macro, prompt in [('NAMEENTRY_LASTNAME', '#NAME[1]', '名字を入力してください'), ('NAMEENTRY_FIRSTNAME', '#NAME[2]', '名前を入力してください')]:
        default = loc[loc.index(key) + stride]
        if not default or default != loc[loc.index(prompt) + 2]:
            raise ValueError('default protagonist name mismatch')
        name_map[macro] = default
    totals = collections.Counter()

    def expand(text):
        totals['layout_LF'] += text.count('\n')
        text = text.replace('\n', '')
        for macro, value in name_map.items():
            totals[macro] += text.count(macro)
            text = text.replace(macro, value)
        if '#NAME' in text or any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or ord(c) == 65533 for c in text)):
            raise ValueError('unresolved macro, control character or encoding error: ' + text)
        return text.strip()
    archives = list((src / 'Archive').glob('script*.bea'))
    if len(archives) != 1 or archives[0].name != 'script.nx.bea':
        raise ValueError('unexpected additional script archives; audit before merging')
    data = archives[0].read_bytes()
    entries = members(data)
    ja, en = ({}, {})
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script path: ' + entry[0])
        (ja if match[1] == 'ja' else en)[match[2]] = entry
        scb(unpack(data, entry))
    base = {sid for sid, r in rows.items() if r['addon'] == 0}
    missing = registered - set(ja)
    if set(ja) != base or not set(en) <= base or missing != {sid for sid, r in rows.items() if r['addon'] > 0}:
        raise ValueError('unexplained foreign, missing or addon script members')
    lines, sources, scripts = ([], [], [])
    route_counts, title_counts, opcodes = (collections.Counter(), collections.Counter(), collections.Counter())
    for sid in sorted(ja):
        strings, commands, labels = scb(unpack(data, ja[sid]))

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        title = rows[sid]['title']
        route = title.split(':')[0]
        names = {S(a[0]) for _, op, a in commands if op == 11}
        if title in COMMON:
            route = '共通'
        elif route not in HEROES or HEROES[route] not in names:
            raise ValueError('unverified story ownership: ' + sid + ' / ' + title)
        expected_role = 0 if route == '共通' else list(HEROES).index(route) + 1
        if english_rows[sid]['character'] != expected_role:
            raise ValueError('English role and Japanese story ownership differ: ' + sid)
        route_counts[route] += 1
        title_counts[title] += 1
        pending, current_name = (None, None)
        used = set()
        start = len(lines)

        def emit(kind, text, off, click=None):
            lines.append(text)
            sources.append({'line': len(lines), 'script': sid, 'kind': kind, 'text_offset': off, 'click_offset': click})
        for off, op, a in commands:
            if op not in ARITY or len(a) != ARITY[op]:
                raise ValueError('changed opcode or arity: ' + sid + ' / ' + hex(op))
            opcodes[op] += 1
            if op in STRING_OPS:
                for index in a:
                    S(index)
                    used.add(index)
                    if op not in {11, 12} and JP.search(S(index)):
                        raise ValueError('unclassified Japanese presentation operand: ' + sid)
            if op == 11:
                if current_name is not None or pending is not None:
                    raise ValueError('unconsumed message before next name: ' + sid)
                current_name = (off, S(a[0]))
                totals['name_records'] += 1
            elif op == 12:
                if current_name is None or pending is not None:
                    raise ValueError('text without paired name: ' + sid)
                pending = (off, a[0], S(a[0]))
                totals['text_records'] += 1
            elif op == 17:
                totals['wait_records'] += 1
                if pending is None:
                    if current_name is not None:
                        raise ValueError('wait without paired text: ' + sid)
                    totals['empty_waits'] += 1
                    continue
                text_off, index, raw = pending
                name_off, name = current_name
                if raw:
                    totals['nonempty_text_records'] += 1
                    body = expand(raw)
                    if body:
                        emit('text', expand(name) + body, text_off, off)
                        totals['body_lines'] += 1
                        totals['named_body_lines'] += bool(name)
                    else:
                        if name:
                            raise ValueError('named whitespace-only text: ' + sid)
                        totals['whitespace_text_records'] += 1
                else:
                    if name:
                        raise ValueError('nonempty name with empty text: ' + sid)
                    totals['empty_text_records'] += 1
                current_name, pending = (None, None)
            elif op == 18:
                if S(a[0]) not in labels:
                    raise ValueError('invalid local jump: ' + sid)
                totals['local_jumps'] += 1
            elif op == 19:
                if current_name is not None or pending is not None:
                    raise ValueError('choice before message submission: ' + sid)
                totals['choice_groups'] += 1
                for i in range(0, len(a), 3):
                    text, target, flag = (S(a[i]), S(a[i + 1]), a[i + 2])
                    used.update(a[i:i + 2])
                    totals['choice_slots'] += 1
                    if text:
                        if target not in labels:
                            raise ValueError('invalid choice target: ' + sid)
                        emit('choice', expand(text), off)
                        totals['choice_lines'] += 1
                    else:
                        if target or flag:
                            raise ValueError('nonempty unused choice slot: ' + sid)
                        totals['empty_choice_slots'] += 1
        if pending is not None or current_name is not None:
            raise ValueError('unconsumed message at script end: ' + sid)
        label_ids = {i for i, text in enumerate(strings) if text in labels}
        used.update(label_ids)
        if any((JP.search(text) for i, text in enumerate(strings) if i not in used)):
            raise ValueError('unclassified Japanese pool string: ' + sid)
        totals['nonempty_unused_resource_strings'] += sum((bool(text) for i, text in enumerate(strings) if i not in used))
        scripts.append({'id': sid, 'title': title, 'route': route, 'lines': len(lines) - start})
    totals['lines'] = len(lines)
    if len(lines) != totals['body_lines'] + totals['choice_lines']:
        raise ValueError('source-to-output line count mismatch')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join(lines) + '\n')
    summary = {'source': str(src), 'archive_sha256': hashlib.sha256(data).hexdigest(), 'members': {'total': len(entries), 'ja': len(ja), 'en': len(en)}, 'registered': len(rows), 'missing_addon': [{'id': sid, **rows[sid]} for sid in sorted(missing)], 'protagonist': name_map, 'routes': dict(route_counts), 'titles': dict(title_counts), 'totals': dict(totals), 'opcodes': dict(opcodes), 'bytes': out.stat().st_size, 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'validation': 'PASS: strict boundaries, paired waits, local targets, ownership and Japanese string coverage'}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as stream:
            for row in sources:
                stream.write(json.dumps(row, ensure_ascii=False) + '\n')
        (audit / 'scripts.json').write_text(json.dumps(scripts, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit', type=Path, help='temporary source mapping and extraction summary')
    args = parser.parse_args()
    extract(args.source, args.output, args.audit)
