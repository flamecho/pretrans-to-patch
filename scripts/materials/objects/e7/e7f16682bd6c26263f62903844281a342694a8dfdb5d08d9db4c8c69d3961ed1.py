#!/usr/bin/env python3
"""小夜鳴鳥の唄: VF/LSB extraction with verified PAUSE/PAGE boundaries.

Requires pylivemaker 1.2.1 and the sibling livemaker_extract.py.
The command schedule follows the checked story branches and choice calls.
"""
import argparse
import hashlib
import io
import json
import struct
from collections import Counter
from pathlib import Path

import livemaker_extract as vf

EXE_SHA256 = '0fe2b03c5ed3691ed616a1b61b97552a2495b3ee6eb9c8833fe2b230eb39cd40'
SCHEDULE = {
    '00000005.lsb': [('text', 8), ('choice', 28), ('text', 49),
                     ('choice', 80), ('text', 55), ('text', 61),
                     ('text', 101), ('text', 107), ('text', 117)],
    '00000007.lsb': [('text', n) for n in (10, 16, 22, 28, 34, 40, 46, 52, 58)]
                     + [('choice', 95)]
                     + [('text', n) for n in (64, 70, 76)],
    '00000009.lsb': [('text', n) for n in (8, 15, 21)],
}


def write_text(path, text, encoding='utf-8'):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding=encoding, newline='\n') as f:
        f.write(text)


def load_scripts(exe):
    try:
        from livemaker.lsb import LMScript
    except ImportError as error:
        raise SystemExit('Install the parser: python -m pip install pylivemaker==1.2.1') from error
    if hashlib.sha256(exe.read_bytes()).hexdigest() != EXE_SHA256:
        raise ValueError('This executable differs from the verified game build.')
    arc = vf.load(exe)
    scripts = {}
    sizes = {}
    for name in arc.names:
        if not name.lower().endswith('.lsb'):
            continue
        data = arc.read(name)
        stream = io.BytesIO(data)
        script = LMScript.from_file(stream, call_name=name)
        if stream.tell() != len(data) or script.to_lsb() != data:
            raise ValueError(f'LSB consumption/rebuild mismatch: {name}')
        if script.version != 117:
            raise ValueError(f'Unexpected LSB version: {name}')
        scripts[name] = script
        sizes[name] = len(data)
    if len(scripts) != 96:
        raise ValueError('Unexpected script inventory.')
    # The GAL header supplies dimensions; pixel decoding is unnecessary.
    base = arc.read('グラフィック\\メッセージBOX\\メッセージBOX.gal')
    if base[:7] != b'Gale106' or struct.unpack_from('<II', base, 15) != (1000, 600):
        raise ValueError('Unexpected message window base.')
    return arc, scripts, sizes


def choices(script):
    """Bind AddArray operands to the actual choice submission call."""
    from livemaker.lsb.core import OpeFuncType, ParamType
    pending = []
    groups = {}
    for cmd in script.commands:
        if cmd.Mute:
            continue
        kind = type(cmd).__name__
        if kind == 'Calc':
            literals = {}
            for entry in cmd.args['Calc'].entries:
                operands = entry.operands
                if entry.func is None and len(operands) == 1:
                    if operands[0].type == ParamType.Str:
                        literals[entry.name] = operands[0].value
                elif entry.func == OpeFuncType.AddArray:
                    if len(operands) != 2 or operands[0].value != '_tmp':
                        raise ValueError(f'Unexpected choice array at {cmd.LineNo}')
                    arg = operands[1]
                    value = arg.value if arg.type == ParamType.Str else literals.get(arg.value)
                    if not isinstance(value, str):
                        raise ValueError(f'Unresolved choice at {cmd.LineNo}')
                    pending.append(value)
        elif kind == 'Call' and str(cmd.args['Page']).startswith('ノベルシステム\\選択メニュー\\■選択実行.lsb:'):
            if not pending:
                raise ValueError(f'Empty choice group at {cmd.LineNo}')
            groups[cmd.LineNo] = pending
            pending = []
    if pending:
        raise ValueError('Unsubmitted choice array.')
    return groups


def text_pages(cmd, stats):
    body = cmd.args['Text']
    if cmd.Mute or body.version != 102 or body.conditions or body.links:
        raise ValueError(f'Unexpected text visibility/layout at {cmd.LineNo}')
    if str(cmd.args['Target']) != '"メッセージボックス"':
        raise ValueError('Unexpected text control.')
    page, segments, current = 0, [], []
    start = 0

    def finish_segment(end):
        nonlocal start
        text = ''.join(current)
        if text:
            if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
                raise ValueError('Control character in displayed text.')
            segments.append({'text': text, 'glyph_start': start, 'glyph_end': end})
        current.clear()
        start = end + 1

    for i, glyph in enumerate(body.body):
        kind = type(glyph).__name__
        if glyph.condition is not None:
            raise ValueError('Unexpected conditioned glyph.')
        if kind == 'TWdChar':
            current.append(glyph.ch)
        elif kind == 'TWdOpeReturn':
            code = int(glyph.break_type)
            if code == 0:
                continue
            if code != 1:
                raise ValueError(f'Unsupported break type: {code}')
            finish_segment(i)
            stats['page_markers'] += 1
            if segments:
                yield page, segments
            else:
                stats['empty_pages'] += 1
            page += 1
            segments = []
        elif kind == 'TWdOpeEvent':
            event = glyph.event.split('\r\n')[0].lstrip('\x01')
            if event == 'PAUSE':
                stats['pause_events'] += 1
                finish_segment(i)
            elif event in ('NAMELABEL', 'TEXTCLEAR', 'SELECT', 'CGCHARNEW', 'CGCHARCHG'):
                raise ValueError(f'Unexpected text/name event: {event}')
            # The verified remaining events are timed waits or stage controls.
        else:
            raise ValueError(f'Unexpected text glyph: {kind}')
    finish_segment(len(body.body))
    if segments:
        raise ValueError('Text beyond the final PAGE marker.')


def extract(exe, output, audit_dir=None, charset=None):
    arc, scripts, sizes = load_scripts(exe)
    lines, rows, pages = [], [], []
    stats = Counter()
    source_chars = Counter()
    expected_texts = set()
    glyphs, events, breaks = Counter(), Counter(), Counter()
    for name, script in scripts.items():
        for cmd in script.commands:
            if type(cmd).__name__ != 'TextIns':
                continue
            stats['text_blocks_total'] += 1
            count = 0
            for g in cmd.args['Text'].body:
                glyphs[type(g).__name__] += 1
                if type(g).__name__ == 'TWdChar':
                    source_chars[g.ch] += 1
                    count += 1
                elif type(g).__name__ == 'TWdOpeEvent':
                    events[g.event.split('\r\n')[0].lstrip('\x01')] += 1
                elif type(g).__name__ == 'TWdOpeReturn':
                    breaks[int(g.break_type)] += 1
            if count:
                expected_texts.add((name, cmd.LineNo))
    emitted = set()
    expected_choices = set()
    for name, schedule in SCHEDULE.items():
        script = scripts[name]
        commands = {c.LineNo: c for c in script.commands}
        groups = choices(script)
        expected_choices.update((name, n) for n in groups)
        for kind, number in schedule:
            source = [name, number]
            if kind == 'choice':
                stats['choice_groups'] += 1
                for text in groups.pop(number):
                    lines.append(text)
                    rows.append({'line': len(lines), 'kind': 'choice', 'source': source, 'text': text})
                    stats['choices'] += 1
                continue
            if type(commands[number]).__name__ != 'TextIns':
                raise ValueError(f'Invalid text schedule: {source}')
            emitted.add((name, number))
            stats['story_text_blocks'] += 1
            for page, segments in text_pages(commands[number], stats):
                stats['story_pages'] += 1
                stats['segment_lines'] += len(segments)
                source_page = source + [page]
                indices = []
                for seg in segments:
                    lines.append(seg['text'])
                    indices.append(len(lines))
                    rows.append({'line': len(lines), 'kind': 'segment', 'source': source_page, **seg})
                if len(segments) > 1:
                    merged = ''.join(s['text'] for s in segments)
                    lines.append(merged)
                    rows.append({'line': len(lines), 'kind': 'merged', 'source': source_page, 'text': merged})
                    pages.append({'source': source_page, 'segments': indices, 'merged': len(lines)})
                    stats['multi_segment_pages'] += 1
        if groups:
            raise ValueError(f'Unscheduled choices: {name}')
    if emitted != expected_texts or len(emitted) != stats['story_text_blocks']:
        raise ValueError('Text schedule does not cover each source block exactly once.')
    if len(expected_choices) != stats['choice_groups']:
        raise ValueError('Choice coverage mismatch.')
    output_chars = Counter(''.join(r['text'] for r in rows if r['kind'] == 'segment'))
    if output_chars != source_chars:
        raise ValueError('Source/output character coverage mismatch.')
    if stats['segment_lines'] + stats['multi_segment_pages'] + stats['choices'] != len(lines):
        raise ValueError('Output line accounting mismatch.')
    text = '\n'.join(lines) + '\n'
    write_text(output, text, 'utf-8-sig')
    if charset:
        frequencies = Counter(''.join(lines))
        write_text(charset, '# Source-verified characters; output frequencies\n'
                   + ''.join(f'{c}\t{n}\n' for c, n in sorted(frequencies.items(), key=lambda item: ord(item[0]))))
    summary = {
        'input_sha256': EXE_SHA256, 'output_sha256': hashlib.sha256(Path(output).read_bytes()).hexdigest(),
        'archive_version': arc.ver, 'archive_members': arc.count,
        'member_types': dict(Counter(Path(n).suffix for n in arc.names)),
        'scripts': len(scripts), 'script_bytes': sum(sizes.values()),
        'glyphs': dict(glyphs), 'events': dict(events), 'breaks': dict(breaks),
        'stats': dict(stats), 'lines': len(lines), 'bytes': Path(output).stat().st_size,
        'source_characters': sum(source_chars.values()), 'unresolved': 0,
    }
    if audit_dir:
        audit_dir = Path(audit_dir)
        write_text(audit_dir / 'extraction_summary.json', json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        write_text(audit_dir / 'layout_map.json', json.dumps({'pages': pages}, ensure_ascii=False, indent=2) + '\n')
        write_text(audit_dir / 'rows.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path, help='Verified MyGame.exe containing the VF archive')
    parser.add_argument('output', type=Path, help='UTF-8 BOM/LF text output')
    parser.add_argument('--audit-dir', type=Path, help='Optional temporary source/page maps')
    parser.add_argument('--charset', type=Path, help='Optional source-verified character baseline')
    args = parser.parse_args()
    result = extract(args.exe, args.output, args.audit_dir, args.charset)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
