# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Verified Japanese narrative selection for both Switch Koyoi volumes."""
import collections
import hashlib
import json
import pickle
import re
import struct
from pathlib import Path
from .bezel_voltage import bin_strings, members, scb, unpack
from .lua52 import parse as lua_parse, decode as lua_decode
ID = re.compile('\\d{9}')
JP = re.compile('[ぁ-ヿ一-鿿]')
ROUTES = {1: '雅', 2: '千影', 4: '京牙', 5: '雪之丞', 6: '沙門', 7: '綺龍'}
EDITIONS = {'kiryu': ('綺龍・千影・雪之丞', '010068300e08e000', {0, 2, 5, 7}), 'miyabi': ('雅・京牙・沙門', '0100c2000e08c000', {0, 1, 4, 6})}
SUFFIX = 'nxonnx32.bea'

def story_rows(raw):
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    table = struct.unpack_from('<I', raw, 20)[0]
    if strings[0] != 'sssiis' or len(strings) != 1 + count * 4 or struct.unpack_from('<I', raw, 8)[0] != count * 2 or (table != 28 + count * 4):
        raise ValueError('unexpected sssiis story registration')
    ints = struct.unpack_from('<%dH' % (count * 2), raw, 28)
    rows = [[strings[1 + i], strings[1 + count + i], strings[1 + count * 2 + i], ints[i], ints[count + i], strings[1 + count * 3 + i]] for i in range(count)]
    if len({r[0] for r in rows}) != count or any((not ID.fullmatch(r[0]) or r[3] not in {0, *ROUTES} for r in rows)):
        raise ValueError('invalid story registration or route')
    return rows

def verify_edition(src, edition='kiryu'):
    edition_name, application_id, included = EDITIONS[edition]
    boot = (src / 'boot.lua').read_bytes().decode('cp932')
    if edition_name not in boot or application_id not in boot.lower():
        raise ValueError('source bootstrap is not the confirmed ' + edition + ' volume')
    data = (src / 'Archive' / ('lua.' + SUFFIX)).read_bytes()
    lua = {e[0]: unpack(data, e) for e in members(data)}
    parsed = {}
    for name, raw in lua.items():
        if raw[:4] != b'BZLA':
            raise ValueError('unexpected Lua wrapper: ' + name)
        parsed[name] = lua_parse(raw[20:])
    p = parsed['lua/charasel.lua']

    def key(pc):
        op, a, b, c, bx = lua_decode(p['code'][pc])
        if op != 'GETTABLE' or c < 256:
            raise ValueError('changed package menu')
        return p['consts'][c - 256]
    getpackage = lua_decode(p['code'][76])
    if getpackage[:3] != ('SELF', 46, 2) or getpackage[3] < 256 or p['consts'][getpackage[3] - 256] != 'GetPackage' or (lua_decode(p['code'][77])[:4] != ('CALL', 46, 2, 2)) or (key(94) != 'Miyabi') or (lua_decode(p['code'][95])[0] != 'EQ') or (lua_decode(p['code'][96])[0] != 'JMP') or ([key(i) for i in range(98, 104)] != ['Miyabi', 'Kyouga', 'Samon'] * 2) or ([key(i) for i in range(108, 114)] != ['Kiryu', 'Chikage', 'Yukinojyo'] * 2) or (lua_decode(p['code'][104])[0] != 'SETLIST') or (lua_decode(p['code'][114])[0] != 'SETLIST'):
        raise ValueError('package-dependent character menu differs from verified build')
    return len(parsed)

def extract(src, out, audit=None, dlc=None, edition='kiryu'):
    included = EDITIONS[edition][2]
    lua_count = verify_edition(src, edition)
    static, raw_static = ({}, {})
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entries = members(data)
        if len(entries) != 1:
            raise ValueError('expected one BIN_ member: ' + path.name)
        raw = unpack(data, entries[0])
        raw_static[path.name] = raw
        if path.name.startswith('static~bgm.'):
            n = struct.unpack_from('<I', raw, 12)[0]
            table, base = struct.unpack_from('<II', raw, 20)
            if raw[:4] != b'BIN_' or table + n * 4 != base:
                raise ValueError('invalid music labels')
            static[path.name] = [raw[base + o:raw.index(b'\x00', base + o)].decode('cp932') for o in struct.unpack_from('<%dI' % n, raw, table)]
        else:
            static[path.name] = bin_strings(raw)

    def key(base):
        return 'static~' + base + '.' + SUFFIX

    def ids(name):
        return {s for s in static[name] if ID.fullmatch(s)}
    story_key = 'static~script.bin.nxonnx32.jaJP.bea'
    stories = story_rows(raw_static[story_key])
    registered = {r[0] for r in stories}
    base = {r[0] for r in stories if r[4] == 0}
    addon = registered - base
    selected_ids = {r[0] for r in stories if r[3] in included and r[4] == 0}
    selected_addon = {r[0] for r in stories if r[3] in included and r[4] != 0}
    route_by_id = {r[0]: r[3] for r in stories}
    for name in ('static~script.bin.nxonnx32.enUS.bea', key('storylist.bin'), key('flagsys.bin'), key('openinfo.bin')):
        if ids(name) != registered:
            raise ValueError('story registration differs: ' + name)
    for name in ('static~chapter.bin.nxonnx32.jaJP.bea', key('ending.bin')):
        if not ids(name) <= base:
            raise ValueError('base chapter reference outside base registration')
    if not ids('static~chapter_addon.bin.nxonnx32.jaJP.bea') <= addon:
        raise ValueError('add-on chapter reference outside add-on registration')
    for name in (key('storylist.bin'), key('openinfo.bin')):
        strings = static[name]
        count = struct.unpack_from('<H', raw_static[name], 6)[0]
        columns = strings[0].count('s')
        if len(strings) != 1 + count * columns:
            raise ValueError('invalid string table schema')
        if name == key('storylist.bin'):
            listed = collections.Counter((s for s in strings[1:] if s))
            if set(listed) != registered or any((n != 1 for n in listed.values())):
                raise ValueError('story list does not consume registration exactly once')
    loc = static[key('localize.bin')]
    stride = loc.index('苗字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language stride differs')
    names = {}
    for field, macro, prompt in [('NAMEENTRY_LASTNAME', '#NAME[1]', '苗字を入力してください'), ('NAMEENTRY_FIRSTNAME', '#NAME[2]', '名前を入力してください')]:
        value = loc[loc.index(field) + stride]
        if value != loc[loc.index(prompt) + 2] or not value:
            raise ValueError('default name mismatch')
        names[macro] = value
    replacements = collections.Counter()

    def expand(text):
        replacements['layout_newlines'] += text.count('\n')
        text = text.replace('\n', '')
        for macro, value in names.items():
            replacements[macro] += text.count(macro)
            text = text.replace(macro, value)
        if re.search('#NAME\\[|\\[\\d+\\]|\\\\[nr]', text) or any((ord(ch) < 32 for ch in text)):
            raise ValueError('unresolved macro or control: ' + text)
        return text
    data = (src / 'Archive' / ('script.' + SUFFIX)).read_bytes()
    entries = members(data)
    ja, en = ({}, {})
    parsed = {}
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected narrative path: ' + entry[0])
        sid = match[2]
        (ja if match[1] == 'ja' else en)[sid] = entry
        raw = unpack(data, entry)
        parsed[entry[0]] = scb(raw)
    if set(ja) != base or set(en) != base or addon & (set(ja) | set(en)):
        raise ValueError('base/add-on registration and actual members differ')
    base_ja, base_en = (len(ja), len(en))
    dlc_files = list((src / 'Archive').glob('script~*.bea'))
    if dlc:
        dlc_files.extend((dlc / 'Archive').glob('script~*.bea'))
    dlc_ids = set()
    for path in sorted(dlc_files):
        match = re.fullmatch('script~(ja|en)~(\\d{9})\\.scb\\.nxonnx32\\.bea', path.name)
        if not match:
            raise ValueError('unexpected DLC script resource: ' + path.name)
        language, sid = match.groups()
        if sid not in selected_addon:
            raise ValueError('DLC belongs to another volume or unknown chapter: ' + sid)
        content = path.read_bytes()
        part = members(content)
        if len(part) != 1 or part[0][0] != f'script/{language}/{sid}.scb':
            raise ValueError('DLC internal path mismatch')
        entry = part[0]
        if entry[0] in parsed:
            raise ValueError('duplicate DLC narrative source: ' + entry[0])
        parsed[entry[0]] = scb(unpack(content, entry))
        (ja if language == 'ja' else en)[sid] = entry
        dlc_ids.add(sid)
    if set(ja) != set(en):
        raise ValueError('DLC Japanese and English chapter coverage differs')
    selected_ids |= dlc_ids
    missing_selected_addon = selected_addon - dlc_ids
    if dlc and missing_selected_addon:
        raise ValueError('provided DLC does not complete the target registered chapters')
    lines, sources, scripts = ([], [], [])
    totals, opcodes, visible_names = (collections.Counter(), collections.Counter(), collections.Counter())
    excluded_counts = collections.Counter()
    for sid, entry in ja.items():
        strings, commands, labels = parsed[entry[0]]
        selected = sid in selected_ids
        counts = totals if selected else excluded_counts
        route = route_by_id[sid]
        script_names = {strings[a[0]] for _, op, a in commands if op == 11 and len(a) == 1}
        expected = {ROUTES[route]} if route else set(ROUTES.values())
        if route and (not script_names & expected):
            raise ValueError('script and registered route disagree: ' + sid)
        current_name, pending = (None, None)
        used, start = (set(), len(lines))

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid display reference: ' + sid)
            return strings[index]

        def emit(kind, text, off, click=None):
            if not selected:
                return
            value = expand(text)
            if not value.strip():
                raise ValueError('whitespace-only displayed text: ' + sid)
            lines.append(value)
            sources.append({'line': len(lines), 'script': sid, 'route': route, 'kind': kind, 'text_offset': off, 'click_offset': click})
        for i, (off, op, args) in enumerate(commands):
            if selected:
                opcodes[str(op)] += 1
            if op == 11:
                if len(args) != 1:
                    raise ValueError('invalid name command: ' + sid)
                if pending is not None:
                    if pending[1] or current_name:
                        raise ValueError('unconsumed nonempty name/text: ' + sid)
                    counts['replaced_empty_records'] += 1
                    pending = None
                current_name = S(args[0])
                used.add(args[0])
                counts['name_commands'] += 1
                if selected:
                    visible_names[current_name] += 1
            elif op == 12:
                if len(args) != 1 or current_name is None or pending is not None or (not i) or (commands[i - 1][1] != 11):
                    raise ValueError('invalid name/text/click pairing: ' + sid)
                body = S(args[0])
                used.add(args[0])
                pending = (off, body)
                counts['text_commands'] += 1
                counts['text' if body else 'empty_text'] += 1
                if body:
                    counts['named_text'] += bool(current_name)
            elif op == 17:
                if args:
                    raise ValueError('invalid wait: ' + sid)
                counts['clicks'] += 1
                if pending is not None:
                    text_off, body = pending
                    counts['text_clicks'] += 1
                    if body:
                        emit('text', current_name + body, text_off, off)
                    elif current_name:
                        counts['name_only_empty_body'] += 1
                else:
                    counts['no_text_clicks'] += 1
                current_name, pending = (None, None)
            elif op == 19:
                if len(args) != 24 or pending is not None:
                    raise ValueError('invalid choice table: ' + sid)
                counts['choice_commands'] += 1
                for j in range(0, 24, 3):
                    text = S(args[j])
                    used.add(args[j])
                    if text:
                        emit('option', text, off)
                        counts['options'] += 1
                    target = S(args[j + 1])
                    if target and target not in labels:
                        raise ValueError('choice label is not local: ' + sid)
            elif op == 18:
                if len(args) != 1 or S(args[0]) not in labels:
                    raise ValueError('jump label is not local: ' + sid)
                counts['local_jumps'] += 1
        if pending is not None:
            if pending[1] or current_name:
                raise ValueError('unconsumed nonempty text at script end: ' + sid)
            counts['empty_tail_records'] += 1
        outside = [(j, t) for j, t in enumerate(strings) if JP.search(t) and j not in used]
        if outside:
            raise ValueError('Japanese outside display fields: ' + sid + ' ' + repr(outside[:3]))
        counts['scripts'] += 1
        if selected:
            scripts.append({'id': sid, 'route': route, 'first_line': start + 1, 'rows': len(lines) - start})
    if len(lines) != totals['text'] + totals['options']:
        raise ValueError('row accounting does not close')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'edition': edition, 'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'base_ja': base_ja, 'base_en': base_en, 'ja': len(ja), 'en': len(en), 'registered': len(registered), 'included_scripts': len(selected_ids), 'included_dlc_scripts': len(dlc_ids), 'other_volume_scripts': len(base - selected_ids), 'missing_addon': len(addon - dlc_ids), 'missing_selected_addon': len(missing_selected_addon), 'lua_units': lua_count, 'names': names, 'counts': dict(totals), 'excluded_counts': dict(excluded_counts), 'replacements': dict(replacements), 'opcodes': dict(opcodes), 'route_counts': dict(collections.Counter((r[3] for r in stories if r[0] in selected_ids)))}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        with (audit / 'parsed.pkl').open('wb') as f:
            pickle.dump({'parsed': parsed, 'stories': stories, 'names': names}, f, protocol=5)
        for name, value in [('summary.json', summary), ('scripts.json', scripts), ('names.json', visible_names)]:
            (audit / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row in sources:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
