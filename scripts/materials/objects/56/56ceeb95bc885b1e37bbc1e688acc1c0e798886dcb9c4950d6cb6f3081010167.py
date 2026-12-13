# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract the verified PC English build of Melting pot (pylivemaker 1.2.1)."""
import argparse
import hashlib
import io
import json
from collections import Counter
from pathlib import Path, PureWindowsPath
import livemaker_extract as vf
from livemaker.lsb import LMScript
from livemaker.lsb.core import OpeFuncType, ParamType
SOURCE_SHA = '9f9f991e035b2fcfe2521fe7d9701afed554d0dec6e85fe4d013adfde9d54b22'
SCHEDULE = {'0000000D.lsb': (11, '33'), '00000014.lsb': (11, 17, 23, 29, '60', 35, 85, 41, 91, 98), '00000024.lsb': (11, 17, 23, 29, '66', 35, 41, 47, 91, 98), '00000034.lsb': (11, 17, 23, 29, 35, '66', 41, 87, 47)}
CHOICE_CALL = 'ノベルシステム\\選択メニュー\\■選択実行.lsb:0'
STAGE_EVENTS = {'', 'CHANGECG', 'CREATECG', 'DELETECG', 'MENUDISABLED', 'MENUENABLED', 'MESEND', 'MESOFF', 'MESON', 'PLAYMOVIE', 'PLAYSND', 'QUAKE', 'STOPMOVIE', 'STOPSND', 'WAIT', 'WAITPLAY'}

def write_text(path, text, encoding='utf-8'):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding=encoding, newline='\n') as handle:
        handle.write(text)

def choices(script):
    groups, pending = ({}, [])
    for cmd in script.commands:
        if cmd.Mute:
            continue
        kind = type(cmd).__name__
        if kind == 'Calc':
            literals = {}
            for entry in cmd.args['Calc'].entries:
                operands = entry.operands
                if entry.func is None and len(operands) == 1 and (operands[0].type == ParamType.Str):
                    literals[entry.name] = operands[0].value
                elif entry.func == OpeFuncType.AddArray:
                    array, value = operands
                    text = value.value if value.type == ParamType.Str else literals.get(value.value)
                    if array.value != '_tmp' or not isinstance(text, str):
                        raise ValueError(f'Unresolved choice at {cmd.LineNo}')
                    pending.append((cmd.LineNo, text))
        elif kind == 'Call' and str(cmd.args['Page']) == CHOICE_CALL:
            if not pending or not str(cmd.args['Params']).startswith('ArrayToString(_tmp) '):
                raise ValueError(f'Unresolved choice submission at {cmd.LineNo}')
            groups[cmd.LineNo], pending = (pending, [])
    if pending:
        raise ValueError('Unsubmitted options')
    return groups

def flatten(tokens):
    """Turn an internal display line break into an English word separator."""
    parts = []
    new_line = False
    for _, kind, value in tokens:
        if kind == 'line':
            new_line = True
        elif kind == 'char':
            if new_line and parts and (not (parts[-1].isspace() or value.isspace())):
                parts.append(' ')
            parts.append(value)
            new_line = False
    return ''.join(parts)

def text_pages(cmd, stats, source_chars):
    body = cmd.args['Text']
    if cmd.Mute or body.version != 102 or body.conditions or body.links:
        raise ValueError(f'Unexpected text visibility at {cmd.LineNo}')
    if str(cmd.args['Target']) != '"メッセージボックス"':
        raise ValueError('Unexpected text target')
    if any((decorator.ruby for decorator in body.decorators)):
        raise ValueError('Unexpected ruby annotation')
    page, tokens = (0, [])
    for index, glyph in enumerate(body.body):
        if glyph.condition is not None:
            raise ValueError('Unexpected glyph condition')
        kind = type(glyph).__name__
        if kind == 'TWdChar':
            if not glyph.ch or not all((ch.isprintable() or ch == '\u3000' for ch in glyph.ch)):
                raise ValueError(f'Invalid text glyph at {cmd.LineNo}:{index}')
            source_chars.update(glyph.ch)
            tokens.append((index, 'char', glyph.ch))
        elif kind == 'TWdOpeReturn':
            code = int(glyph.break_type)
            if code == 0:
                stats['line_breaks'] += 1
                tokens.append((index, 'line', ''))
                continue
            if code != 1:
                raise ValueError(f'Unexpected break type {code}')
            stats['page_markers'] += 1
            yield (page, tokens)
            page, tokens = (page + 1, [])
        elif kind == 'TWdOpeEvent':
            event = glyph.event.split('\r\n', 1)[0].lstrip('\x01')
            if event == 'PAUSE':
                stats['pause_events'] += 1
                tokens.append((index, 'pause', ''))
            elif event not in STAGE_EVENTS:
                raise ValueError(f'Unreviewed display event {event!r}')
        else:
            raise ValueError(f'Unreviewed glyph {kind}')
    if tokens:
        raise ValueError(f'Page break missing after {cmd.LineNo}')

def extract(exe, output, audit_dir, charset):
    with exe.open('rb') as handle:
        if hashlib.file_digest(handle, 'sha256').hexdigest() != SOURCE_SHA:
            raise ValueError('Executable does not match the verified English build')
    archive = vf.load(exe)
    if archive.ver != 102 or archive.count != 503:
        raise ValueError('Unexpected VF archive')
    scripts, all_text = ({}, {})
    consumed = 0
    for name in archive.names:
        if not name.lower().endswith('.lsb'):
            continue
        raw = archive.read(name)
        stream = io.BytesIO(raw)
        script = LMScript.from_file(stream, call_name=name)
        if script.version != 117 or stream.tell() != len(raw) or script.to_lsb() != raw:
            raise ValueError(f'LSB round trip failed for {name}')
        scripts[name] = script
        consumed += len(raw)
        for cmd in script.commands:
            if type(cmd).__name__ == 'TextIns':
                all_text[name, cmd.LineNo] = cmd
    if len(scripts) != 96:
        raise ValueError('Unexpected LSB inventory')
    content, source_chars = ({}, Counter())
    stats = Counter(text_blocks=len(all_text))
    for source, cmd in all_text.items():
        pages = []
        for page, tokens in text_pages(cmd, stats, source_chars):
            segments, begin = ([], 0)
            for stop in [i for i, token in enumerate(tokens) if token[1] == 'pause'] + [len(tokens)]:
                segment = tokens[begin:stop]
                begin = stop + 1
                text = flatten(segment)
                if text.strip():
                    segments.append((segment, text))
                elif any((t[1] == 'char' for t in segment)):
                    raise ValueError(f'Unexpected whitespace-only text at {source}:{page}')
            if not segments:
                stats['empty_pages'] += 1
                continue
            pages.append((page, segments, flatten(tokens)))
        if pages:
            content[source] = pages
    rows, layout, emitted_chars = ([], [], Counter())

    def add(kind, source, text, **fields):
        rows.append(dict(line=len(rows) + 1, kind=kind, source=source, text=text, **fields))
    for name, schedule in SCHEDULE.items():
        groups = choices(scripts[name])
        for item in schedule:
            if isinstance(item, str):
                menu = int(item)
                stats['choice_groups'] += 1
                for line, value in groups.pop(menu):
                    add('choice', [name, menu, line], value)
                    stats['choices'] += 1
                continue
            stats['story_text_blocks'] += 1
            for page, segments, merged in content.pop((name, item)):
                source = [name, item, page]
                indices = []
                stats['story_pages'] += 1
                for tokens, text in segments:
                    emitted_chars.update(''.join((t[2] for t in tokens if t[1] == 'char')))
                    add('segment', source, text, glyph_start=tokens[0][0], glyph_end=tokens[-1][0])
                    indices.append(len(rows))
                    stats['segment_lines'] += 1
                if len(segments) > 1:
                    add('merged', source, merged)
                    layout.append(dict(source=source, segments=indices, merged=len(rows), merged_text=merged))
                    stats['multi_segment_pages'] += 1
        if groups:
            raise ValueError(f'Unscheduled choices: {name}')
    if content or source_chars != emitted_chars:
        raise ValueError('Displayed source content is missing from the schedule')
    if stats['choices'] != 9 or len(rows) != sum((stats[k] for k in ('choices', 'segment_lines', 'multi_segment_pages'))):
        raise ValueError('Output accounting does not close')
    if stats['story_pages'] + stats['empty_pages'] != stats['page_markers']:
        raise ValueError('Page accounting does not close')
    lines = [row['text'] for row in rows]
    write_text(output, '\n'.join(lines) + '\n', 'utf-8-sig')
    if charset:
        frequencies = Counter(''.join(lines))
        write_text(charset, '# 原始字形及成品频次\n' + ''.join((f'{ch}\t{frequencies[ch]}\n' for ch in sorted(frequencies))))
    summary = dict(stats, rows=len(lines), bytes=output.stat().st_size, scripts=len(scripts), script_bytes=consumed, archive_members=archive.count, source_glyph_chars=sum(source_chars.values()), output_sha256=hashlib.sha256(output.read_bytes()).hexdigest(), non_ascii={ch: n for ch, n in source_chars.items() if ord(ch) > 127}, archive_types=dict(Counter((PureWindowsPath(n).suffix.lower() for n in archive.names))))
    if audit_dir:
        for name, data in (('summary.json', summary), ('layout_map.json', {'pages': layout})):
            write_text(audit_dir / name, json.dumps(data, ensure_ascii=False, indent=2) + '\n')
        write_text(audit_dir / 'rows.jsonl', ''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)))
    return summary

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit-dir', type=Path)
    parser.add_argument('--charset', type=Path)
    args = parser.parse_args()
    summary = extract(args.exe, args.output, args.audit_dir, args.charset)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
