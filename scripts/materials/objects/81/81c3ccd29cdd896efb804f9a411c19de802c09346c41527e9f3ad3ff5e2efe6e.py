# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""誓いのキスは突然に（Switch）：按日文故事登记提取正文、选项及可见名札。

SCNE/ASST0 -> zstd -> indexed scb_. Confirm the title using the story registration, actual Japanese members
and route characters; language-shared tables also register an English prologue.
The default scope is the game's script/storylist/openinfo/flagsys registration.
Local jump labels are resolved within each scb_, never as external script IDs.
"""
import argparse
import collections
import hashlib
import json
import re
import struct
from pathlib import Path
from _lib.bezel_voltage import bin_strings, members, scb, unpack
CHIKAI = ('鴻上', '藍川', '柴咲', '佐伯', '円山', '梶間')
JP = re.compile('[ぁ-ヿ一-鿿]')

def classification(sid, names, bodies):
    if any((any((name.startswith(t) for t in CHIKAI)) for name in names)):
        return 'chikai'
    if sid == '240501101' and any(('梶間勇太' in body for body in bodies)):
        return 'chikai'
    raise ValueError('unresolved title membership: ' + sid)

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
        return {s for s in static[name] if re.fullmatch('\\d{9}', s)}
    registered = ids('static~script.bin.nx.jaJP.bea')
    story = static['static~script.bin.nx.jaJP.bea']
    raw_story = raw_static['static~script.bin.nx.jaJP.bea']
    records = struct.unpack_from('<H', raw_story, 6)[0]
    padded = records + records % 2
    if story[0] != 'sssis' or len(story) != 1 + records * 4 or struct.unpack_from('<I', raw_story, 8)[0] != padded or (struct.unpack_from('<I', raw_story, 20)[0] != 28 + padded * 2):
        raise ValueError('invalid sssis story columns')
    role_column = struct.unpack_from('<%dH' % padded, raw_story, 28)
    if records % 2 and role_column[-1] != 65535:
        raise ValueError('invalid story role alignment')
    role_names = {0: '', 1: '鴻上大和', 2: '佐伯孝正', 3: '柴咲漣', 4: '円山崇生', 5: '梶間勇太'}
    story_roles = {}
    for i, role in enumerate(role_column[:records]):
        sid, episode = (story[1 + i], story[1 + records + i])
        if role not in role_names or (role and (not episode.startswith(role_names[role] + ':'))):
            raise ValueError('unexpected registered route: ' + sid)
        if not role and (sid != '110000011' or episode != '本編プロローグ'):
            raise ValueError('unexpected common story: ' + sid)
        story_roles[sid] = role
    if len(story_roles) != records or set(story_roles) != registered:
        raise ValueError('invalid or duplicate story registration')
    shared = registered | {'210000011'}
    for name in ('static~script.bin.nx.enUS.bea', 'static~storylist.bin.nx.bea', 'static~openinfo.bin.nx.jaJP.bea', 'static~openinfo.bin.nx.enUS.bea', 'static~flagsys.bin.nx.bea'):
        if ids(name) != shared:
            raise ValueError('shared story registration differs: ' + name)
    for name in ('static~chapter.bin.nx.jaJP.bea', 'static~ending.bin.nx.jaJP.bea', 'static~select.bin.nx.bea', 'static~ev.bin.nx.bea'):
        if not ids(name) <= registered:
            raise ValueError('Japanese story reference outside registration: ' + name)
    loc = static['static~localize.bin.nx.bea']
    keys = ('NAMEENTRY_LASTNAME', 'NAMEENTRY_FIRSTNAME')
    name_map = {}
    stride = loc.index('名字を入力してください') - loc.index('NAMEENTRY_LASTNAME_ENTRY')
    if stride != loc.index('名前を入力してください') - loc.index('NAMEENTRY_FIRSTNAME_ENTRY'):
        raise ValueError('localization language stride mismatch')
    for key, macro, prompt in zip(keys, ('#NAME[1]', '#NAME[2]'), ('名字を入力してください', '名前を入力してください')):
        key_index = loc.index(key)
        default = loc[key_index + stride]
        if default != loc[loc.index(prompt) + 2]:
            raise ValueError('default name localization mismatch')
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
    english_ids = {m[1] for e in entries if (m := re.fullmatch('script/en/(\\d{9})\\.scb', e[0]))}
    if english_ids != shared:
        raise ValueError('English registration differs from contained scripts')
    lines, sources, per_script = ([], [], [])
    totals = collections.Counter()
    groups = collections.defaultdict(collections.Counter)
    contained = set()
    for entry in entries:
        path = entry[0]
        match = re.fullmatch('script/(ja|en)/(\\d{9})\\.scb', path)
        if not match:
            raise ValueError('unexpected script path: ' + path)
        if match[1] != 'ja':
            totals['skip_en'] += 1
            continue
        sid = match[2]
        contained.add(sid)
        raw = unpack(data, entry)
        strings, commands, labels = scb(raw)

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        names = [S(a[0]) for _, op, a in commands if op == 11 and len(a) == 1]
        bodies = [S(a[0]) for _, op, a in commands if op == 12 and len(a) == 1]
        title = classification(sid, names, bodies)
        scope = 'registered' if sid in registered else 'unregistered_chikai' if title == 'chikai' else 'other_title'
        groups[scope]['scripts'] += 1
        groups[scope]['text'] += sum((bool(t) for t in bodies))
        groups[scope]['options'] += sum((bool(S(v)) for _, op, a in commands if op == 19 for v in a[::3]))
        if sid not in registered:
            continue
        if title != 'chikai':
            raise ValueError('other title in Switch registration: ' + sid)
        route = role_names[story_roles[sid]]
        body_evidence = {'110301141': '漣くん', '110501131': '勇太', '240501101': '梶間勇太'}
        absent_route = sid in body_evidence and any((body_evidence[sid] in t for t in bodies))
        if route and route not in names and (not absent_route):
            raise ValueError('registered route differs from displayed characters: ' + sid)
        current_name = None
        pending = None
        used = set()
        start = len(lines)

        def emit(kind, text, text_off, click=None):
            lines.append(text)
            sources.append({'line': len(lines), 'script': sid, 'kind': kind, 'text_offset': text_off, 'click_offset': click})
        for i, (off, op, a) in enumerate(commands):
            if op == 11:
                if len(a) != 1 or pending is not None:
                    raise ValueError('unconsumed text before name: ' + sid)
                current_name = S(a[0])
                used.add(a[0])
                totals['name_commands'] += 1
            elif op == 12:
                if len(a) != 1 or current_name is None or pending is not None or (not i) or (commands[i - 1][1] != 11):
                    raise ValueError('invalid text/name/click pairing: ' + sid)
                body = S(a[0])
                pending = (off, body)
                used.add(a[0])
                totals['text_commands'] += 1
                totals['text' if body else 'empty_text'] += 1
                if body:
                    totals['named_text'] += bool(current_name)
            elif op == 17:
                if a:
                    raise ValueError('invalid click opcode')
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
                pending = None
                current_name = None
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
    if registered != contained:
        raise ValueError('Japanese registration differs from contained scripts')
    if len(lines) != totals['text'] + totals['options']:
        raise ValueError('text and option row counts do not close')
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'source_sha256': hashlib.sha256(data).hexdigest(), 'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'output_bytes': out.stat().st_size, 'rows': len(lines), 'members': len(entries), 'ja': len(contained), 'en': len(english_ids), 'english_only': sorted(english_ids - contained), 'story_roles': dict(collections.Counter(story_roles.values())), 'names': name_map, 'counts': dict(totals), 'scope': {k: dict(v) for k, v in groups.items()}}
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
