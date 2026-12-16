"""時計屋のピアニスト: script-only extraction of VF102 / LSB117 / TpWord105.

Requires pylivemaker and the adjacent livemaker_extract.py archive reader.
Only .lsb archive members are decompressed. Name text comes from script
NAMELABEL operands, with visibility controlled by the #名前 graphic events.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

from livemaker.lsb.lmscript import LMScript
import livemaker_extract as archive

STORY = ('0000001E.lsb', '00000023.lsb', '0000002A.lsb')
REVISION = 3


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')


def load_scripts(exe):
    arc = archive.load(str(exe))
    assert arc.ver == 102 and arc.count == 722
    scripts, hashes = {}, {}
    for name in arc.names:
        if not name.lower().endswith('.lsb'):
            continue
        data = arc.read(name)
        script = LMScript.from_lsb(data)
        assert script.version == 117
        assert script.to_lsb() == data, ('LSB roundtrip', name)
        scripts[name] = script
        hashes[name] = hashlib.sha256(data).hexdigest()
    assert len(scripts) == 96
    return arc, scripts, hashes


def layout_dimensions(arc):
    """Read geometry headers only; do not decode pixels or image captions."""
    from lxml import etree
    result = {}
    for mode, suffix in [('(標準)', ''), ('黒画面', '2'), ('サウンドノベル', '3')]:
        name = 'グラフィック\\5.コントロール\\メッセージボックス' + suffix + '.gal'
        i = arc.index[name]
        raw = arc.blob[arc.offsets[i]:arc.offsets[i + 1]]
        ct = arc.ctypes[i]
        assert ct in (0, 1)

        def header(length):
            return zlib.decompressobj().decompress(raw, length) if ct == 0 else raw[:length]

        first = header(12)
        if first[:8] == b'GaleX200':
            size = struct.unpack_from('<I', first, 8)[0]
            xml_header = zlib.decompress(header(12 + size)[12:])
            root = etree.fromstring(xml_header, parser=etree.XMLParser(encoding='shift-jis', recover=True))
            dimensions = tuple(int(root.get(k)) for k in ('Width', 'Height'))
        else:
            assert first[:7] == b'Gale106'
            dimensions = struct.unpack_from('<II', header(23), 15)
        result[mode] = dimensions
    assert result == {'(標準)': (795, 593), '黒画面': (800, 193), 'サウンドノベル': (700, 525)}
    return result


def script_names(scripts):
    bindings = defaultdict(set)
    for name in STORY:
        for command in scripts[name].commands:
            if command.type.name != 'TextIns':
                continue
            source = ''
            for glyph in command.args['Text'].body:
                if glyph.type.name != 'TWdOpeEvent':
                    continue
                parts = glyph.event.split('\r\n')
                event = parts[0].lstrip('\x01')
                if event in ('CREATECG', 'CHANGECG') and parts[1] == '#名前':
                    source = parts[2]
                elif event == 'DELETECG' and '#名前' in parts[1].split(','):
                    source = ''
                elif event == 'NAMELABEL' and len(parts) > 1 and source:
                    match = re.fullmatch(r'\d*名前（(.+)）', parts[1])
                    assert match, parts[1]
                    bindings[source].add(match[1])
    assert all(len(values) == 1 for values in bindings.values()), bindings
    return {source: next(iter(values)) for source, values in bindings.items()}


def trace(script, name):
    """Visit actual jump targets, both conditional branches, and source order.

    Shared commands are consumed once per effective message-box configuration.
    External calls are system callbacks; only the box-creation call changes
    the message configuration. Story sources never call another story file.
    """
    visited, order = set(), []

    def walk(index, mode):
        while index < len(script.commands):
            key = (index, mode)
            if key in visited:
                return
            visited.add(key)
            command = script.commands[index]
            kind = command.type.name
            if kind == 'TextIns':
                order.append((index, mode))
            elif kind == 'Call':
                target = command.args['Page']
                if target.Page == 'メッセージボックス作成.lsb':
                    mode = str(command.args['Params']).strip('"')
                elif target.Page == name:
                    # The only local call is the variable-cleanup subroutine.
                    assert int(target.Label) == 1
                else:
                    assert target.Page not in STORY
            elif kind == 'Jump':
                target, condition = command.args['Page'], str(command.args['Calc'])
                if target.Page != name:
                    return
                destination = int(target.Label)
                assert script.commands[destination].LineNo == destination
                if condition == '1':
                    index = destination
                    continue
                walk(destination, mode)
            elif kind == 'Exit' and str(command.args['Calc']) == '1':
                return
            index += 1

    walk(0, '(標準)')
    return order


def append_run(runs, speaker, text, glyph_index):
    if runs and runs[-1]['speaker'] == speaker:
        runs[-1]['text'] += text
        runs[-1]['end'] = glyph_index
    else:
        runs.append({'speaker': speaker, 'text': text, 'start': glyph_index, 'end': glyph_index})


def combine(segments):
    runs = []
    for segment in segments:
        for run in segment:
            append_run(runs, run['speaker'], run['text'], run['end'])
    return runs


def render(runs, mode):
    text = ''.join(run['speaker'] + run['text'] for run in runs)
    if mode == 'サウンドノベル':
        # This configuration prints literal name fields before dialogue.
        # Only the two script-confirmed name fields lose their wrappers.
        text = re.sub(r'【(ティアナ|カミル)】(?=「)', r'\1', text)
    return text


def parse_text(tp, mode, names, counters):
    assert tp.version == 105
    assert all(c.target in ('', '履歴用メッセージボックス') for c in tp.conditions)
    pages, segments, runs, physical_lines = [], [], [], ['']
    name_source, message_on = '', True
    page_start = 0

    def finish_segment():
        nonlocal runs
        if runs:
            segments.append(runs)
            runs = []

    def finish_page(index, reason):
        nonlocal segments, physical_lines, page_start
        finish_segment()
        if segments:
            pages.append({'segments': segments, 'start': page_start, 'end': index,
                          'reason': reason, 'physical_lines': physical_lines, 'mode': mode})
        else:
            counters['empty_pages'] += 1
        segments, physical_lines, page_start = [], [''], index + 1

    for index, glyph in enumerate(tp.body):
        kind = glyph.type.name
        counters['glyph_' + kind] += 1
        assert 0 <= glyph.condition < len(tp.conditions)
        if tp.conditions[glyph.condition].target == '履歴用メッセージボックス':
            assert kind in ('TWdImg', 'TWdOpeDiv')
            counters['history_only_glyphs'] += 1
            continue
        if kind == 'TWdChar':
            assert message_on, ('hidden story text', index)
            assert all(ord(ch) >= 32 and not 0xE000 <= ord(ch) <= 0xF8FF for ch in glyph.ch)
            speaker = names[name_source] if name_source else ''
            append_run(runs, speaker, glyph.ch, index)
            physical_lines[-1] += glyph.ch
            counters['source_characters'] += len(glyph.ch)
        elif kind == 'TWdOpeHistChar':
            # Native glyph is rendered in the history window only.
            counters['history_name_values'] += 1
        elif kind == 'TWdOpeReturn':
            assert glyph.break_type in (0, 1)
            if glyph.break_type == 0:
                physical_lines.append('')
                counters['layout_returns'] += 1
            else:
                counters['page_returns'] += 1
                finish_page(index, 'PAGE')
        elif kind == 'TWdOpeEvent':
            parts = glyph.event.split('\r\n')
            event = parts[0].lstrip('\x01')
            counters['event_' + event] += 1
            if event in ('CREATECG', 'CHANGECG') and parts[1] == '#名前':
                name_source = parts[2]
                assert name_source in names
            elif event == 'DELETECG' and '#名前' in parts[1].split(','):
                name_source = ''
            elif event == 'NAMELABEL' and len(parts) == 1:
                name_source = ''
            elif event == 'MESON':
                message_on = True
            elif event == 'MESOFF':
                message_on = False
            elif event == 'PAUSE':
                finish_segment()
            elif event == 'WAIT' and parts[2] == 'CLICK' and parts[1] == '0':
                finish_segment()
        else:
            raise ValueError(('Unhandled visible glyph', kind))
    if runs or segments:
        finish_page(len(tp.body), 'TextIns end')
    return pages


def run(exe, out, work):
    work.mkdir(parents=True, exist_ok=True)
    arc, scripts, hashes = load_scripts(exe)
    dimensions = layout_dimensions(arc)
    names = script_names(scripts)
    counters, rows, mapping, source_pages = Counter(), [], [], []
    orders, used = {}, set()
    for name in STORY:
        script = scripts[name]
        orders[name] = trace(script, name)
        modes = defaultdict(set)
        for index, mode in orders[name]:
            modes[index].add(mode)
        assert all(len(values) == 1 or not any(g.type.name == 'TWdChar'
                   for g in script.commands[index].args['Text'].body)
                   for index, values in modes.items()), modes
        for index, mode in orders[name]:
            if (name, index) in used:
                # Menu and voice-only blocks have no text or layout variant.
                assert not any(g.type.name == 'TWdChar' for g in script.commands[index].args['Text'].body)
                continue
            used.add((name, index))
            command = script.commands[index]
            assert str(command.args['Target']) == '"メッセージボックス"'
            assert str(command.args['Wait']) == '0' and str(command.args['StopEvent']) == '0'
            counters['TextIns'] += 1
            pages = parse_text(command.args['Text'], mode, names, counters)
            for page_index, page in enumerate(pages):
                segments = page['segments']
                segment_lines = []
                source_id = f'{name}:{command.LineNo}:{page_index}'
                for segment in segments:
                    row = {'source': source_id, 'kind': 'segment', 'text': render(segment, mode), 'runs': segment}
                    rows.append(row)
                    segment_lines.append(len(rows))
                merged = render(combine(segments), mode)
                if len(segments) > 1:
                    rows.append({'source': source_id, 'kind': 'merged', 'text': merged})
                    mapping.append({'source': source_id, 'segments': segment_lines,
                                    'merged': len(rows), 'merged_text': merged})
                source_pages.append({'source': source_id, **page, 'output': segment_lines,
                                     'raw_text': ''.join(run['text'] for seg in segments for run in seg)})
    # Coverage is constrained by full command parsing and the actual CFG.
    all_text = {(name, i) for name in STORY for i, c in enumerate(scripts[name].commands)
                if c.type.name == 'TextIns'}
    assert all_text == used, ('unconsumed TextIns', all_text - used)
    assert counters['source_characters'] == 30541
    assert sum(len(p['raw_text']) for p in source_pages) == 30541
    inline_names = Counter(tag for page in source_pages
                           for tag in re.findall(r'【[^】]+】', page['raw_text']))
    assert set(inline_names) <= {'【ティアナ】', '【カミル】'}
    text_out = ''.join(row['text'] + '\n' for row in rows)
    assert '\r' not in text_out and all(row['text'].strip() for row in rows)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text_out, encoding='utf-8-sig', newline='\n')
    with (work / 'rows.jsonl').open('w', encoding='utf-8', newline='\n') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    write_json(work / 'layout.json', {'pages': mapping})
    write_json(work / 'source_pages.json', source_pages)
    summary = {'revision': REVISION, 'source': str(exe), 'scripts': 96,
               'commands': sum(len(s.commands) for s in scripts.values()),
               'archive_members': arc.count, 'archive_version': arc.ver,
               'script_hashes': hashes, 'orders': orders, 'name_bindings': names,
               'counts': dict(counters), 'story_pages': len(source_pages),
               'segments': sum(len(p['segments']) for p in source_pages),
               'multi_pages': len(mapping), 'rows': len(rows),
               'output_sha256': hashlib.sha256(out.read_bytes()).hexdigest(),
               'box_dimensions': dimensions,
               'inline_name_fields': dict(inline_names),
               'excluded': {'system_prompt_characters': 120, 'system_prompt_pages': 4,
                            'outside_script_text_read': 0, 'geometry_headers_read': 3,
                            'story_choices': 0}}
    write_json(work / 'summary.json', summary)
    print(json.dumps({k: summary[k] for k in ('scripts', 'commands', 'story_pages', 'segments', 'multi_pages', 'rows')}, ensure_ascii=False))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    run(args.exe, args.out, args.work)
