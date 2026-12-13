# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""あいのうた: split VF/LSB extraction with verified PAUSE/PAGE and name labels.

Requires pylivemaker 1.2.1. Reads game.ext and its sibling game.dat in place.
"""
import argparse
import hashlib
import io
import json
import pickle
from collections import Counter
from pathlib import Path
SCHEDULE = {'00000005.lsb': [('text', 8), ('text', 48), ('choice', 27), ('script', '00000009.lsb'), ('text', 54), ('choice', 76), ('script', '00000007.lsb'), ('script', '0000000B.lsb')], '00000009.lsb': [('text', 8), ('text', 14), ('text', 20), ('text', 26), ('choice', 69), ('text', 32), ('text', 44), ('text', 50), ('text', 38)], '00000007.lsb': [('text', 8), ('text', 14), ('text', 20), ('text', 26), ('choice', 63), ('text', 38), ('text', 32), ('text', 86), ('text', 44)], '0000000B.lsb': [('text', 8), ('text', 14), ('text', 20), ('text', 26), ('choice', 51), ('text', 32), ('text', 84), ('text', 78), ('text', 72)]}
STAGE_EVENTS = {'CHANGECG', 'WAIT', 'CREATECG', 'PLAYSND', 'DELETECG', 'STOPSND', 'MESOFF', 'MESON', 'QUAKE', '', 'MESEND', 'MENUENABLED'}
INPUT_SHA256 = {'game.ext': '968a61807ff25ad30b5c73ff5980fa0b3684e58bbd3b3676c22265e033ab9f66', 'game.dat': 'e6bf66ba2ad0f91b3b3be4d4453f3f2d7e97d6196f33b0acfaaf3ea5270ea121'}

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

def name_value(key):
    if not key:
        return ''
    if key.startswith('名前'):
        return key[2:]
    if key.startswith('■'):
        return key[1:]
    if key == 'ハテナ':
        return '？？？'
    raise ValueError(f'Unknown name label: {key}')

def choices(script):
    from livemaker.lsb.core import OpeFuncType, ParamType
    groups = {}
    pending = []
    for c in script.commands:
        if c.Mute:
            continue
        kind = type(c).__name__
        if kind == 'Calc':
            literals = {}
            for e in c.args['Calc'].entries:
                op = e.operands
                if e.func is None and len(op) == 1 and (op[0].type == ParamType.Str):
                    literals[e.name] = op[0].value
                elif e.func == OpeFuncType.AddArray:
                    if len(op) != 2 or op[0].value != '_tmp':
                        raise ValueError('Unexpected choice array')
                    val = op[1].value if op[1].type == ParamType.Str else literals.get(op[1].value)
                    if not isinstance(val, str):
                        raise ValueError('Unresolved choice')
                    pending.append(val)
        elif kind == 'Call' and str(c.args['Page']).startswith('ノベルシステム\\選択メニュー\\■選択実行.lsb:'):
            if not pending:
                raise ValueError('Empty choice group')
            groups[c.LineNo] = pending
            pending = []
    if pending:
        raise ValueError('Unsubmitted choices')
    return groups

def render(runs):
    out = []
    last = None
    for name, text in runs:
        if name and name != last:
            out.append(name)
        out.append(text)
        last = name
    return ''.join(out)

def pages(cmd, stats):
    b = cmd.args['Text']
    if cmd.Mute or b.version != 102 or b.conditions or b.links:
        raise ValueError('Unexpected visibility')
    if str(cmd.args['Target']) != '"メッセージボックス"':
        raise ValueError('Unexpected message target')
    for d in b.decorators:
        fields = vars(d)
        if any((fields[k] for k in ('unk4', 'unk5', 'unk6', 'unk8', 'ruby'))):
            raise ValueError('Unexpected text decoration')
        if any((fields[k] != 4294967295 for k in ('unk3', 'unk7', 'unk10', 'unk11'))):
            raise ValueError('Unexpected font override')
    name = ''
    segments = []
    runs = []
    layout = []
    start = 0
    page = 0

    def finish(end):
        nonlocal start
        if runs:
            segments.append({'runs': runs.copy(), 'text': render(runs), 'plain': ''.join((t for n, t in runs)), 'layout': ''.join(layout), 'glyph_start': start, 'glyph_end': end})
        runs.clear()
        layout.clear()
        start = end + 1
    for i, g in enumerate(b.body):
        if g.condition is not None:
            raise ValueError('Conditioned glyph')
        k = type(g).__name__
        if k == 'TWdChar':
            if ord(g.ch) < 32 or ord(g.ch) == 127:
                raise ValueError('Control character in text')
            if runs and runs[-1][0] == name:
                runs[-1][1] += g.ch
            else:
                runs.append([name, g.ch])
            layout.append(g.ch)
        elif k == 'TWdOpeReturn':
            code = int(g.break_type)
            if code == 0:
                layout.append('\n')
                continue
            if code != 1:
                raise ValueError('Unsupported break')
            finish(i)
            stats['page_markers'] += 1
            if segments:
                yield (page, segments)
            else:
                stats['empty_pages'] += 1
            page += 1
            segments = []
        elif k == 'TWdOpeEvent':
            a = g.event.split('\r\n')
            e = a[0].lstrip('\x01')
            if e == 'NAMELABEL':
                if len(a) != 2:
                    raise ValueError('Unexpected name arguments')
                name = name_value(a[1])
                stats['name_events'] += 1
            elif e == 'PAUSE':
                stats['pause_events'] += 1
                finish(i)
            elif e not in STAGE_EVENTS:
                raise ValueError(f'Unhandled event: {e}')
        elif k == 'TWdOpeHistChar':
            stats['history_name_copies'] += 1
        else:
            raise ValueError(f'Unhandled glyph: {k}')
    finish(len(b.body))
    if segments:
        raise ValueError('Text after final PAGE')
    if name:
        raise ValueError('Name state leaks across a story block')

def extract(index, output, audit_dir=None, charset=None, cache=None):
    from livemaker.archive import LMArchive
    from livemaker.lsb import LMScript
    hashes = {'game.ext': digest(index), 'game.dat': digest(index.with_suffix('.dat'))}
    if hashes != INPUT_SHA256:
        raise ValueError('Source differs from the verified game build')
    stats = Counter()
    scripts = {}
    sizes = {}
    glyphs = Counter()
    events = Counter()
    breaks = Counter()
    source_chars = Counter()
    expected = set()
    members = {}
    name_keys = set()
    with LMArchive(index) as arc:
        infos = arc.infolist()
        assert arc.version == 102 and len(infos) == 783
        assert infos[0]._offset == 0
        end = 0
        for info in infos:
            assert info._offset == end and info.encrypt_flag == 0
            end = info._offset + info.compressed_size
        assert end == index.with_suffix('.dat').stat().st_size
        cached = pickle.loads(Path(cache).read_bytes()) if cache else {}
        for info in infos:
            members[Path(info.name).suffix.lower()] = members.get(Path(info.name).suffix.lower(), 0) + 1
        for n in arc.namelist():
            if not n.lower().endswith('.lsb'):
                continue
            data = arc.read(n, skip_checksum=False)
            sizes[n] = len(data)
            if n in cached:
                script = cached[n]
            else:
                f = io.BytesIO(data)
                script = LMScript.from_file(f, call_name=n)
                assert f.tell() == len(data)
            assert script.version == 117 and script.to_lsb() == data, n
            scripts[n] = script
            for c in script.commands:
                if type(c).__name__ != 'TextIns':
                    continue
                stats['total_text_blocks'] += 1
                count = 0
                for g in c.args['Text'].body:
                    k = type(g).__name__
                    glyphs[k] += 1
                    if k == 'TWdChar':
                        source_chars[g.ch] += 1
                        count += 1
                    elif k == 'TWdOpeReturn':
                        breaks[int(g.break_type)] += 1
                    elif k == 'TWdOpeEvent':
                        a = g.event.split('\r\n')
                        events[a[0].lstrip('\x01')] += 1
                        if a[0] == 'NAMELABEL' and a[1]:
                            name_keys.add(a[1])
                if count:
                    expected.add((n, c.LineNo))
        assert len(scripts) == 96
        import struct
        gal = arc.read('グラフィック\\メッセージBOX\\メッセージBOX.gal', skip_checksum=False)
        assert gal[:7] == b'Gale106' and struct.unpack_from('<II', gal, 15) == (1000, 600)
        assert all(('グラフィック\\名前\\' + key + '.gal' in arc.namelist() for key in name_keys))
    lines = []
    rows = []
    maps = []
    emitted = set()
    emitted_choices = set()
    plain_chars = Counter()

    def emit(n):
        script = scripts[n]
        cmds = {c.LineNo: c for c in script.commands}
        groups = choices(script)
        for kind, id in SCHEDULE[n]:
            if kind == 'script':
                emit(id)
                continue
            if kind == 'choice':
                stats['choice_groups'] += 1
                emitted_choices.add((n, id))
                for text in groups.pop(id):
                    lines.append(text)
                    rows.append({'line': len(lines), 'kind': 'choice', 'source': [n, id], 'text': text})
                    stats['choices'] += 1
                continue
            cmd = cmds[id]
            assert type(cmd).__name__ == 'TextIns'
            stats['story_text_blocks'] += 1
            if (n, id) in expected:
                emitted.add((n, id))
            for page, segs in pages(cmd, stats):
                stats['story_pages'] += 1
                stats['segment_lines'] += len(segs)
                idx = []
                all_runs = []
                for seg in segs:
                    lines.append(seg['text'])
                    idx.append(len(lines))
                    plain_chars.update(seg['plain'])
                    all_runs.extend(seg['runs'])
                    rows.append({'line': len(lines), 'kind': 'segment', 'source': [n, id, page], **seg})
                if len(segs) > 1:
                    merged = render(all_runs)
                    lines.append(merged)
                    rows.append({'line': len(lines), 'kind': 'merged', 'source': [n, id, page], 'text': merged})
                    maps.append({'source': [n, id, page], 'segments': idx, 'merged': len(lines), 'merged_text': merged})
                    stats['multi_segment_pages'] += 1
        assert not groups, n
    emit('00000005.lsb')
    assert emitted == expected and len(expected) == 24, (len(expected), len(emitted))
    assert len(emitted_choices) == 5 and stats['choices'] == 10
    assert plain_chars == source_chars
    assert stats['segment_lines'] + stats['multi_segment_pages'] + stats['choices'] == len(lines)
    write(output, '\n'.join(lines) + '\n', 'utf-8-sig')
    if charset:
        freq = Counter(''.join(lines))
        write(charset, '# Source-verified characters; output frequencies\n' + ''.join((f'{c}\t{v}\n' for c, v in sorted(freq.items(), key=lambda x: ord(x[0])))))
    summary = {'input_sha256': hashes, 'output_sha256': digest(output), 'archive_version': 102, 'archive_members': 783, 'members': members, 'scripts': len(scripts), 'script_bytes': sum(sizes.values()), 'glyphs': dict(glyphs), 'events': dict(events), 'breaks': dict(breaks), 'stats': dict(stats), 'lines': len(lines), 'bytes': Path(output).stat().st_size, 'source_characters': sum(source_chars.values()), 'name_keys': sorted(name_keys), 'unresolved': 0}
    if audit_dir:
        audit_dir = Path(audit_dir)
        write(audit_dir / 'extraction_summary.json', json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
        write(audit_dir / 'layout_map.json', json.dumps({'pages': maps}, ensure_ascii=False, indent=2) + '\n')
        write(audit_dir / 'rows.jsonl', ''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)))
    return summary

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('index', type=Path)
    ap.add_argument('output', type=Path)
    ap.add_argument('--audit-dir', type=Path)
    ap.add_argument('--charset', type=Path)
    ap.add_argument('--script-cache', type=Path, help='Optional cache generated locally with the same source')
    a = ap.parse_args()
    summary = extract(a.index, a.output, a.audit_dir, a.charset, a.script_cache)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
