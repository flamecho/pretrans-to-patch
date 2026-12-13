# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""怪盗Ｘ恋の予告状（Switch）：核对日文登记、路线及实际成员后提取正文和选项。"""
import argparse
import collections
import hashlib
import json
import re
import struct
from pathlib import Path
from _lib.bezel_voltage import bin_strings, members, scb, unpack
ID = re.compile('\\d{9}')
JP = re.compile('[ぁ-ヿ一-鿿]')
ROUTES = {1: '拓斗', 2: '健至', 3: '宙', 4: '流輝', 5: '集'}

def story_rows(raw):
    """Verified column-major sssis: four string columns and padded u16 route IDs."""
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    integer_count = struct.unpack_from('<I', raw, 8)[0]
    table = struct.unpack_from('<I', raw, 20)[0]
    padded = count + count % 2
    if strings[0] != 'sssis' or len(strings) != 1 + count * 4 or integer_count != padded or (table != 28 + padded * 2):
        raise ValueError('unexpected sssis story table')
    integers = struct.unpack_from('<%dH' % padded, raw, 28)
    if count % 2 and integers[-1] != 65535:
        raise ValueError('unexpected story integer alignment padding')
    rows = [[strings[1 + i], strings[1 + count + i], strings[1 + count * 2 + i], integers[i], strings[1 + count * 3 + i]] for i in range(count)]
    if len({r[0] for r in rows}) != count or any((not ID.fullmatch(r[0]) for r in rows)):
        raise ValueError('invalid or duplicate registered script ID')
    for sid, title, chapter, route, display in rows:
        if route not in {0, *ROUTES} or (route and ROUTES[route] not in title):
            raise ValueError('unexpected registered route: ' + sid)
    return rows

def extract(src, out, audit=None):
    static, raw_static = ({}, {})
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entries = members(data)
        if len(entries) != 1:
            raise ValueError('expected one BIN_ member: ' + path.name)
        raw_static[path.name] = unpack(data, entries[0])
        static[path.name] = bin_strings(raw_static[path.name])

    def ids(name):
        return {s for s in static[name] if ID.fullmatch(s)}
    stories = story_rows(raw_static['static~script.bin.nx.jaJP.bea'])
    registered = {r[0] for r in stories}
    for name in ('static~script.bin.nx.enUS.bea', 'static~storylist.bin.nx.bea', 'static~openinfo.bin.nx.bea', 'static~flagsys.bin.nx.bea'):
        if ids(name) != registered:
            raise ValueError('story registration differs: ' + name)
    for name in ('static~chapter.bin.nx.bea', 'static~ending.bin.nx.bea', 'static~select.bin.nx.bea', 'static~ev.bin.nx.bea'):
        if not ids(name) <= registered:
            raise ValueError('story reference outside registration: ' + name)

    def string_rows(name, schema):
        strings = static[name]
        count = struct.unpack_from('<H', raw_static[name], 6)[0]
        columns = schema.count('s')
        if strings[0] != schema or len(strings) != 1 + count * columns:
            raise ValueError('unexpected table schema: ' + name)
        return [[strings[1 + i + j * count] for j in range(columns)] for i in range(count)]
    roots = {row[0] for row in string_rows('static~chapter.bin.nx.bea', 'si')}
    listed = collections.Counter((s for row in string_rows('static~storylist.bin.nx.bea', 's' * 17) for s in row if s))
    if set(listed) != registered or any((n != 1 for n in listed.values())):
        raise ValueError('playable story list does not register each script exactly once')
    open_rows = string_rows('static~openinfo.bin.nx.bea', 's' * 7 + 'i')
    edges = {row[0]: [target for target in row[1:] if target] for row in open_rows}
    if len(edges) != len(open_rows) or any((target not in registered for row in edges.values() for target in row)):
        raise ValueError('invalid chapter unlock target')
    reachable, pending = (set(roots), list(roots))
    while pending:
        for target in edges[pending.pop()]:
            if target not in reachable:
                reachable.add(target)
                pending.append(target)
    if reachable != registered:
        raise ValueError('registered story is unreachable from this edition chapter entries')
    loc = static['static~localize.bin.nx.bea']
    stride = loc.index('名字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language stride mismatch')
    name_map = {}
    for key, macro, prompt in zip(('NAMEENTRY_LASTNAME', 'NAMEENTRY_FIRSTNAME'), ('#NAME[1]', '#NAME[2]'), ('名字を入力してください', '名前を入力してください')):
        default = loc[loc.index(key) + stride]
        if not default or default != loc[loc.index(prompt) + 2]:
            raise ValueError('default protagonist name mismatch')
        name_map[macro] = default
    replacements = collections.Counter()

    def expand(text):
        replacements['layout_newlines'] += text.count('\n')
        text = text.replace('\n', '')
        for macro, value in name_map.items():
            replacements[macro] += text.count(macro)
            text = text.replace(macro, value)
        if re.search('#NAME\\[|\\[\\d+\\]|\\\\[nr]', text) or any((ord(c) < 32 for c in text)):
            raise ValueError('unresolved macro or control character: ' + text)
        return text
    data = (src / 'Archive/script.nx.bea').read_bytes()
    entries = members(data)
    selected, japanese, english = ([], set(), set())
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script path: ' + entry[0])
        sid = match[2]
        (japanese if match[1] == 'ja' else english).add(sid)
        if match[1] == 'ja':
            selected.append((sid, entry))
    if japanese != registered:
        raise ValueError('Japanese members differ from this edition registration')
    gift_ids = ids('static~gift.bin.nx.bea')
    if gift_ids & (registered | japanese | english):
        raise ValueError('gift residual now references a present story; review its scope')
    lines, sources, per_script = ([], [], [])
    totals, opcodes, names = (collections.Counter(), collections.Counter(), collections.Counter())
    route_by_id = {r[0]: r[3] for r in stories}
    for sid, entry in selected:
        raw = unpack(data, entry)
        strings, commands, labels = scb(raw)

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        visible_names = {S(a[0]) for _, op, a in commands if op == 11 and len(a) == 1}
        route = route_by_id[sid]
        expected = {ROUTES[route]} if route else set(ROUTES.values())
        if not visible_names & expected:
            raise ValueError('registered story has no matching route name: ' + sid)
        current_name, pending = (None, None)
        used, start = (set(), len(lines))

        def emit(kind, text, text_off, click=None):
            if not text.strip():
                raise ValueError('whitespace-only displayed text: ' + sid)
            lines.append(text)
            sources.append({'line': len(lines), 'script': sid, 'kind': kind, 'text_offset': text_off, 'click_offset': click})
        for i, (off, op, a) in enumerate(commands):
            opcodes[str(op)] += 1
            if op == 11:
                if len(a) != 1 or pending is not None:
                    raise ValueError('unconsumed text before name: ' + sid)
                current_name = S(a[0])
                names[current_name] += 1
                used.add(a[0])
                totals['name_commands'] += 1
            elif op == 12:
                if len(a) != 1 or current_name is None or pending is not None or (not i) or (commands[i - 1][1] != 11):
                    raise ValueError('invalid name/text/click pairing: ' + sid)
                body = S(a[0])
                pending = (off, body)
                used.add(a[0])
                totals['text_commands'] += 1
                totals['text' if body else 'empty_text'] += 1
                if body:
                    totals['named_text'] += bool(current_name)
            elif op == 17:
                if a:
                    raise ValueError('invalid wait command: ' + sid)
                totals['clicks'] += 1
                if pending is not None:
                    text_off, body = pending
                    totals['text_clicks'] += 1
                    if body:
                        emit('text', expand(current_name) + expand(body), text_off, off)
                    elif current_name:
                        totals['name_only_empty_body'] += 1
                else:
                    totals['no_text_clicks'] += 1
                current_name, pending = (None, None)
            elif op == 19:
                if len(a) != 24 or pending is not None:
                    raise ValueError('invalid choice table: ' + sid)
                totals['choice_commands'] += 1
                for j in range(0, 24, 3):
                    text = S(a[j])
                    used.add(a[j])
                    if text:
                        emit('option', expand(text), off)
                        totals['options'] += 1
                    target = S(a[j + 1])
                    if target and target not in labels:
                        raise ValueError('choice target is not a local label: ' + sid)
            elif op == 18:
                if len(a) != 1 or S(a[0]) not in labels:
                    raise ValueError('jump target is not a local label: ' + sid)
                totals['local_jumps'] += 1
        if pending is not None:
            if pending[1] or current_name:
                raise ValueError('unconsumed nonempty text at script end: ' + sid)
            totals['empty_tail_records'] += 1
        outside = [t for j, t in enumerate(strings) if JP.search(t) and j not in used]
        if outside:
            raise ValueError('Japanese strings outside display fields: %s / %r' % (sid, outside[:3]))
        totals['scripts'] += 1
        per_script.append({'id': sid, 'route': route, 'first_line': start + 1, 'rows': len(lines) - start, 'sha256': hashlib.sha256(raw).hexdigest()})
    if len(lines) != totals['text'] + totals['options']:
        raise ValueError('text/option row counts do not close')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'ja': len(japanese), 'en': len(english), 'registered': len(registered), 'extra_en': sorted(english - registered), 'chapter_roots': len(roots), 'reachable_scripts': len(reachable), 'storylist_occurrences': sum(listed.values()), 'absent_gift_ids': len(gift_ids), 'names': name_map, 'counts': dict(totals), 'replacements': dict(replacements), 'opcodes': dict(opcodes), 'route_counts': dict(collections.Counter((r[3] for r in stories)))}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        for file, value in [('summary.json', summary), ('scripts.json', per_script), ('names.json', names)]:
            (audit / file).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        with (audit / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
            for row in sources:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('romfs', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--audit', type=Path, help='temporary summary and source mappings')
    args = parser.parse_args()
    extract(args.romfs, args.out, args.audit)
if __name__ == '__main__':
    main()
