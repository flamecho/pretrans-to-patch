#!/usr/bin/env python3
"""Extract Natalia's verified VF/LSB build as click segments and complete pages.

Requires pylivemaker 1.2.1 and the sibling livemaker_extract.py.
"""
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import pickle
import struct
import zlib

import livemaker_extract as vf

SOURCE_SHA256 = '3eec3be2529cbb069c122b2d1a1d42cedad5fc7ad122d88b849cc11433e85d97'
STORY = '00000005.lsb'
# Graph order: common story -> first choice -> royal route -> second choice
# -> Kureto/Ozvald endings -> Niro route. All distinct source blocks survive.
SCHEDULE = ([('text', n) for n in range(8, 85, 4)] + [('choice', 350)]
            + [('text', n) for n in range(141, 198, 4)] + [('choice', 103)]
            + [('text', n) for n in range(203, 224, 4)]
            + [('text', n) for n in range(229, 262, 4)]
            + [('text', n) for n in range(267, 332, 4)])
NAMES = {key: key.lstrip('◆') for key in ('◆クレト', '◆オズヴァルト',
         '◆エルヴィラ', '◆ナタリア', '◆ニーロ', '兵士', '娼婦')}
STAGE_EVENTS = {'', 'CHANGECG', 'CREATECG', 'DELETECG', 'MENUENABLED',
                'MESEND', 'MESOFF', 'MESON', 'PLAYSND', 'QUAKE', 'STOPSND'}


def write(path, text, encoding='utf-8'):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', encoding=encoding, newline='\n') as f:
        f.write(text)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def choices(script):
    from livemaker.lsb.core import OpeFuncType, ParamType
    pending = []
    groups = {}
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
                    assert len(ops) == 2 and ops[0].value == '_tmp'
                    arg = ops[1]
                    value = arg.value if arg.type == ParamType.Str else literals.get(arg.value)
                    assert isinstance(value, str), cmd.LineNo
                    pending.append(value)
        elif (type(cmd).__name__ == 'Call'
              and str(cmd.args['Page']).startswith('ノベルシステム\\選択メニュー\\■選択実行.lsb:')):
            assert pending
            groups[cmd.LineNo] = pending
            pending = []
    assert not pending
    return groups


def render(runs):
    out = []
    previous = None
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
        assert all(not getattr(deco, k) for k in ('unk4', 'unk5', 'unk6'))
        assert deco.unk8 in ('', 'ＭＳ ゴシック')
        assert deco.ruby in ('', 'ちまた', 'ひとえ', 'うち', 'おこな', 'かしず')
        stats['ruby_annotations'] += bool(deco.ruby)
        stats['font_overrides'] += bool(deco.unk8)
        assert all(getattr(deco, k) == 0xffffffff for k in ('unk2', 'unk3', 'unk7', 'unk10', 'unk11'))
    page = 0
    name = ''
    runs = []
    layout = []
    segments = []
    start = 0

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
            if char == '\x7f':
                # The isolated display comparison confirmed an inkless layout
                # control, not a missing letter. Do not add guessed characters.
                assert (cmd.LineNo, i) == (193, 2671)
                stats['invisible_control_chars'] += 1
                continue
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
            page += 1
            segments = []
        elif kind == 'TWdOpeEvent':
            args = glyph.event.split('\r\n')
            event = args[0].lstrip('\x01')
            if event == 'NAMELABEL':
                assert len(args) == 2
                key = args[1]
                name = NAMES[key] if key else ''
                stats['name_events'] += 1
            elif event == 'PAUSE':
                assert args[1:] == ['']
                stats['pause_events'] += 1
                finish(i)
            elif event == 'WAIT':
                assert len(args) == 4 and args[1].isdecimal() and int(args[1]) > 0
                assert args[2:] == ['NORMAL', 'SKIP']
                stats['timed_waits'] += 1
            elif event not in STAGE_EVENTS:
                raise ValueError(f'Unhandled display event {event!r} at {cmd.LineNo}:{i}')
        elif kind == 'TWdOpeHistChar':
            assert glyph.var_name.startswith('DBDirectGetStr("DB名前代替","画像",')
            stats['history_name_copies'] += 1
        else:
            raise ValueError(f'Unhandled visible glyph {kind} at {cmd.LineNo}:{i}')
    finish(len(body.body))
    assert not segments, f'Text follows the last PAGE: {cmd.LineNo}'
    assert not name, f'Name state leaks from {cmd.LineNo}'


def extract(exe, output, audit_dir=None, charset=None, cache=None):
    from livemaker.lsb import LMScript
    source_hash = digest(exe)
    assert source_hash == SOURCE_SHA256, 'Source differs from the verified build'
    arc = vf.load(exe)
    assert arc.ver == 102 and arc.count == 1564 and not arc.check()
    assert len(arc.index) == arc.count
    scripts = {}
    sizes = {}
    stats = Counter()
    source_chars = Counter()
    expected = set()
    glyphs = Counter()
    events = Counter()
    breaks = Counter()
    cached = pickle.loads(Path(cache).read_bytes()) if cache else {}
    for n in arc.names:
        if not n.lower().endswith('.lsb'):
            continue
        idx = arc.index[n]
        raw = arc.blob[arc.offsets[idx]:arc.offsets[idx + 1]]
        assert zlib.crc32(raw) == arc.checksums[idx], f'Archive checksum: {n}'
        data = arc.read(n)
        sizes[n] = len(data)
        if n in cached:
            script = cached[n]
        else:
            stream = io.BytesIO(data)
            script = LMScript.from_file(stream, call_name=n)
            assert stream.tell() == len(data)
        assert script.version == 117 and script.to_lsb() == data, n
        scripts[n] = script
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
    assert len(scripts) == 93
    # The disconnected end-roll editor node is not a story scene.
    excluded_cmd = next(c for c in scripts[STORY].commands if c.LineNo == 136)
    excluded_chars = Counter(g.ch for g in excluded_cmd.args['Text'].body if type(g).__name__ == 'TWdChar')
    assert ''.join(g.ch for g in excluded_cmd.args['Text'].body if type(g).__name__ == 'TWdChar') == 'エンドロール設定'
    source_chars.subtract(excluded_chars)
    assert source_chars['\x7f'] == 1
    source_chars.subtract({'\x7f': 1})
    source_chars = +source_chars
    expected.remove((STORY, 136))
    for asset in ('グラフィック\\メッセージBOX\\メッセージBOX.gal',
                  'グラフィック\\メッセージBOX2\\メッセージBOX.gal'):
        header = arc.read(asset)
        assert header[:7] == b'Gale106' and struct.unpack_from('<II', header, 15) == (1000, 600)
    assert all('グラフィック\\名前\\' + key + '.gal' in arc.index for key in NAMES)
    commands = {c.LineNo: c for c in scripts[STORY].commands}
    groups = choices(scripts[STORY])
    assert set(groups) == {103, 350} and all(len(v) == 2 for v in groups.values())
    lines = []
    rows = []
    maps = []
    plain_chars = Counter()
    emitted = set()
    for kind, cmd_id in SCHEDULE:
        if kind == 'choice':
            stats['choice_groups'] += 1
            for text in groups.pop(cmd_id):
                lines.append(text)
                rows.append({'line': len(lines), 'kind': 'choice', 'source': [STORY, cmd_id], 'text': text})
                stats['choices'] += 1
            continue
        cmd = commands[cmd_id]
        assert type(cmd).__name__ == 'TextIns'
        stats['story_text_blocks'] += 1
        if (STORY, cmd_id) in expected:
            assert (STORY, cmd_id) not in emitted
            emitted.add((STORY, cmd_id))
        for page, segments in text_pages(cmd, stats):
            stats['story_pages'] += 1
            stats['segment_lines'] += len(segments)
            indices = []
            runs = []
            for seg in segments:
                lines.append(seg['text'])
                indices.append(len(lines))
                plain_chars.update(seg['plain'])
                runs.extend(seg['runs'])
                rows.append({'line': len(lines), 'kind': 'segment', 'source': [STORY, cmd_id, page], **seg})
            if len(segments) > 1:
                merged = render(runs)
                lines.append(merged)
                rows.append({'line': len(lines), 'kind': 'merged', 'source': [STORY, cmd_id, page], 'text': merged})
                maps.append({'source': [STORY, cmd_id, page], 'segments': indices,
                             'merged': len(lines), 'merged_text': merged})
                stats['multi_segment_pages'] += 1
    assert not groups and emitted == expected, sorted(expected - emitted)
    assert plain_chars == source_chars, 'Source/output character mismatch'
    assert stats['segment_lines'] + stats['multi_segment_pages'] + stats['choices'] == len(lines)
    write(output, '\n'.join(lines) + '\n', 'utf-8-sig')
    if charset:
        freq = Counter(''.join(lines))
        write(charset, '# Source-verified characters; output frequencies\n'
              + ''.join(f'{c}\t{count}\n' for c, count in sorted(freq.items(), key=lambda x: ord(x[0]))))
    summary = {'input_sha256': source_hash, 'output_sha256': digest(output),
               'archive_version': arc.ver, 'archive_members': arc.count,
               'member_types': dict(Counter(Path(n).suffix.lower() for n in arc.names)),
               'scripts': len(scripts), 'script_bytes': sum(sizes.values()),
               'glyphs': dict(glyphs), 'events': dict(events), 'breaks': dict(breaks),
               'stats': dict(stats), 'source_characters': sum(source_chars.values()),
               'excluded_editor_characters': sum(excluded_chars.values()),
               'layout_controls_omitted': 1,
               'story_blocks_with_characters': len(expected), 'lines': len(lines),
               'bytes': Path(output).stat().st_size, 'characters': sum(map(len, lines)), 'unresolved': 0}
    if audit_dir:
        audit_dir = Path(audit_dir)
        write(audit_dir / 'summary.json', json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        write(audit_dir / 'layout_map.json', json.dumps({'pages': maps}, ensure_ascii=False, indent=2) + '\n')
        write(audit_dir / 'rows.jsonl', ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--audit-dir', type=Path)
    parser.add_argument('--charset', type=Path)
    parser.add_argument('--script-cache', type=Path, help='Optional trusted local cache; every script is checked against source bytes')
    args = parser.parse_args()
    print(json.dumps(extract(args.exe, args.output, args.audit_dir, args.charset, args.script_cache), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
