# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Strict Japanese route selection for both Switch Hoshioji volumes."""
import collections
import hashlib
import json
import re
import struct
from .bezel_voltage import bin_strings, members, scb, unpack
from .lua52 import decode, parse
SUFFIX = 'nxonnx32.bea'
ID = re.compile('\\d{9}')
JP = re.compile('[ぁ-ヿ一-鿿]')
ROUTES = {1: 'レオン', 2: 'カルノ', 3: 'ヒュードハウト', 4: 'テオルス', 5: 'アイゴヌルス', 6: 'トクソルーヴェ', 7: 'ジュゴラビス', 8: 'スコルピオ', 9: 'クリオフ', 10: 'パルティノ', 11: 'デューイ', 12: 'イクエス'}
EDITIONS = {'seigan': ('誓願院編', '01005eb00ea10000', {0, 1, 2, 3, 4, 5, 6}), 'seisai': ('制裁院編', '01008af00ea12000', {0, 7, 8, 9, 10, 11, 12})}

def registration(raw):
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    integers = struct.unpack_from('<I', raw, 8)[0]
    table = struct.unpack_from('<I', raw, 20)[0]
    padded = count + count % 2
    if strings[0] != 'sssi' or len(strings) != 1 + count * 3 or integers != padded or (table != 28 + padded * 2):
        raise ValueError('unexpected sssi story table')
    values = struct.unpack_from('<%dH' % padded, raw, 28)
    if padded != count and values[-1] != 65535:
        raise ValueError('invalid sssi alignment padding')
    rows = [[strings[1 + i], strings[1 + count + i], strings[1 + count * 2 + i], values[i]] for i in range(count)]
    if len({r[0] for r in rows}) != count or any((not ID.fullmatch(r[0]) or r[3] not in {0, *ROUTES} for r in rows)):
        raise ValueError('invalid registered ID or character')
    return rows

def verify_edition(src):
    boot = (src / 'boot.lua').read_bytes().decode('cp932')
    editions = [edition for edition, (title, app_id, _) in EDITIONS.items() if title in boot and app_id in boot.lower()]
    if len(editions) != 1:
        raise ValueError('bootstrap does not identify a supported Hoshioji volume')
    raw = (src / 'Archive' / ('lua.' + SUFFIX)).read_bytes()
    entries = members(raw)
    p = None
    for entry in entries:
        data = unpack(raw, entry)
        if data[:4] != b'BZLA':
            raise ValueError('unexpected Lua wrapper')
        parsed = parse(data[20:])
        if entry[0] == 'lua/charasel.lua':
            p = parsed
    if p is None:
        raise ValueError('missing character selection Lua')

    def key(pc):
        op, a, b, c, bx = decode(p['code'][pc])
        if op not in {'GETTABLE', 'SELF'} or c < 256:
            raise ValueError('changed character selection instruction')
        return p['consts'][c - 256]
    if key(92) != 'GetPackage' or decode(p['code'][93])[:4] != ('CALL', 52, 2, 2) or key(97) != 'Seigan' or (decode(p['code'][98])[:4] != ('EQ', 0, 52, 56)) or (decode(p['code'][99])[0] != 'JMP') or ([key(i) for i in range(101, 107)] != ['Leon', 'Karno', 'Huedhaut', 'Teorus', 'Aigonorus', 'Tauxolouve']) or (decode(p['code'][107])[:4] != ('SETLIST', 56, 6, 1)) or ([key(i) for i in range(111, 117)] != ['Zyglavis', 'Scorpio', 'Krioff', 'Partheno', 'Dui', 'Ichthys']) or (decode(p['code'][117])[:4] != ('SETLIST', 56, 6, 1)):
        raise ValueError('package-dependent menu differs from the verified build')
    return (editions[0], len(entries))

def extract(src, out, audit=None):
    edition, lua_count = verify_edition(src)
    selected_routes = EDITIONS[edition][2]
    static = {}
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entries = members(data)
        if len(entries) != 1:
            raise ValueError('expected a single static table: ' + path.name)
        static[path.name] = unpack(data, entries[0])
    key = lambda name: 'static~' + name + '.' + SUFFIX
    rows = registration(static['static~script.bin.nxonnx32.jaJP.bea'])
    english_rows = registration(static['static~script.bin.nxonnx32.enUS.bea'])
    if {r[0]: r[3] for r in rows} != {r[0]: r[3] for r in english_rows}:
        raise ValueError('Japanese and English registrations differ')
    registered = {r[0] for r in rows}
    route = {r[0]: r[3] for r in rows}

    def ids(name):
        return {s for s in bin_strings(static[name]) if ID.fullmatch(s)}
    if ids(key('flagsys.bin')) != registered:
        raise ValueError('flagsys registration differs')
    for name in ('storylist.bin', 'openinfo.bin'):
        if ids(key(name)) != registered - {'110000009'}:
            raise ValueError('story menu registration differs: ' + name)
    for name in ('chapter.bin', 'ending.bin', 'ev.bin', 'gift.bin'):
        if not ids(key(name)) <= registered:
            raise ValueError('unknown story reference: ' + name)
    if '110000009' not in ids(key('ev.bin')) or route['110000009'] != 0:
        raise ValueError('internal common prologue registration differs')
    loc = bin_strings(static[key('localize.bin')])
    stride = loc.index('苗字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization column alignment differs')
    names = {}
    for field, macro, prompt in [('NAMEENTRY_LASTNAME', '#NAME[1]', '苗字を入力してください'), ('NAMEENTRY_FIRSTNAME', '#NAME[2]', '名前を入力してください')]:
        value = loc[loc.index(field) + stride]
        if not value or value != loc[loc.index(prompt) + 2]:
            raise ValueError('default protagonist name mismatch')
        names[macro] = value
    replacements = collections.Counter()

    def expand(text):
        replacements['layout_LF'] += text.count('\n')
        text = text.replace('\n', '')
        for macro, value in names.items():
            replacements[macro] += text.count(macro)
            text = text.replace(macro, value)
        if re.search('#NAME\\[|\\[\\d+\\]|\\\\[nr]', text) or any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or ord(c) == 65533 for c in text)):
            raise ValueError('unresolved macro or unexpected character: ' + text)
        return text
    data = (src / 'Archive' / ('script.' + SUFFIX)).read_bytes()
    entries = members(data)
    ja, en = ({}, {})
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script path: ' + entry[0])
        (ja if match[1] == 'ja' else en)[match[2]] = entry
    if set(en) != registered or not set(ja) <= registered:
        raise ValueError('script members and registration differ')
    missing = registered - set(ja)
    if missing != {r[0] for r in rows if r[1] == '未収録'}:
        raise ValueError('missing Japanese stories are not marked unrecorded')
    selected = {sid for sid in ja if route[sid] in selected_routes}
    lines, sources, scripts = ([], [], [])
    totals, excluded, opcodes = (collections.Counter(), collections.Counter(), collections.Counter())
    route_counts, heading_counts = (collections.Counter(), collections.Counter())
    character_evidence = collections.Counter()
    for sid in sorted(ja):
        strings, commands, labels = scb(unpack(data, ja[sid]))
        take = sid in selected
        counts = totals if take else excluded
        used = set()
        current_name, pending, opened = (None, None, False)
        start = len(lines)
        script_names = {strings[a[0]] for _, op, a in commands if op == 11}
        if route[sid]:
            character = ROUTES[route[sid]]
            if character in script_names:
                evidence = 'exact_name'
            elif character == 'デューイ' and '裏デューイ' in script_names:
                evidence = 'alternate_name'
            elif any((character in strings[a[0]] for _, op, a in commands if op == 12)):
                evidence = 'narrative_reference'
            else:
                raise ValueError('story and registered character disagree: ' + sid)
            if take:
                character_evidence[evidence] += 1
        if take:
            route_counts[route[sid]] += 1
            heading_counts[next((r[1] for r in rows if r[0] == sid))] += 1

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string reference: ' + sid)
            return strings[index]

        def emit(kind, text, off, click=None):
            if take:
                value = expand(text)
                if not value.strip():
                    raise ValueError('whitespace-only displayed text: ' + sid)
                lines.append(value)
                sources.append({'line': len(lines), 'script': sid, 'route': route[sid], 'kind': kind, 'text_offset': off, 'click_offset': click})
        for i, (off, op, a) in enumerate(commands):
            if take:
                opcodes[str(op)] += 1
            if op == 5:
                if len(a) != 2 or opened or pending is not None:
                    raise ValueError('invalid message opening: ' + sid)
                opened = True
                counts['message_openings'] += 1
            elif op == 11:
                if len(a) != 1 or not opened or current_name is not None or (pending is not None):
                    raise ValueError('invalid name state: ' + sid)
                current_name = S(a[0])
                used.add(a[0])
                counts['name_commands'] += 1
            elif op == 12:
                if len(a) != 1 or not opened or current_name is None or (pending is not None) or (not i) or (commands[i - 1][1] != 11):
                    raise ValueError('invalid name/text pairing: ' + sid)
                body = S(a[0])
                used.add(a[0])
                pending = (off, body)
                counts['text_commands'] += 1
                counts['text' if body else 'empty_text'] += 1
                if body:
                    counts['named_text'] += bool(current_name)
            elif op == 17:
                if a or not opened or pending is None:
                    raise ValueError('invalid message submission: ' + sid)
                text_off, body = pending
                if body:
                    emit('text', current_name + body, text_off, off)
                counts['clicks'] += 1
                current_name, pending, opened = (None, None, False)
            elif op == 18:
                if len(a) != 1 or S(a[0]) not in labels:
                    raise ValueError('invalid local jump: ' + sid)
                counts['local_jumps'] += 1
            elif op == 19:
                if len(a) != 24 or pending is not None or opened:
                    raise ValueError('invalid choice table: ' + sid)
                counts['choice_commands'] += 1
                for j in range(0, 24, 3):
                    text = S(a[j])
                    used.add(a[j])
                    if text:
                        emit('option', text, off)
                        counts['options'] += 1
                    for target in (S(a[j + 1]), S(a[j + 2])):
                        if target and target not in labels:
                            raise ValueError('choice target is not a local label: ' + sid)
            elif op in (26, 30) and a and JP.search(S(a[0])):
                if a[0] not in {b[0] for _, t, b in commands if t == 12}:
                    raise ValueError('independent narrative summary: ' + sid)
                used.add(a[0])
                counts['duplicate_summary_refs'] += 1
        if opened or pending is not None or current_name is not None:
            raise ValueError('unconsumed message at script end: ' + sid)
        unknown = [(i, s) for i, s in enumerate(strings) if JP.search(s) and i not in used]
        if unknown:
            raise ValueError('unclassified Japanese pool entries: ' + sid + ' ' + repr(unknown[:3]))
        if take:
            scripts.append({'id': sid, 'route': route[sid], 'rows': len(lines) - start})
    if len(lines) != totals['text'] + totals['options'] or {s['id'] for s in scripts} != selected:
        raise ValueError('source/output coverage mismatch')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'edition': edition, 'application_id': EDITIONS[edition][1], 'script_sha256': hashlib.sha256(data).hexdigest(), 'lua_members': lua_count, 'registered': len(registered), 'ja_members': len(ja), 'en_members': len(en), 'selected_scripts': len(selected), 'excluded_scripts': len(ja) - len(selected), 'missing_ja': len(missing), 'missing_target_ja': sum((route[s] in selected_routes for s in missing)), 'routes': dict(route_counts), 'categories': dict(heading_counts), 'names': names, 'character_evidence': dict(character_evidence), 'totals': dict(totals), 'excluded': dict(excluded), 'opcodes': dict(opcodes), 'replacements': dict(replacements), 'rows': len(lines), 'bytes': out.stat().st_size, 'unclassified_japanese': 0, 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest()}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (audit / 'scripts.json').write_text(json.dumps(scripts, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
        with (audit / 'sources.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row in sources:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    return summary
