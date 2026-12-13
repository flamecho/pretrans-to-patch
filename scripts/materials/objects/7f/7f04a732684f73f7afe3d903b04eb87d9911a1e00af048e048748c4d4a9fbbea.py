# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""眠らぬ街のシンデレラ（Switch）：按本版故事登记提取日文正文和选项。

Validate SCNE members, indexed SCB sections, local jumps, protagonist defaults,
route registration and one-message-per-wait pairing. Preserve source spelling,
including the documented bare numeric prefixes inside source text operands.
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
ROUTES = {1: ('北大路悠月', '悠月'), 2: ('廣瀬遼一', '遼一'), 3: ('藍島ノエル', 'ノエル'), 4: ('國府田千早', '千早'), 5: ('影山未来', '未来')}
ARITY = {1: 1, 3: 1, 4: 2, 6: 0, 7: 1, 8: 1, 9: 0, 10: 0, 11: 1, 12: 0, 13: 0, 14: 1, 15: 24, 16: 0, 17: 0, 18: 0, 19: 1, 29: 0, 30: 0, 31: 0, 32: 0, 35: 0, 37: 1}
NUMERIC_PREFIXES = {('110306011', 2360): '[31]', ('110312011', 5808): '[31]', ('110316011', 1492): '[31]', ('110316021', 1508): '[31]', ('110503011', 868): '[31]', ('110505011', 5620): '[31]', ('110508011', 228): '[31]', ('110508011', 2036): '[10]', ('120301011', 4048): '[31]', ('120302011', 620): '[31]', ('120302011', 1348): '[31]', ('120302011', 5596): '[31]', ('120502011', 3920): '[9]', ('140308011', 3008): '[31]', ('140503011', 384): '[5]', ('140504011', 3904): '[31]', ('140505011', 3484): '[31]', ('140508011', 6392): '[31]', ('170031111', 4116): '[31]', ('250303011', 3432): '[31]', ('250510011', 4300): '[31]', ('250512011', 5040): '[5]'}

def registration(raw):
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    integer_count = struct.unpack_from('<I', raw, 8)[0]
    table = struct.unpack_from('<I', raw, 20)[0]
    padded = count + count % 2
    if strings[0] != 'sssssis' or len(strings) != 1 + count * 6 or integer_count != padded or (table != 28 + padded * 2):
        raise ValueError('unexpected bilingual sssssis registration')
    roles = struct.unpack_from('<%dH' % padded, raw, 28)
    if count != padded and roles[-1] != 65535:
        raise ValueError('invalid registration alignment padding')
    rows = {}
    for i in range(count):
        sid = strings[1 + i]
        title = strings[1 + count + i]
        if not ID.fullmatch(sid) or sid in rows or roles[i] not in {0, *ROUTES}:
            raise ValueError('invalid registered script or role')
        if roles[i] and (not title.startswith(ROUTES[roles[i]][0] + ':')):
            raise ValueError('registered role and Japanese title disagree')
        rows[sid] = {'role': roles[i], 'title': title, 'chapter': strings[1 + count * 2 + i]}
    return rows

def extract(src, out, audit=None):
    if 'BezelEngineInitializer' not in (src / 'boot.lua').read_text(encoding='utf-8-sig'):
        raise ValueError('unexpected bootstrap')
    if 'VoltageSleepless' not in (src / 'assetsDirectoryPath').read_text(encoding='utf-8-sig'):
        raise ValueError('source does not identify the Sleepless project')
    static = {}
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entries = members(data)
        if len(entries) != 1:
            raise ValueError('expected single static BIN_ member: ' + path.name)
        static[path.name] = unpack(data, entries[0])
    rows = registration(static['static~script.bin.nx.bea'])
    registered = set(rows)

    def ids(name):
        return {s for s in bin_strings(static[name]) if ID.fullmatch(s)}
    for name in ('static~storylist.bin.nx.bea', 'static~openinfo.bin.nx.bea'):
        if ids(name) != registered:
            raise ValueError('story/open registration differs: ' + name)
    flags = ids('static~flagsys.bin.nx.bea')
    if not registered <= flags:
        raise ValueError('registered script missing from flagsys')
    for name in ('static~chapter.bin.nx.bea', 'static~ending.bin.nx.bea', 'static~select.bin.nx.jaJP.bea', 'static~select.bin.nx.enUS.bea', 'static~still.bin.nx.bea'):
        if not ids(name) <= registered:
            raise ValueError('unknown script reference: ' + name)
    lua_data = (src / 'Archive/lua.nx.bea').read_bytes()
    lua = {}
    for entry in members(lua_data):
        raw = unpack(lua_data, entry)
        if raw[:4] != b'BZLA':
            raise ValueError('unexpected Lua wrapper')
        lua[entry[0]] = parse(raw[20:])
    chara = lua['lua/charasel.lua']['consts']
    if [s for s in chara if s in {'Yuzuki', 'Ryoichi', 'Noel', 'Chihaya', 'Mirai'}] != ['Yuzuki', 'Ryoichi', 'Noel', 'Chihaya', 'Mirai']:
        raise ValueError('character menu differs from the verified edition')
    if not any(('SetStartScript' in p['consts'] for _, p in walk(lua['lua/storyselect.lua']))):
        raise ValueError('missing story playback entry')
    loc = bin_strings(static['static~localize.bin.nx.bea'])
    stride = loc.index('名字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language stride differs')
    name_map = {}
    for key, macro, prompt in zip(('NAMEENTRY_LASTNAME', 'NAMEENTRY_FIRSTNAME'), ('#NAME[1]', '#NAME[2]'), ('名字を入力してください', '名前を入力してください')):
        default = loc[loc.index(key) + stride]
        if not default or default != loc[loc.index(prompt) + 2]:
            raise ValueError('default protagonist name mismatch')
        name_map[macro] = default
    totals = collections.Counter()

    def expand(text):
        for macro, value in name_map.items():
            totals[macro] += text.count(macro)
            text = text.replace(macro, value)
        if '#NAME' in text or any((ord(c) < 32 for c in text)):
            raise ValueError('unresolved name macro or control character')
        return text
    archives = list((src / 'Archive').glob('script*.bea'))
    if len(archives) != 1 or archives[0].name != 'script.nx.bea':
        raise ValueError('unexpected additional script archives')
    data = archives[0].read_bytes()
    entries = members(data)
    ja, en = ({}, set())
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected member path: ' + entry[0])
        if match[1] == 'ja':
            ja[match[2]] = entry
        else:
            en.add(match[2])
    if set(ja) != registered:
        raise ValueError('Japanese members and registered stories differ')
    if flags != registered | en:
        raise ValueError('unexplained flagsys scripts')
    lines, sources, script_stats = ([], [], [])
    numeric = []
    role_counts = collections.Counter()
    title_counts = collections.Counter()
    for sid, entry in ja.items():
        raw = unpack(data, entry)
        strings, commands, labels = scb(raw)

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        names = {S(a[0]) for _, op, a in commands if op == 7}
        if rows[sid]['role'] and ROUTES[rows[sid]['role']][1] not in names:
            bodies = [S(a[0]) for _, op, a in commands if op == 8]
            if sid not in {'250309011', '250407011'} or not any((ROUTES[rows[sid]['role']][1] in t for t in bodies)):
                raise ValueError('unverified chapter without route character name: ' + sid)
        role_counts[rows[sid]['role']] += 1
        title_counts[rows[sid]['title']] += 1
        pending, current_name = (None, None)
        used = set()
        start = len(lines)

        def emit(kind, text, off, click=None):
            if not text.strip():
                raise ValueError('whitespace-only display: ' + sid)
            lines.append(text)
            sources.append({'line': len(lines), 'script': sid, 'kind': kind, 'text_offset': off, 'click_offset': click})
        for i, (off, op, a) in enumerate(commands):
            if ARITY.get(op) != len(a):
                raise ValueError('unexpected opcode or operand count: ' + sid)
            if op == 7:
                if pending is not None:
                    raise ValueError('unconsumed text before name: ' + sid)
                current_name = S(a[0])
                used.add(a[0])
                totals['name_commands'] += 1
            elif op == 8:
                if current_name is None or pending is not None or (not i) or (commands[i - 1][1] != 7):
                    raise ValueError('invalid name/text pairing: ' + sid)
                body = S(a[0])
                used.add(a[0])
                if re.search('(?<!#NAME)\\[\\d+\\]', body):
                    prefix = NUMERIC_PREFIXES.get((sid, off))
                    if not prefix or not body.startswith(prefix) or current_name:
                        raise ValueError('unverified bare numeric source prefix: ' + sid)
                    numeric.append({'script': sid, 'offset': off, 'line': len(lines) + 1, 'prefix': prefix, 'body': body})
                pending = (off, body)
                totals['text_commands'] += 1
                totals['text' if body else 'empty_text'] += 1
                if body:
                    totals['named_text'] += bool(current_name)
            elif op == 13:
                totals['clicks'] += 1
                if pending is not None:
                    text_off, body = pending
                    totals['text_clicks'] += 1
                    if body:
                        emit('text', expand(current_name) + expand(body), text_off, off)
                    else:
                        totals['name_only_empty_body'] += bool(current_name)
                else:
                    totals['no_text_clicks'] += 1
                pending, current_name = (None, None)
            elif op == 14:
                if S(a[0]) not in labels:
                    raise ValueError('jump target is not a local label: ' + sid)
                totals['local_jumps'] += 1
            elif op == 15:
                if pending is not None:
                    raise ValueError('unconsumed text at choice: ' + sid)
                totals['choice_commands'] += 1
                for j in range(0, 24, 3):
                    text, target = (S(a[j]), S(a[j + 1]))
                    used.add(a[j])
                    if target and target not in labels:
                        raise ValueError('choice target is not local: ' + sid)
                    if text:
                        emit('option', expand(text), off)
                        totals['options'] += 1
            elif pending is not None and op not in {9, 16, 18, 30, 32}:
                raise ValueError('unexpected operation between text and wait: ' + sid)
        if pending is not None:
            raise ValueError('unconsumed text at script end: ' + sid)
        outside = [t for j, t in enumerate(strings) if JP.search(t) and j not in used]
        if outside:
            raise ValueError('Japanese strings outside display operands: ' + sid)
        totals['scripts'] += 1
        script_stats.append({'id': sid, **rows[sid], 'rows': len(lines) - start, 'first_line': start + 1, 'sha256': hashlib.sha256(raw).hexdigest()})
    if len(lines) != totals['text'] + totals['options'] or len(numeric) != len(NUMERIC_PREFIXES):
        raise ValueError('source/output counts do not close')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'ja': len(ja), 'en': len(en), 'registered': len(registered), 'english_only': sorted(en - registered), 'names': name_map, 'counts': dict(totals), 'role_counts': dict(role_counts), 'titles': dict(title_counts), 'numeric_prefix_count': len(numeric), 'gift_ids_without_ja': sorted(ids('static~gift.bin.nx.bea') - registered), 'lua_members': len(lua)}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        for name, obj in [('summary', summary), ('scripts', script_stats), ('numeric_prefixes', numeric)]:
            (audit / (name + '.json')).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for source in sources:
                f.write(json.dumps(source, ensure_ascii=False) + '\n')
    print(json.dumps({k: v for k, v in summary.items() if k not in {'titles', 'gift_ids_without_ja'}}, ensure_ascii=False, indent=2))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('romfs', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    extract(args.romfs, args.out, args.audit)
if __name__ == '__main__':
    main()
