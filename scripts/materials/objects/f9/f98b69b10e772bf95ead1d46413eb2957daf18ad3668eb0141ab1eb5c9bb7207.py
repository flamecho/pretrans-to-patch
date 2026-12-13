# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Script text for ペット探偵Y's, RealLive 10002.

Numeric window configuration controls page/name layout. A/B/G reuse the
previously confirmed name defaults. Mini-game tables feed strout in scripts
50..52: #R calls clearing pause, #D calls br/par, digits select expressions,
#W delays, and #T animates cards. Table names come from script SetName(25).
"""
from pathlib import Path
import argparse, collections, hashlib, json, re, struct
from rl_decomp import read_toc, scenario, decompress
from rl_parse import Parser
from _lib.peta_ai import expression, calculate, sequences
TITLE = "[PC-JP]ペット探偵Y's"
NAMES = {'A': '二葉', 'B': '裕香', 'G': 'ゴキブリ'}
PAGE_END = {(0, 3, op, 0) for op in (17, 151, 152, 161, 162, 210)}
DEBUG = {'（コマンドエラー）', '（裏返しコマンドが多すぎ）'}
TABLE_SCENES = {53: 50, 54: 51, 55: 52}

def unquote(data):
    out = bytearray()
    i = 0
    quoted = False
    while i < len(data):
        c = data[i]
        if c == 34:
            quoted = not quoted
            i += 1
            continue
        if quoted and c == 92 and (i + 1 < len(data)) and (data[i + 1] == 34):
            out.append(34)
            i += 2
            continue
        n = 2 if 129 <= c <= 159 or 224 <= c <= 239 else 1
        out.extend(data[i:i + n])
        i += n
    return out.decode('cp932', errors='strict')

def expand(text):
    for slot, name in NAMES.items():
        text = text.replace('＊' + chr(ord('Ａ') + ord(slot) - ord('A')), name)
    assert not re.search('[＊％][Ａ-Ｚ]+|###PRINT', text), text
    return text

def parse_source(data):
    toc = read_toc(data)
    end = 80000
    for offset, length in sorted(toc.values()):
        assert offset == end, (offset, end)
        end = offset + length
    assert end == len(data)
    scenes = {}
    for sn, (offset, length) in sorted(toc.items()):
        header, ver, comp, dlen, clen, raw = scenario(data, offset, length)
        assert ver == 10002 and comp + clen == length, (sn, ver)
        code = decompress(raw[comp:comp + clen], dlen)
        assert len(code) == dlen
        p = Parser(code)
        records = []
        while not p.eof():
            start = p.p
            kind, value = p.read_element()
            assert start < p.p <= len(code), (sn, start, p.p)
            records.append((start, p.p, kind, value, code[start:p.p] if kind.startswith('goto') else b''))
        scenes[sn] = records
    return scenes

def duplicate_choices(records):
    """Only fold branch copies assigning the same result then joining a goto."""
    duplicates = {}
    previous = None
    for i, (at, end, kind, value, raw) in enumerate(records):
        if kind != 'select':
            continue
        if previous is not None:
            first = records[previous]
            middle = records[previous + 1:i]
            if tuple(value[:4]) == tuple(first[3][:4]) and [unquote(o) for o in value[4]['opts']] == [unquote(o) for o in first[3][4]['opts']] and (len(middle) == 6) and ([r[2] for r in middle] == ['expr', 'meta', 'goto', 'meta', 'meta', 'entry']):
                following = [r for r in records[i + 1:i + 64] if r[2] != 'meta']
                target = struct.unpack_from('<I', middle[2][4], 8)[0]
                if following and following[0][2] == 'expr' and (following[0][3] == middle[0][3]) and (len(following) > 1) and (following[1][0] == target):
                    duplicates[i] = first[0]
        previous = i
    return duplicates

def extract(scenes):
    lines = []
    origins = []
    stats = collections.Counter()
    classified = []
    pages = []

    def emit(text, sn, source, reason, **extra):
        if not text.strip():
            return
        text = expand(text)
        assert '\n' not in text and '\r' not in text and ('\uf8f3' not in text)
        lines.append(text)
        origins.append({'line': len(lines), 'scene': sn, 'source': source, 'reason': reason, **extra})
        stats[reason] += 1
    for sn, records in scenes.items():
        parts = []
        sources = []
        speaker = ''
        local_name = ''
        table_groups = []
        table = {}
        duplicate = duplicate_choices(records)
        stats['choice_branch_copies'] += len(duplicate)

        def flush(reason, at):
            nonlocal parts, sources, speaker
            if parts:
                body = ''.join(parts)
                emit(speaker + body, sn, sources, 'dialogue', end=at, end_reason=reason)
                pages.append({'scene': sn, 'source': list(sources), 'body': body, 'speaker': speaker, 'end': at})
            parts = []
            sources = []
            speaker = ''
        for i, (at, end, kind, value, raw) in enumerate(records):
            if kind == 'text':
                stats['text_records'] += 1
                text = unquote(value)
                if text.startswith('ＳｅｅｎＥｎｄ'):
                    flush('end_marker', at)
                    stats['end_markers'] += 1
                    continue
                if text in DEBUG:
                    flush('debug_boundary', at)
                    stats['debug_records'] += 1
                    classified.append({'scene': sn, 'at': at, 'use': 'debug'})
                    continue
                if text == '【％Ｚ】' and sn in (50, 51, 52):
                    assert not parts, (sn, at)
                    stats['dynamic_name_records'] += 1
                    classified.append({'scene': sn, 'at': at, 'use': 'table_name'})
                    continue
                if not parts:
                    name = re.match('^【([^】]*)】', text)
                    if name:
                        speaker = name[1]
                        text = text[name.end():]
                        stats['name_tags'] += 1
                parts.append(text)
                sources.append(at)
                stats['visible_text_records'] += 1
            elif kind == 'func':
                sig = tuple(value[:4])
                params = [p.lstrip(b',') for p in value[4].get('params', [])]
                if sig in PAGE_END:
                    flush(str(sig[2]), at)
                elif sig[:3] in ((1, 4, 1201), (1, 4, 1202)):
                    flush('menu_return', at)
                elif sig == (1, 4, 1311, 0) and sn in TABLE_SCENES:
                    assert len(params) == 2 and params[0] == b'$\xff\x19\x00\x00\x00'
                    if sn == 55 and table:
                        table_groups.append((local_name, table))
                        table = {}
                    local_name = unquote(params[1])
                    stats['table_name_assignments'] += 1
                elif sig == (1, 10, 0, 0) and len(params) >= 2 and params[1].startswith(b'"'):
                    text = unquote(params[1])
                    if sn not in TABLE_SCENES:
                        if any((ord(c) > 127 for c in text)):
                            stats['non_dialogue_string_constants'] += 1
                            classified.append({'scene': sn, 'at': at, 'use': 'title_or_layout'})
                        continue
                    assert params[0].startswith(b'$\x12[$\xff\xb0\x04\x00\x00'), (sn, at)
                    assert local_name, (sn, at)
                    assert set(re.findall('#(.)', text)) <= set('01234567DRWT'), (sn, at)
                    stats['table_templates'] += 1
                    if sn == 55:
                        slot = calculate(expression(params[0])[0][2], {}) - 1200
                        assert slot not in table, (sn, at, slot)
                        table[slot] = (at, text)
                        continue
                    for part, body in enumerate(text.split('#R')):
                        body = re.sub('#[01234567DWT]', '', body)
                        if body.strip():
                            emit(local_name + body, sn, [at], 'minigame_dialogue', part=part, speaker=local_name, driver=TABLE_SCENES[sn])
                            pages.append({'scene': sn, 'source': [at], 'part': part, 'body': body, 'speaker': local_name})
            elif kind == 'select':
                flush('select', at)
                stats['choice_commands'] += 1
                options = value[4]['opts']
                stats['source_options'] += len(options)
                if i in duplicate:
                    classified.append({'scene': sn, 'at': at, 'use': 'choice_branch_copy', 'original': duplicate[i]})
                    continue
                stats['choice_groups'] += 1
                for index, option in enumerate(options):
                    emit(unquote(option), sn, [at], 'option', index=index)
        flush('eof', records[-1][1])
        if sn == 55:
            table_groups.append((local_name, table))
            patterns, visited = sequences(scenes[52])
            stats['ai_sequence_variants'] = len(patterns)
            patterns = sorted(set(patterns) | {(i,) for i in (0, 1, 2, 3, 4, 36, 37, 38, 40, 41)})
            for actor, table in table_groups:
                used = set()
                for pattern in patterns:
                    assert all((slot in table for slot in pattern)), pattern
                    source = [table[slot][0] for slot in pattern]
                    raw_text = ''.join((table[slot][1] for slot in pattern))
                    assert '#R' not in raw_text
                    body = re.sub('#[01234567DWT]', '', raw_text)
                    emit(actor + body, sn, source, 'minigame_dialogue', speaker=actor, driver=52, slots=pattern)
                    pages.append({'scene': sn, 'source': source, 'body': body, 'speaker': actor, 'slots': pattern, 'raw_text': raw_text})
                    used.update(pattern)
                assert used == set(table), (actor, set(table) - used)
    assert stats['text_records'] == stats['visible_text_records'] + stats['end_markers'] + stats['debug_records'] + stats['dynamic_name_records']
    assert len(lines) == stats['dialogue'] + stats['minigame_dialogue'] + stats['option']
    return (lines, origins, stats, classified, pages)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seen', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True, help='Numeric window layout only')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    cfg = args.config.read_bytes()
    assert re.search(b'^#WINDOW\\.000\\.R_COMMAND_MOD=0\\s*$', cfg, re.M)
    assert re.search(b'^#WINDOW\\.000\\.NAME_MOD=1\\s*$', cfg, re.M)
    source = args.seen.read_bytes()
    scenes = parse_source(source)
    lines, origins, stats, classified, pages = extract(scenes)
    args.work.mkdir(parents=True, exist_ok=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    summary = {'title': TITLE, 'source': str(args.seen), 'source_sha256': hashlib.sha256(source).hexdigest(), 'source_bytes': len(source), 'scenarios': len(scenes), 'elements': sum(map(len, scenes.values())), 'code_bytes': sum((rs[-1][1] for rs in scenes.values())), 'lines': len(lines), 'chars': sum(map(len, lines)), 'bytes': args.out.stat().st_size, 'sha256': hashlib.sha256(args.out.read_bytes()).hexdigest(), 'stats': dict(stats), 'names': NAMES, 'unresolved': 0}
    for filename, value in [('extraction.json', summary), ('line_origins.json', origins), ('classified.json', classified), ('page_sources.json', pages)]:
        with (args.work / filename).open('w', encoding='utf-8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2 if filename == 'extraction.json' else None)
            f.write('\n')
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
