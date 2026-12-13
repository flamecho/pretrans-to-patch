# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""偽りの君とスキャンダル（Switch）：按本版日文开放表提取正文、选项和可见名札。

The SCNE pool also contains unrelated titles and unregistered Scandal episodes.
Intersect the story registration, Japanese availability and actual ja members.
Keep source typography; expand only the confirmed protagonist name macros.
"""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path
from _lib.bezel_voltage import bin_strings, members, scb, unpack
JP = re.compile('[ぁ-ヿ一-鿿]')
ID = re.compile('\\d{9}')

def extract(src, out, audit=None):
    static = {}
    for path in sorted((src / 'Archive').glob('static~*.bea')):
        data = path.read_bytes()
        entries = members(data)
        if len(entries) != 1:
            raise ValueError('expected one BIN_ member: ' + path.name)
        static[path.name] = bin_strings(unpack(data, entries[0]))

    def ids(name):
        return {s for s in static[name] if ID.fullmatch(s)}
    registered = ids('static~script.bin.nx.jaJP.bea')
    for name in ('static~script.bin.nx.enUS.bea', 'static~storylist.bin.nx.bea', 'static~openinfo.bin.nx.enUS.bea'):
        if ids(name) != registered:
            raise ValueError('story registration differs: ' + name)
    available = ids('static~openinfo.bin.nx.jaJP.bea')
    if not available or not available <= registered:
        raise ValueError('Japanese availability is outside story registration')
    if not registered <= ids('static~flagsys.bin.nx.bea'):
        raise ValueError('registered stories missing from flagsys')
    for name in ('static~chapter.bin.nx.jaJP.bea', 'static~ending.bin.nx.jaJP.bea', 'static~select.bin.nx.jaJP.bea', 'static~ev.bin.nx.bea'):
        if not ids(name) <= available:
            raise ValueError('Japanese story reference outside availability: ' + name)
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
    name_map['[99]'] = name_map['#NAME[1]']
    name_map['[0]'] = name_map['#NAME[2]']

    def expand(text):
        for macro, value in name_map.items():
            text = text.replace(macro, value)
        if re.search('#NAME\\[|\\[\\d+\\]', text) or any((ord(c) < 32 for c in text)):
            raise ValueError('unresolved macro or control character: ' + text)
        return text
    data = (src / 'Archive/script.nx.bea').read_bytes()
    entries = members(data)
    contained, english = (set(), set())
    selected = []
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script path: ' + entry[0])
        sid = match[2]
        (contained if match[1] == 'ja' else english).add(sid)
        if match[1] == 'ja' and sid in available:
            selected.append((sid, entry))
    if available != registered & contained:
        raise ValueError('Japanese availability and contained registration differ')
    lines, sources, per_script = ([], [], [])
    totals = collections.Counter()
    dialects = collections.Counter()
    for sid, entry in selected:
        raw = unpack(data, entry)
        strings, commands, labels = scb(raw)

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        votes = collections.Counter()
        for left, right in zip(commands, commands[1:]):
            if len(left[2]) == len(right[2]) == 1 and (left[1], right[1]) in {(11, 12), (12, 13)}:
                votes[left[1]] += 1
        if not votes:
            raise ValueError('unidentified SCB dialect: ' + sid)
        name_op = votes.most_common(1)[0][0]
        text_op, wait_op, jump_op, choice_op = (name_op + 1, name_op + 6, name_op + 7, name_op + 8)
        dialects[str(name_op)] += 1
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
            if op == name_op:
                if len(a) != 1 or pending is not None:
                    raise ValueError('unconsumed text before name: ' + sid)
                current_name = S(a[0])
                used.add(a[0])
                totals['name_commands'] += 1
            elif op == text_op:
                if len(a) != 1 or current_name is None or pending is not None or (not i) or (commands[i - 1][1] != name_op):
                    raise ValueError('invalid name/text/click pairing: ' + sid)
                body = S(a[0])
                pending = (off, body)
                used.add(a[0])
                totals['text_commands'] += 1
                totals['text' if body else 'empty_text'] += 1
                if body:
                    totals['named_text'] += bool(current_name)
            elif op == wait_op:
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
            elif op == choice_op:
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
            elif op == jump_op:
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
    summary = {'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'ja': len(contained), 'en': len(english), 'registered': len(registered), 'available_ja': len(available), 'unavailable_registered': sorted(registered - available), 'excluded_ja': len(contained - available), 'names': name_map, 'dialects': dict(dialects), 'counts': dict(totals)}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        (audit / 'scripts.json').write_text(json.dumps(per_script, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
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
