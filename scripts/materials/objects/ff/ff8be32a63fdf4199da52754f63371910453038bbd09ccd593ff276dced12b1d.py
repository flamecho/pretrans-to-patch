"""Anicon Sheep's Path: Flash 8 timeline dialogue and visible choices."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
from pathlib import Path
import re
import struct
import subprocess
from _lib.anicon_cat import join_runs, parse_swf, swf_data
from _lib.anicon_party import indexes
from _lib.anicon_rabbit import display_frames, enrich_timeline
VERSION = 'anicon-sheep-flash8-1'
MEMBERS = ('anicon_sheep.exe', 'anicon_sheep_data.swf')
CHAPTERS = (32, 33, *range(35, 47), 29, 30, 28)
NAME = re.compile('[A-Z? &]+:')
CHOICE = re.compile('CHOICE \\d{3}')
CREDITS = {6142, 6143}
LOCATIONS = set(range(2115, 2123))

def source_files(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        prefix = "[PC-EN]Anicon - Animal Complex - Sheep's Path"
        files = {}
        for name in MEMBERS:
            result = subprocess.run([str(sevenzip), 'e', '-so', '-y', str(source), prefix + '\\' + name], capture_output=True, check=True)
            assert result.stdout, 'missing archive member: ' + name
            files[name] = result.stdout
        return files
    if source.is_file():
        source = source.parent
    files = {}
    for name in MEMBERS:
        candidates = list(source.rglob(name))
        assert len(candidates) == 1, (name, len(candidates))
        files[name] = candidates[0].read_bytes()
    return files

def parse(source, sevenzip):
    files = source_files(source, sevenzip)
    parsed = {name: enrich_timeline(parse_swf(data), data) for i, name in enumerate(MEMBERS) for data in [swf_data(files[name], i == 0)]}
    assert [(len(parsed[n]['texts']), parsed[n]['edit_fields']) for n in MEMBERS] == [(7, 0), (5779, 83)]
    raw = files[MEMBERS[0]]
    size, = struct.unpack_from('<I', raw, len(raw) - 4)
    metadata = dict(version=VERSION, sources={name: dict(bytes=len(v), sha256=hashlib.sha256(v).hexdigest()) for name, v in files.items()}, resources={name: dict(text_objects=len(d['texts']), edit_fields=d['edit_fields'], fonts=len(d['fonts'])) for name, d in parsed.items()}, projector_swf_offset=len(raw) - 8 - size, projector_swf_bytes=size)
    return (parsed, metadata)

def render(parsed, metadata):
    d = parsed[MEMBERS[1]]
    texts, owners, removes = indexes(d)
    roots = {p['frame']: p['id'] for p in owners[0] if p['name'] == 'base'}
    assert set(roots) == set(CHAPTERS) | {34}
    cards, cardowners, _ = indexes(parsed[MEMBERS[0]])
    cardroots = {p['frame']: p['id'] for p in cardowners[0] if p['name'] == 'base'}
    textlabels = {p['frame']: p['label'] for p in d['labels'] if p['owner'] == 0}
    cardlabels = {p['label']: p['frame'] for p in parsed[MEMBERS[0]]['labels'] if p['owner'] == 0}
    stops = collections.defaultdict(set)
    moves = collections.defaultdict(list)
    for p in d['moves']:
        moves[p['owner']].append(p)
    for a in d['actions']:
        if 7 in a['ops']:
            stops[a['owner']].add(a['frame'])
    lines, mapping, consumed, chapters = ([], [], set(), [])
    stats = collections.Counter()

    def emit(ps, kind, chapter, owner, frame, speaker='', source=MEMBERS[1]):
        tx = texts if source == MEMBERS[1] else cards
        line = ' '.join((join_runs(tx[p['id']]) for p in ps))
        assert line and (not any((ord(c) < 32 for c in line)))
        if speaker:
            line = speaker + ' ' + line
        lines.append(line)
        mapping.append(dict(line=len(lines), chapter=chapter, owner=owner, frame=frame, source=source, ids=[p['id'] for p in ps], offsets=[tx[p['id']]['offset'] for p in ps], placement_offsets=[p['offset'] for p in ps], placement_frames=[p['frame'] for p in ps], kind=kind, speaker=speaker))
        if source == MEMBERS[1]:
            consumed.update((p['id'] for p in ps))
        stats[kind] += 1
    for chapter in CHAPTERS:
        root = roots[chapter]
        depths = {p['depth'] for p in owners[root] if p['id'] in texts and NAME.fullmatch(texts[p['id']]['text'])}
        assert len(depths) == 1, (chapter, depths)
        namedepth = next(iter(depths))
        bodydepth = namedepth - 1
        start = len(lines)
        if chapter in (29, 30, 28):
            cardroot = cardroots[cardlabels[textlabels[chapter]]]
            ps = [p for p in cardowners[cardroot] if p['id'] in cards]
            assert len(ps) == 2 and len({p['frame'] for p in ps}) == 1
            emit(sorted(ps, key=lambda p: p['matrix']['ty']), 'extra_title', chapter, cardroot, ps[0]['frame'], source=MEMBERS[0])
        for frame, stage, new in display_frames(owners[root], removes[root], moves[root]):
            placed = [p for p in new if p['id'] in texts]
            stats['body_placements'] += sum((p['depth'] == bodydepth for p in placed))
            markers = [p for p in placed if CHOICE.fullmatch(texts[p['id']]['text'])]
            if markers:
                assert len(markers) == 1 and frame in stops[root]
                marker = markers[0]
                opts = [stage[dep] for dep in range(marker['depth'] - 3, marker['depth']) if dep in stage and stage[dep]['id'] in texts]
                assert 1 <= len(opts) <= 3
                assert all((not NAME.fullmatch(texts[p['id']]['text']) for p in opts))
                for p in sorted(opts, key=lambda p: (p['matrix']['ty'], p['depth'])):
                    emit([p], 'choice', chapter, root, frame)
                stats['choice_groups'] += 1
                stats['choice_body_placements'] += sum((p['depth'] == bodydepth for p in placed))
                continue
            if any((p['id'] == 2123 for p in placed)):
                opts = [p for p in placed if p['id'] in LOCATIONS]
                assert len(opts) == 8
                for p in sorted(opts, key=lambda p: (p['matrix']['ty'], p['matrix']['tx'])):
                    emit([p], 'location_choice', chapter, root, frame)
                stats['location_groups'] += 1
                continue
            for p in placed:
                s = texts[p['id']]['text']
                if NAME.fullmatch(s):
                    consumed.add(p['id'])
                    continue
                if p['depth'] == bodydepth:
                    if p['id'] in CREDITS:
                        stats['credit_placements'] += 1
                        continue
                    if s.startswith('- ') and s.endswith(' -'):
                        emit([p], 'title', chapter, root, frame)
                        stats['body_titles'] += 1
                        continue
                    name = stage.get(namedepth)
                    speaker = texts[name['id']]['text'] if name and name['id'] in texts else ''
                    assert not speaker or NAME.fullmatch(speaker), (chapter, frame, speaker)
                    if speaker:
                        consumed.add(name['id'])
                    emit([p], 'message', chapter, root, frame, speaker)
                    stats['message_stop' if frame in stops[root] else 'message_auto'] += 1
                elif p['depth'] == 1:
                    emit([p], 'title' if s.startswith('- ') and s.endswith(' -') else 'caption', chapter, root, frame)
        chapters.append(dict(chapter=chapter, owner=root, body_depth=bodydepth, name_depth=namedepth, lines=len(lines) - start))
    unused = [t for t in d['texts'] if t['id'] not in consumed]
    stats['total_lines'] = len(lines)
    assert len(lines) == sum((stats[k] for k in ('message', 'choice', 'location_choice', 'title', 'caption', 'extra_title')))
    assert stats['location_groups'] == 12 and stats['extra_title'] == 3
    assert stats['body_placements'] == sum((stats[k] for k in ('message', 'body_titles', 'choice_body_placements', 'credit_placements')))
    metadata.update(statistics=dict(stats), chapters=chapters, mapping=mapping, consumed_text_objects=len(d['texts']) - len(unused), excluded_text_objects=len(unused))
    return (lines, metadata, unused)

def extract(source, sevenzip):
    parsed, metadata = parse(source, sevenzip)
    lines, metadata, _ = render(parsed, metadata)
    return (lines, metadata)
