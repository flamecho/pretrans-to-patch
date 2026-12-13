# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""スイートルームで悪戯なキス（Switch）：本包登记的日文正文、选项及可见名札。

The English pool also includes Star-Crossed Myth. The Japanese story table
registers optional chapters whose payloads are absent from this source.
Use the column-major sssiis table's add-on column to distinguish them.
Preserve typography, merge layout newlines and expand confirmed name macros.
"""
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
ROUTE_NAMES = {'英介', '蒼龍', '馬場', '桜汰', '貴志'}

def story_rows(raw):
    """Read the verified sssiis variant, rejecting other BIN_ schemas."""
    strings = bin_strings(raw)
    count = struct.unpack_from('<H', raw, 6)[0]
    table = struct.unpack_from('<I', raw, 20)[0]
    if strings[0] != 'sssiis' or len(strings) != 1 + count * 4 or struct.unpack_from('<I', raw, 8)[0] != count * 2 or (table != 28 + count * 4):
        raise ValueError('unexpected story registration layout')
    rows = []
    for i in range(count):
        rows.append([strings[1 + i], strings[1 + count + i], strings[1 + count * 2 + i], *struct.unpack_from('<H', raw, 28 + i * 2), *struct.unpack_from('<H', raw, 28 + (count + i) * 2), strings[1 + count * 3 + i]])
    if len({r[0] for r in rows}) != count or any((not ID.fullmatch(r[0]) for r in rows)):
        raise ValueError('invalid or duplicated registered script ID')
    return rows

def extract(src, out, audit=None):
    static = {}
    raw_static = {}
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
    base_ids = {r[0] for r in stories if r[4] == 0}
    addon_ids = registered - base_ids
    for name in ('static~storylist.bin.nx.bea', 'static~flagsys.bin.nx.bea'):
        if ids(name) != registered:
            raise ValueError('story registration differs: ' + name)
    if not registered <= ids('static~openinfo.bin.nx.bea'):
        raise ValueError('registered story is outside openinfo')
    for name in ('static~chapter.bin.nx.jaJP.bea', 'static~ending.bin.nx.jaJP.bea', 'static~ev.bin.nx.bea'):
        if not ids(name) <= base_ids:
            raise ValueError('base story reference outside base registration: ' + name)
    for name in ('static~chapter_addon.bin.nx.bea', 'static~ev_addon.bin.nx.bea'):
        if not ids(name) <= addon_ids:
            raise ValueError('add-on reference outside add-on registration: ' + name)
    if not ids('static~select.bin.nx.jaJP.bea') <= registered:
        raise ValueError('choice registration outside stories')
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
    contained, english = (set(), set())
    selected, excluded = ([], [])
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script path: ' + entry[0])
        sid = match[2]
        (contained if match[1] == 'ja' else english).add(sid)
        if match[1] == 'ja':
            (selected if sid in registered else excluded).append((sid, entry))
    if registered & contained != base_ids or addon_ids & (contained | english):
        raise ValueError('story add-on column and actual member coverage differ')
    for sid, entry in excluded:
        strings, commands, labels = scb(unpack(data, entry))
        if sid not in {'110000011', '110000021', '110000031', '110000041', '110000051'} or any((strings[a[0]] for _, op, a in commands if op in (11, 12))) or any((op == 19 for _, op, _ in commands)) or any((JP.search(s) for s in strings)):
            raise ValueError('unregistered Japanese narrative: ' + sid)
    lines, sources, per_script = ([], [], [])
    totals = collections.Counter()
    opcodes = collections.Counter()
    name_counts = collections.Counter()
    for sid, entry in selected:
        raw = unpack(data, entry)
        strings, commands, labels = scb(raw)

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        names = {S(a[0]) for _, op, a in commands if op == 11 and len(a) == 1}
        if not names & ROUTE_NAMES:
            raise ValueError('registered story has no confirmed route character: ' + sid)
        current_name = None
        pending = None
        used = set()
        start = len(lines)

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
                name_counts[current_name] += 1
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
                current_name = None
                pending = None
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
        per_script.append({'id': sid, 'first_line': start + 1, 'rows': len(lines) - start, 'sha256': hashlib.sha256(raw).hexdigest()})
    if len(lines) != totals['text'] + totals['options']:
        raise ValueError('text/option row counts do not close')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'ja': len(contained), 'en': len(english), 'registered': len(registered), 'included_ja': len(base_ids), 'absent_addon_scripts': len(addon_ids), 'empty_unregistered_ja': sorted(contained - registered), 'names': name_map, 'counts': dict(totals), 'replacements': dict(replacements), 'opcodes': dict(opcodes)}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (audit / 'scripts.json').write_text(json.dumps(per_script, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
        (audit / 'names.json').write_text(json.dumps(name_counts, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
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
