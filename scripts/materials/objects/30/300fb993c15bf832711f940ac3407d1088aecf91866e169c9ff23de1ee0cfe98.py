# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract the registered Japanese stories of Ayakashi Romance Reborn 1.0.2.

Use the output directory of ayakoi_unpack.py. Foreign legacy stories and
tables are excluded by actual registration, menu calls and exact name tags.
"""
import argparse, collections, hashlib, json, re, struct
from pathlib import Path
import lz4.block
from _lib.bezel_voltage import bin_strings, members, scb, unpack
from _lib.lua52 import decode, parse, walk
ID = re.compile('\\d{8}_\\d{4}')
JP = re.compile('[ぁ-ヿ一-鿿]')
ROUTES = {1: '煌牙', 2: '空耶', 3: '銀之丞', 4: '葵', 5: '結楽', 6: '藤一郎', 7: '穏月', 8: '紅狼', 9: '桜時', 10: '楽久'}
CURRENT_SUPPORT = {'元貴', '八雲', '凪千', '鏡之助', '秋泰', 'タマ', '正信'}
FOREIGN = {'鴻上大和', '佐伯孝正', '柴咲漣', '柴崎漣', '円山崇生', '梶間勇太', '藍川久仁彦'}
FOREIGN_ALIASES = {'勇太の声': '梶間勇太', '番組の勇太': '梶間勇太'}
ARITY = {1: 1, 5: 2, 6: 14, 8: 1, 9: 2, 10: 0, 14: 0, 15: 1, 17: 0, 18: 0, 19: 2, 20: 0, 21: 0, 22: 1, 23: 0, 24: 1, 25: 2, 26: 0, 27: 5, 28: 0, 29: 0, 30: 0, 31: 0, 32: 0, 34: 0, 35: 0, 36: 1, 37: 1, 38: 0, 39: 0}

def table(raw):
    strings = bin_strings(raw)
    signature = strings[0]
    count = struct.unpack_from('<H', raw, 6)[0]
    integers = struct.unpack_from('<I', raw, 8)[0]
    ns, ni = (signature.count('s'), signature.count('i'))
    padded = count * ni + count * ni % 2
    if set(signature) - {'s', 'i'} or len(strings) != 1 + count * ns or integers != padded or (struct.unpack_from('<I', raw, 20)[0] != 28 + padded * 2):
        raise ValueError('unexpected column-stored BIN_ layout')
    values = struct.unpack_from('<%dH' % padded, raw, 28)
    if padded != count * ni and values[-1] != 65535:
        raise ValueError('invalid integer padding')
    return (signature, [[strings[1 + col * count + i] for col in range(ns)] + [values[col * count + i] for col in range(ni)] for i in range(count)])

def native_defaults(nso):
    if nso[:4] != b'NSO0':
        raise ValueError('invalid native NSO')
    flags = struct.unpack_from('<I', nso, 12)[0]
    image = bytearray()
    for i, header in enumerate((16, 32, 48)):
        off, mem, size = struct.unpack_from('<III', nso, header)
        stored = struct.unpack_from('<I', nso, 96 + i * 4)[0] if flags & 1 << i else size
        raw = nso[off:off + stored]
        if flags & 1 << i:
            raw = lz4.block.decompress(raw, uncompressed_size=size)
        if len(raw) != size or len(image) > mem:
            raise ValueError('invalid NSO segment interval')
        image.extend(b'\x00' * (mem - len(image)))
        image.extend(raw)

    def address(pc):
        w, a = struct.unpack_from('<II', image, pc)
        if w & 2667577375 != 2415919105 or a & 4290774015 != 2432696353:
            raise ValueError('native default initializer changed')
        imm = (w >> 5 & 524287) << 2 | w >> 29 & 3
        if imm & 1 << 20:
            imm -= 1 << 21
        return (pc & ~4095) + (imm << 12) + (a >> 10 & 4095)
    if struct.unpack_from('<I', image, 34768)[0] != 2432795232 or struct.unpack_from('<I', image, 34776)[0] != 2432770656:
        raise ValueError('native Japanese name-field destinations changed')
    defaults = {}
    for macro, pc in (('#NAME[1]', 34780), ('#NAME[2]', 34760)):
        start = address(pc)
        defaults[macro] = image[start:image.index(0, start)].decode('utf-8')
    if defaults != {'#NAME[1]': '早乙女', '#NAME[2]': '双葉'}:
        raise ValueError('unknown native default protagonist')
    return defaults

def extract(work, output, audit=None):
    manifest = json.loads((work / 'romfs_manifest.json').read_text(encoding='utf-8'))
    if manifest['title_id'] != '0100EED013184000' or manifest['cnmt_version'] != 131072 or manifest['validation'] != 'PASS':
        raise ValueError('wrong or unverified edition')
    src = work / 'romfs'
    selected = {r['name']: r for r in manifest['selected']}

    def dependency(name):
        raw = (src / name).read_bytes()
        rec = selected[name]
        if len(raw) != rec['bytes'] or hashlib.sha256(raw).hexdigest() != rec['sha256']:
            raise ValueError('dependency differs from validated RomFS: ' + name)
        return raw
    if 'VoltageAyakoi' not in dependency('assetsDirectoryPath').decode('utf-8-sig'):
        raise ValueError('foreign project')
    if 'BezelEngineInitializer' not in dependency('boot.lua').decode('utf-8-sig'):
        raise ValueError('unexpected bootstrap')
    native = (work / 'exefs/main').read_bytes()
    record, = [r for r in manifest['exefs'] if r['name'] == 'main']
    if hashlib.sha256(native).hexdigest() != record['sha256']:
        raise ValueError('native executable changed')
    defaults = native_defaults(native)
    static = {}
    for name in selected:
        if name.startswith('Archive/static~'):
            raw = dependency(name)
            entry, = members(raw)
            static[Path(name).name] = unpack(raw, entry)
    sig, records = table(static['static~script.bin.nx.bea'])
    if sig != 'sssssisi' or len(records) != 355:
        raise ValueError('changed story schema')
    rows = {r[0]: {'title': r[1], 'chapter': r[2], 'english_title': r[3], 'english_chapter': r[4], 'display': r[5], 'role': r[6], 'group': r[7]} for r in records}
    registered = set(rows)
    if len(registered) != 355 or any((not ID.fullmatch(sid) or r['role'] not in {0, *ROUTES} or r['group'] not in {0, 1, 2} for sid, r in rows.items())):
        raise ValueError('invalid story registration')
    static_ids = {}
    for name, raw in static.items():
        ids = {s for s in bin_strings(raw) if ID.fullmatch(s)}
        static_ids[name] = ids
        if not ids <= registered:
            raise ValueError('unregistered Ayakoi reference: ' + name)
    for name in ('script', 'openinfo', 'storylist', 'flagsys'):
        if static_ids['static~' + name + '.bin.nx.bea'] != registered:
            raise ValueError('story/open/flag coverage differs: ' + name)
    for name in ('chapter', 'ending', 'ev'):
        if len(static_ids['static~' + name + '.bin.nx.bea']) != 43:
            raise ValueError('changed chapter/ending/event inventory')
    lua_raw = dependency('Archive/lua.nx.bea')
    lua = {}
    for entry in members(lua_raw):
        raw = unpack(lua_raw, entry)
        if raw[:4] != b'BZLA':
            raise ValueError('unexpected Lua member')
        lua[entry[0]] = parse(raw[20:])
    p = lua['lua/charasel.lua']

    def key(pc):
        op, a, b, c, bx = decode(p['code'][pc])
        if op not in {'GETTABLE', 'SELF'} or c < 256:
            raise ValueError('menu bytecode changed')
        return p['consts'][c - 256]
    if key(105) != 'GetAdvChapterGroup' or key(110) != 'Dawn' or [key(pc) for pc in range(114, 119)] != ['Koga', 'Kuya', 'Ginnojo', 'Aoi', 'Yura'] or ([key(pc) for pc in range(123, 128)] != ['Toichiro', 'Shizuki', 'Kuro', 'Oji', 'Gaku']):
        raise ValueError('edition chapter/character menu differs')
    if not any(('SetStartScript' in q['consts'] for _, q in walk(lua['lua/storyselect.lua']))):
        raise ValueError('missing registered-story playback entry')
    if not any(('10000000_0100' in q['consts'] for _, q in walk(lua['lua/title.lua']))):
        raise ValueError('missing common prologue entry')
    raw = dependency('Archive/script.nx.bea')
    entries = members(raw)
    ja, en = ({}, {})
    foreign = collections.Counter()
    for entry in entries:
        match = re.fullmatch('script/(ja|en)/(\\d{8}_\\d{4}|\\d{9})\\.scb', entry[0])
        if not match:
            raise ValueError('unexpected script member: ' + entry[0])
        sid = match[2]
        strings, commands, labels = scb(unpack(raw, entry))
        if match[1] == 'en':
            en[sid] = entry
        else:
            ja[sid] = (entry, strings, commands, labels)
            if sid not in registered:
                names = {strings[a[0]] for _, op, a in commands if op == 11 and len(a) == 1}
                if not re.fullmatch('\\d{9}', sid) or not names & (FOREIGN | set(FOREIGN_ALIASES)):
                    raise ValueError('unexplained unregistered Japanese script: ' + sid)
                foreign.update(names & FOREIGN)
                foreign.update((FOREIGN_ALIASES[n] for n in names & set(FOREIGN_ALIASES)))
    if len(ja) != 766 or len(en) != 355 or set(en) != registered or (set(ja) & registered != registered):
        raise ValueError('foreign or missing story inventory changed')
    counts = collections.Counter()
    audio_ids = {Path(n).name.split('.')[0].removesuffix('_strm') for n, _, _ in manifest['files'] if n.startswith('stream/')}
    replacements = collections.Counter()
    categories = collections.defaultdict(collections.Counter)
    route_counts = collections.Counter()
    evidence = collections.Counter()
    lines, sources, per_script = ([], [], [])

    def expand(value):
        for macro, name in defaults.items():
            replacements[macro] += value.count(macro)
            value = value.replace(macro, name)
        if '#NAME' in value or any((ord(ch) < 32 or 57344 <= ord(ch) <= 63743 or ord(ch) == 65533 for ch in value)):
            raise ValueError('unresolved macro or character: ' + value)
        return value
    for sid in sorted(registered):
        entry, strings, commands, labels = ja[sid]
        info = rows[sid]
        names = {strings[a[0]] for _, op, a in commands if op == 8}
        if names & FOREIGN:
            raise ValueError('foreign name in registered story: ' + sid)
        if info['role']:
            hero = ROUTES[info['role']]
            if hero in names:
                evidence['exact_name'] += 1
            elif any((hero in n.split('・') for n in names)):
                evidence['compound_name'] += 1
            elif any((hero in strings[a[0]] for _, op, a in commands if op == 9)):
                evidence['narrative_reference'] += 1
            elif names & (set(ROUTES.values()) | CURRENT_SUPPORT):
                evidence['registered_route_scene'] += 1
            else:
                raise ValueError('registered route and protagonist disagree: ' + sid)
        elif not names & (set(ROUTES.values()) | CURRENT_SUPPORT):
            raise ValueError('common story has no current-game characters: ' + sid)
        route_counts[ROUTES.get(info['role'], '共通')] += 1
        cat = categories[info['title']]
        cat['scripts'] += 1
        pending, name = (None, None)
        used = set()
        first = len(lines) + 1

        def S(index):
            if index >= len(strings):
                raise ValueError('invalid string index: ' + sid)
            return strings[index]
        for i, (off, op, args) in enumerate(commands):
            if op not in ARITY or len(args) != ARITY[op]:
                raise ValueError('changed opcode/arity: ' + sid + '/' + hex(op))
            counts['commands'] += 1
            if op == 8:
                if pending is not None or name is not None:
                    raise ValueError('unconsumed message before name: ' + sid)
                name = S(args[0])
                used.add(args[0])
                counts['name_records'] += 1
            elif op == 9:
                if pending is not None or name is None or (not i) or (commands[i - 1][1] != 8):
                    raise ValueError('invalid name/text pairing: ' + sid)
                body = S(args[0])
                voice = S(args[1])
                if voice and voice not in audio_ids:
                    raise ValueError('unknown second text operand: ' + sid)
                used.update(args)
                counts['voice_references'] += bool(voice)
                counts['text_records'] += 1
                pending = (off, body)
            elif op == 14:
                counts['wait_records'] += 1
                if pending is None:
                    if name is not None:
                        raise ValueError('unpaired name at wait: ' + sid)
                    counts['waits_without_text'] += 1
                else:
                    text_off, body = pending
                    if body.strip():
                        speaker, value = (expand(name), expand(body))
                        line = value if speaker and any((value.startswith(speaker + q) for q in ('「', '『', '（', '('))) else speaker + value
                        lines.append(line)
                        sources.append({'line': len(lines), 'script': sid, 'kind': 'message', 'name': speaker, 'text_offset': text_off, 'wait_offset': off})
                        counts['body_lines'] += 1
                        counts['named_body_lines'] += bool(speaker)
                        cat['rows'] += 1
                    else:
                        if name:
                            raise ValueError('named empty body: ' + sid)
                        counts['empty_text_records'] += 1
                    name, pending = (None, None)
            elif op == 15:
                if S(args[0]) not in labels:
                    raise ValueError('missing local scene label: ' + sid)
                counts['local_labels'] += 1
            elif op in (1, 5, 22, 24, 36, 37):
                for index in args:
                    if JP.search(S(index)):
                        raise ValueError('independent narrative effect operand: ' + sid)
            elif op == 6:
                for j in (0, 1, 7, 8):
                    if JP.search(S(args[j])):
                        raise ValueError('unclassified Japanese sprite operand: ' + sid)
            elif op == 27:
                if JP.search(S(args[1])):
                    raise ValueError('unclassified Japanese effect operand: ' + sid)
        if pending is not None or name is not None:
            raise ValueError('unconsumed final message: ' + sid)
        outside = [(j, s) for j, s in enumerate(strings) if j not in used and JP.search(s)]
        if outside:
            raise ValueError('unclassified Japanese pool strings: ' + sid + repr(outside[:3]))
        per_script.append({'id': sid, **info, 'first_line': first, 'rows': len(lines) - first + 1})
    if counts['text_records'] != counts['body_lines'] + counts['empty_text_records'] or len(lines) != counts['body_lines']:
        raise ValueError('source/output accounting mismatch')
    if counts['text_records'] != 51327 or counts['wait_records'] != 51337:
        raise ValueError('changed message/wait profile')
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('w', encoding='utf-8-sig', newline='\n') as out:
        out.write('\n'.join(lines) + '\n')
    gift_ids = {s for s in bin_strings(static['static~gift.bin.nx.bea']) if re.fullmatch('\\d{9}', s)}
    summary = {'title': '[NS-JP]あやかし恋廻り 暁の章・暮の章', 'version': '1.0.2', 'title_id': manifest['title_id'], 'members': len(entries), 'ja_members': len(ja), 'en_members': len(en), 'selected_scripts': len(registered), 'foreign_scripts': len(set(ja) - registered), 'foreign_names': dict(foreign), 'foreign_gift_ids': len(gift_ids), 'gift_ids_in_current_registration': len(gift_ids & registered), 'routes': dict(route_counts), 'categories': {k: dict(v) for k, v in categories.items()}, 'character_evidence': dict(evidence), 'defaults': defaults, 'replacements': dict(replacements), 'counts': dict(counts), 'options': 0, 'multi_segment_pages': 0, 'rows': len(lines), 'bytes': output.stat().st_size, 'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(), 'unclassified_japanese': 0, 'unresolved': 0, 'validation': 'PASS'}
    if audit:
        audit.mkdir(parents=True, exist_ok=True)
        (audit / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
        (audit / 'scripts.json').write_text(json.dumps(per_script, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
        with (audit / 'sources.jsonl').open('w', encoding='utf-8', newline='\n') as out:
            for row in sources:
                out.write(json.dumps(row, ensure_ascii=False) + '\n')
    return summary
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path, help='ayakoi_unpack.py output directory')
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit', type=Path, help='Temporary source mapping and summary')
    args = parser.parse_args()
    print(json.dumps(extract(args.work, args.output, args.audit), ensure_ascii=False, indent=2))
