#!/usr/bin/env python3
"""Extract ミスティリオン～少女の福音～ from its verified LiveMaker build.

Requires pylivemaker 1.2.1 and the sibling livemaker_extract.py.
The schedule follows Jump targets and source choice order; PAUSE continues
the current page, and PAGE commits it. Name strings match the visible GAL
nameplates, including anonymous and punctuated labels.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import pickle
import re
import struct
import zlib

import livemaker_extract as vf

SOURCE_SHA256 = '15ded498f611b24608f8168eb856c6d55794409ade85672f57b2b1600fcac1fc'
SCHEDULE = {
    '00000007.lsb': [('text', 8), ('text', 14), ('choice', 36)],
    '00000009.lsb': [('text', 8), ('choice', 53), ('text', 20),
                     ('choice', 87), ('text', 26), ('text', 32), ('text', 14)],
    '0000000B.lsb': [('text', 8), ('choice', 53), ('text', 14), ('text', 20),
                     ('choice', 87), ('text', 26), ('text', 32)],
    '00000042.lsb': [('text', 8), ('choice', 53), ('text', 20),
                     ('choice', 87), ('text', 26), ('text', 32), ('text', 14)],
}
NAMES = {
    '◆アイラ': 'アイラ', '◆イルレ': 'イルレ', '◆ノイン': 'ノイン',
    '◆ラフィエル': 'ラフィエル', 'アイラの母': 'アイラの母',
    'シスターアンリ': 'シスター・アンリ', '不明？？？': '？？？',
    **{name: name for name in ('住民A', '住民B', '住民C', '住民D', '住民E',
                              '司祭', '店員', '町医者', '老シスター', '隣人', '黒服')},
}
STAGE_EVENTS = {'', 'MESEND', 'MESOFF', 'MESON', 'PLAYSND', 'STOPSND',
                'CHANGECG', 'CREATECG', 'DELETECG', 'MENUENABLED', 'QUAKE'}
HISTORY = re.compile(r'DBDirectGetStr\("DB名前代替","画像","([^"]+)\.gal",FALSE,FALSE,"文字列",""\)')


def write(path, text, encoding='utf-8'):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding=encoding, newline='\n') as f:
        f.write(text)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def choices(script):
    """Resolve AddArray operands at the actual story Menu submission calls."""
    from livemaker.lsb.core import OpeFuncType, ParamType
    pending, groups = [], {}
    for cmd in script.commands:
        if cmd.Mute:
            continue
        if type(cmd).__name__ == 'Calc':
            literals = {}
            for entry in cmd.args['Calc'].entries:
                ops = entry.operands
                if entry.func is None and len(ops) == 1 and ops[0].type == ParamType.Str:
                    literals[entry.name] = ops[0].value
                elif entry.func == OpeFuncType.AddArray:
                    assert len(ops) == 2 and ops[0].value == '_tmp', cmd.LineNo
                    arg = ops[1]
                    value = arg.value if arg.type == ParamType.Str else literals.get(arg.value)
                    assert isinstance(value, str) and value, cmd.LineNo
                    pending.append(value)
        elif (type(cmd).__name__ == 'Call' and str(cmd.args['Page']).startswith(
                'ノベルシステム\\選択メニュー\\■選択実行.lsb:')):
            assert pending and cmd.LineNo not in groups, cmd.LineNo
            groups[cmd.LineNo] = pending
            pending = []
    assert not pending
    return groups


def render(runs):
    out, previous = [], None
    for name, text in runs:
        if name and name != previous:
            out.append(name)
        out.append(text)
        previous = name
    return ''.join(out)


def text_pages(cmd, stats):
    body = cmd.args['Text']
    assert not cmd.Mute and body.version == 102 and not body.conditions and not body.links
    assert str(cmd.args['Target']) == '"メッセージボックス"'
    assert str(cmd.args['Wait']) == str(cmd.args['StopEvent']) == '0'
    for deco in body.decorators:
        assert not any(getattr(deco, k) for k in ('unk4', 'unk5', 'unk6', 'unk8', 'ruby'))
        assert all(getattr(deco, k) == 0xffffffff for k in ('unk2', 'unk3', 'unk7', 'unk10', 'unk11'))
    page, start, name_key, name = 0, 0, '', ''
    runs, segments, layout = [], [], []

    def finish(end):
        nonlocal start
        if runs:
            segments.append({'text': render(runs), 'plain': ''.join(t for n, t in runs),
                             'runs': [r.copy() for r in runs], 'layout': ''.join(layout),
                             'glyph_start': start, 'glyph_end': end})
        runs.clear()
        layout.clear()
        start = end + 1

    for i, glyph in enumerate(body.body):
        assert glyph.condition is None
        kind = type(glyph).__name__
        if kind == 'TWdChar':
            char = glyph.ch
            assert len(char) == 1 and ord(char) >= 32 and ord(char) != 127
            if runs and runs[-1][0] == name:
                runs[-1][1] += char
            else:
                runs.append([name, char])
            layout.append(char)
        elif kind == 'TWdOpeReturn':
            code = int(glyph.break_type)
            if code == 0:
                layout.append('\n')
                stats['layout_line_breaks'] += 1
                continue
            assert code == 1
            stats['page_markers'] += 1
            finish(i)
            if segments:
                yield page, segments
            else:
                stats['empty_pages'] += 1
            segments = []
            page += 1
        elif kind == 'TWdOpeEvent':
            parts = glyph.event.split('\r\n')
            event = parts[0].lstrip('\x01')
            if event == 'NAMELABEL':
                assert len(parts) == 2
                name_key = parts[1]
                name = NAMES[name_key] if name_key else ''
                stats['name_events'] += 1
            elif event == 'PAUSE':
                assert parts[1:] == ['']
                stats['pause_events'] += 1
                finish(i)
            elif event == 'WAIT':
                assert len(parts) == 4 and parts[1].isdecimal() and int(parts[1]) > 0
                assert parts[2:] == ['NORMAL', 'SKIP']
                stats['timed_waits'] += 1
            elif event not in STAGE_EVENTS:
                raise ValueError(f'Unhandled event {event!r} at {cmd.LineNo}:{i}')
        elif kind == 'TWdOpeHistChar':
            match = HISTORY.fullmatch(glyph.var_name)
            assert match and match[1] == name_key and name_key in NAMES, (cmd.LineNo, i)
            stats['history_name_copies'] += 1
        else:
            raise ValueError(f'Unhandled visible glyph {kind} at {cmd.LineNo}:{i}')
    finish(len(body.body))
    assert not segments, f'Text follows final PAGE: {cmd.LineNo}'
    assert not name, f'Name state leaks from {cmd.LineNo}'


def extract(exe, output, audit_dir=None, charset=None, cache=None):
    from livemaker.lsb import LMScript
    from loguru import logger
    logger.remove()
    assert digest(exe) == SOURCE_SHA256, 'Source differs from the verified game build'
    arc = vf.load(exe)
    assert arc.ver == 102 and arc.count == 689 and not arc.check()
    assert len(arc.index) == arc.count
    cached = pickle.loads(Path(cache).read_bytes()) if cache else {}
    scripts, sizes, expected = {}, {}, set()
    stats, source_chars, glyphs, events, breaks = (Counter() for _ in range(5))
    for n in arc.names:
        if not n.lower().endswith('.lsb'):
            continue
        idx = arc.index[n]
        raw = arc.blob[arc.offsets[idx]:arc.offsets[idx + 1]]
        assert zlib.crc32(raw) == arc.checksums[idx], f'Archive checksum: {n}'
        data = arc.read(n)
        if n in cached:
            script = cached[n]
        else:
            stream = io.BytesIO(data)
            script = LMScript.from_file(stream, call_name=n)
            assert stream.tell() == len(data), n
        assert script.version == 117 and script.to_lsb() == data, n
        scripts[n], sizes[n] = script, len(data)
        for cmd in script.commands:
            if type(cmd).__name__ != 'TextIns':
                continue
            stats['total_text_blocks'] += 1
            chars = Counter(g.ch for g in cmd.args['Text'].body if type(g).__name__ == 'TWdChar')
            if chars:
                expected.add((n, cmd.LineNo))
                source_chars.update(chars)
            for g in cmd.args['Text'].body:
                kind = type(g).__name__
                glyphs[kind] += 1
                if kind == 'TWdOpeEvent':
                    events[g.event.split('\r\n')[0].lstrip('\x01')] += 1
                elif kind == 'TWdOpeReturn':
                    breaks[int(g.break_type)] += 1
    assert len(scripts) == 96 and len(expected) == 17
    assert sum(source_chars.values()) == 161724
    base = arc.read('グラフィック\\メッセージBOX\\メッセージBOX.gal')
    assert base[:7] == b'Gale106' and struct.unpack_from('<II', base, 15) == (1000, 600)
    assert all('グラフィック\\名前\\' + key + '.gal' in arc.index for key in NAMES)
    lines, rows, maps, emitted = [], [], [], set()
    output_chars = Counter()
    for n, schedule in SCHEDULE.items():
        script = scripts[n]
        commands = {c.LineNo: c for c in script.commands}
        groups = choices(script)
        for kind, number in schedule:
            source = [n, number]
            if kind == 'choice':
                stats['choice_groups'] += 1
                for text in groups.pop(number):
                    lines.append(text)
                    rows.append({'line': len(lines), 'kind': 'choice', 'source': source, 'text': text})
                    stats['choices'] += 1
                continue
            cmd = commands[number]
            assert type(cmd).__name__ == 'TextIns' and (n, number) not in emitted
            emitted.add((n, number))
            stats['story_text_blocks'] += 1
            for page, segments in text_pages(cmd, stats):
                stats['story_pages'] += 1
                stats['segment_lines'] += len(segments)
                source_page = source + [page]
                indices = []
                for seg in segments:
                    lines.append(seg['text'])
                    indices.append(len(lines))
                    rows.append({'line': len(lines), 'kind': 'segment', 'source': source_page, **seg})
                    output_chars.update(seg['plain'])
                if len(segments) > 1:
                    merged = render([run for seg in segments for run in seg['runs']])
                    lines.append(merged)
                    rows.append({'line': len(lines), 'kind': 'merged', 'source': source_page, 'text': merged})
                    maps.append({'source': source_page, 'segments': indices,
                                 'merged': len(lines), 'merged_text': merged})
                    stats['multi_segment_pages'] += 1
        assert not groups, f'Unscheduled choices: {n}'
    assert expected == emitted
    assert output_chars == source_chars, 'Source/output character coverage mismatch'
    assert stats['choice_groups'] == 7 and stats['choices'] == 15
    assert stats['segment_lines'] + stats['multi_segment_pages'] + stats['choices'] == len(lines)
    assert all(line and '\n' not in line and '\r' not in line for line in lines)
    write(output, '\n'.join(lines) + '\n', 'utf-8-sig')
    if charset:
        frequencies = Counter(''.join(lines))
        write(charset, '# Source-verified characters; output frequencies\n'
              + ''.join(f'{c}\t{n}\n' for c, n in sorted(frequencies.items(), key=lambda item: ord(item[0]))))
    summary = {'input_sha256': SOURCE_SHA256, 'output_sha256': digest(output),
               'archive_version': arc.ver, 'archive_members': arc.count,
               'member_types': dict(Counter(Path(n).suffix.lower() for n in arc.names)),
               'scripts': len(scripts), 'script_bytes': sum(sizes.values()),
               'glyphs': dict(glyphs), 'events': dict(events), 'breaks': dict(breaks),
               'stats': dict(stats), 'lines': len(lines), 'bytes': Path(output).stat().st_size,
               'source_characters': sum(source_chars.values()),
               'output_characters': sum(len(line) for line in lines), 'unresolved': 0}
    if audit_dir:
        audit_dir = Path(audit_dir)
        write(audit_dir / 'summary.json', json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        write(audit_dir / 'layout_map.json', json.dumps({'pages': maps}, ensure_ascii=False, indent=2) + '\n')
        write(audit_dir / 'rows.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    return summary


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('exe', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path, help='Temporary source/page maps')
    ap.add_argument('--charset', type=Path, help='Source-verified character baseline')
    ap.add_argument('--cache', type=Path, help='Trusted local parsed-script cache; rebuild is still verified')
    args = ap.parse_args()
    print(json.dumps(extract(args.exe, args.output, args.audit_dir, args.charset, args.cache),
                     ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
