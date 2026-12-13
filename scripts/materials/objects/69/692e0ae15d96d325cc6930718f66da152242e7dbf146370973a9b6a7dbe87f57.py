# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""至極の男～もう一度愛される夜 (Switch): extract registered Japanese stories.

Validate the Kings project, bilingual registration, exact route names, source
members, local labels and one text record per input wait. Script IDs can have
an 'a' suffix; completion flags with 'c' are not additional script members.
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
ID = re.compile('\\d{9}a?')
JP = re.compile('[ぁ-ヿ一-鿿]')
ROUTES = {1: '紅崎瀧', 2: '白神潔人', 3: '蘭堂駿', 4: '相楽陽介'}
EMPTY_MEMBERS = {'110100035', '110200035', '110300035', '110400035'}
UNPROVIDED_OPEN_ROWS = {'310308011', '310308021'}
ARITY = {1: 1, 2: 5, 6: 2, 7: 3, 8: 1, 9: 1, 10: 0, 11: 0, 12: 1, 13: 0, 14: 0, 15: 1, 16: 24, 17: 0, 18: 0, 19: 1, 20: 0, 21: 1, 22: 0, 23: 4, 24: 0, 27: 4, 28: 0, 29: 0, 30: 0, 31: 0, 32: 0, 33: 0, 34: 0, 35: 0, 37: 1}

def registration(raw):
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    padded = count + count % 2
    if strings[0] != 'sssssis' or len(strings) != 1 + 6 * count or struct.unpack_from('<I', raw, 8)[0] != padded or (struct.unpack_from('<I', raw, 20)[0] != 28 + padded * 2):
        raise ValueError('unexpected bilingual registration layout')
    roles = struct.unpack_from('<%dH' % padded, raw, 28)
    if padded != count and roles[-1] != 65535:
        raise ValueError('invalid registration padding')
    rows = {}
    for i in range(count):
        sid, title = (strings[1 + i], strings[1 + count + i])
        role = roles[i]
        if not ID.fullmatch(sid) or sid in rows or role not in {0, *ROUTES} or (role and (not title.startswith(ROUTES[role] + ':'))) or (not role and title != 'プロローグ'):
            raise ValueError('invalid script or route registration: ' + sid)
        rows[sid] = {'role': role, 'title': title, 'chapter': strings[1 + 2 * count + i]}
    return rows

def extract(src, out, audit=None):
    if 'BezelEngineInitializer' not in (src / 'boot.lua').read_text(encoding='utf-8-sig'):
        raise ValueError('unexpected game bootstrap')
    if 'VoltageKings' not in (src / 'assetsDirectoryPath').read_text(encoding='utf-8-sig'):
        raise ValueError('source does not identify the Kings project')
    static = {}
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entry, = members(data)
        static[path.name] = unpack(data, entry)
    rows = registration(static['static~script.bin.nx.bea'])
    registered = set(rows)

    def ids(name):
        return {s for s in bin_strings(static[name]) if ID.fullmatch(s)}
    if ids('static~storylist.bin.nx.bea') != registered:
        raise ValueError('story menu registration differs')
    if ids('static~openinfo.bin.nx.bea') != registered | UNPROVIDED_OPEN_ROWS:
        raise ValueError('effective 1.0.3 openinfo differs from verified scope')
    if not registered <= ids('static~flagsys.bin.nx.bea'):
        raise ValueError('registered story missing from system flags')
    for name in ('static~chapter.bin.nx.bea', 'static~ending.bin.nx.bea', 'static~select.bin.nx.jaJP.bea', 'static~select.bin.nx.enUS.bea', 'static~ev.bin.nx.bea'):
        if not ids(name) <= registered:
            raise ValueError('unknown registered story reference: ' + name)
    lua_data = (src / 'Archive/lua.nx.bea').read_bytes()
    lua = {}
    for entry in members(lua_data):
        raw = unpack(lua_data, entry)
        if raw[:4] != b'BZLA':
            raise ValueError('unexpected Lua wrapper')
        lua[entry[0]] = parse(raw[20:])
    if [s for s in lua['lua/charasel.lua']['consts'] if s in {'Taki', 'Kiyohito', 'Shun', 'Yosuke'}] != ['Taki', 'Kiyohito', 'Shun', 'Yosuke']:
        raise ValueError('character selection differs')
    if not any(('SetStartScript' in p['consts'] and 'GetChapterStoryFileName' in p['consts'] for _, p in walk(lua['lua/storyselect.lua']))):
        raise ValueError('missing registered story playback chain')
    loc = bin_strings(static['static~localize.bin.nx.bea'])
    stride = loc.index('名字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language alignment differs')
    names = {}
    for key, macro, prompt in [('NAMEENTRY_LASTNAME', '#NAME[1]', '名字を入力してください'), ('NAMEENTRY_FIRSTNAME', '#NAME[2]', '名前を入力してください')]:
        value = loc[loc.index(key) + stride]
        if not value or value != loc[loc.index(prompt) + 2]:
            raise ValueError('default protagonist name mismatch')
        names[macro] = value
    counts = collections.Counter()

    def expand(text):
        for macro, value in names.items():
            counts[macro] += text.count(macro)
            text = text.replace(macro, value)
        if re.search('#NAME\\[|\\[\\d+\\]|\\\\[nr]', text) or any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or ord(c) == 65533 for c in text)):
            raise ValueError('unexpected macro or character: ' + text)
        return text
    archives = list((src / 'Archive').glob('script*.bea'))
    if len(archives) != 1 or archives[0].name != 'script.nx.bea':
        raise ValueError('unexpected additional story archive')
    data = archives[0].read_bytes()
    entries = members(data)
    ja, en = ({}, set())
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9}a?)\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script member: ' + entry[0])
        if match[1] == 'ja':
            ja[match[2]] = entry
        else:
            en.add(match[2])
    if set(ja) != registered | EMPTY_MEMBERS or en != set(ja):
        raise ValueError('contained stories and registered edition differ')
    gift_ids = ids('static~gift.bin.nx.bea')
    if not gift_ids & (set(ja) | en) <= registered:
        raise ValueError('gift table references an unregistered provided script')
    lines, sources, per_script = ([], [], [])
    opcodes = collections.Counter()
    role_counts = collections.Counter()
    named_empty = []
    for sid, entry in ja.items():
        raw = unpack(data, entry)
        strings, commands, labels = scb(raw)
        take = sid in registered

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string reference: ' + sid)
            return strings[index]
        script_names = {S(a[0]) for _, op, a in commands if op == 8}
        if take and rows[sid]['role'] and (ROUTES[rows[sid]['role']] not in script_names):
            raise ValueError('registered route and exact name tags disagree: ' + sid)
        start = len(lines)
        pending, current_name = (None, None)
        used = set()

        def emit(kind, text, text_off, click=None):
            if not take:
                raise ValueError('nonempty text in excluded member: ' + sid)
            text = expand(text)
            if not text.strip():
                raise ValueError('whitespace-only output: ' + sid)
            lines.append(text)
            sources.append({'line': len(lines), 'script': sid, 'kind': kind, 'text_offset': text_off, 'click_offset': click})
        for i, (off, op, a) in enumerate(commands):
            if op not in ARITY or len(a) != ARITY[op]:
                raise ValueError('unknown opcode or operand layout: %s %x' % (sid, op))
            if take:
                opcodes[str(op)] += 1
            if op == 8:
                if pending is not None:
                    raise ValueError('unconsumed text before name: ' + sid)
                current_name = S(a[0])
                used.add(a[0])
                if take:
                    counts['name_commands'] += 1
            elif op == 9:
                if current_name is None or pending is not None or (not i) or (commands[i - 1][1] != 8):
                    raise ValueError('invalid text/name/wait pairing: ' + sid)
                body = S(a[0])
                used.add(a[0])
                pending = (off, body)
                if take:
                    counts['text_commands'] += 1
                    counts['text' if body.strip() else 'empty_text'] += 1
                    if body and (not body.strip()):
                        counts['whitespace_only_text'] += 1
                    if body.strip():
                        counts['named_text'] += bool(current_name)
            elif op == 14:
                if take:
                    counts['clicks'] += 1
                if pending is not None:
                    text_off, body = pending
                    if take:
                        counts['text_clicks'] += 1
                    if body.strip():
                        emit('text', current_name + body, text_off, off)
                    elif current_name:
                        if not take:
                            raise ValueError('nonempty name in excluded member')
                        named_empty.append({'script': sid, 'text_offset': text_off, 'name': current_name})
                elif take:
                    counts['no_text_clicks'] += 1
                current_name, pending = (None, None)
            elif op == 15:
                if S(a[0]) not in labels:
                    raise ValueError('jump target is not a local label: ' + sid)
                if take:
                    counts['local_jumps'] += 1
            elif op == 16:
                if pending is not None:
                    raise ValueError('unconsumed text before choice: ' + sid)
                if take:
                    counts['choice_commands'] += 1
                for j in range(0, 24, 3):
                    text = S(a[j])
                    used.add(a[j])
                    target = S(a[j + 1])
                    if target and target not in labels:
                        raise ValueError('choice target is not a local label: ' + sid)
                    if text:
                        emit('option', text, off)
                        counts['options'] += 1
            elif op == 10 and pending is not None:
                raise ValueError('unconsumed text at clear: ' + sid)
        if pending is not None:
            raise ValueError('unconsumed text at script end: ' + sid)
        outside = [(j, s) for j, s in enumerate(strings) if j not in used and JP.search(s)]
        if outside:
            raise ValueError('Japanese strings outside display fields: %s %r' % (sid, outside[:3]))
        if take:
            counts['scripts'] += 1
            role_counts[rows[sid]['role']] += 1
            per_script.append({'id': sid, **rows[sid], 'first_line': start + 1, 'rows': len(lines) - start, 'sha256': hashlib.sha256(raw).hexdigest()})
    if len(lines) != counts['text'] + counts['options']:
        raise ValueError('text and option counts do not close')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'ja': len(ja), 'en': len(en), 'registered': len(registered), 'names': names, 'counts': dict(counts), 'opcodes': dict(opcodes), 'role_counts': dict(role_counts), 'excluded_empty_members': sorted(EMPTY_MEMBERS), 'unprovided_open_rows': sorted(UNPROVIDED_OPEN_ROWS), 'name_only_empty_body': named_empty, 'gift_ids': len(gift_ids), 'gift_provided_registered': sorted(gift_ids & registered), 'gift_unprovided_ids': len(gift_ids - set(ja))}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (audit / 'scripts.json').write_text(json.dumps(per_script, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row in sources:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('romfs', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--audit', type=Path)
    args = parser.parse_args()
    extract(args.romfs, args.out, args.audit)
