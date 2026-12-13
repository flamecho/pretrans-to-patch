"""Anicon Rabbit's Path: synchronized Flash 8 text and animation movies."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
from pathlib import Path
import re
import struct
import subprocess
from _lib.anicon_cat import join_runs, matrix, parse_swf, swf_data
from _lib.anicon_party import indexes
from _lib.bois_hosi import tags
from swf_definetext_text import BR
VERSION = 'anicon-rabbit-flash8-1'
MEMBERS = ('anicon-rabbit.exe', 'anicon-rabbit_data.swf', 'anicon-rabbit_text.swf')
CHAPTERS = (32, 33, *range(35, 47), 29, 30, 28)
NAME = re.compile('[A-Z? &]+:')
CHOICE = re.compile('CHOICE \\d{3}')
CREDITS = {6099, 6100}

def enrich_timeline(d, data):
    """Keep SWF Move semantics, including inherited text transforms."""
    scope = {p['id'] for p in d['placements'] if p['owner'] == 0 and p['name'] == 'base'}
    for p in d['placements']:
        if p['owner'] in scope:
            p['move'] = bool(data[p['offset']] & 1)
    start = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    d['moves'] = []
    for code, pos, size, owner, frame in tags(data, start, len(data)):
        if code == 26 and owner in scope and (not data[pos] & 2):
            fl = data[pos]
            event = dict(owner=owner, frame=frame, depth=struct.unpack_from('<H', data, pos + 1)[0], offset=pos)
            if fl & 4:
                event['matrix'] = matrix(BR(data, pos + 3))
            d['moves'].append(event)
    return d

def display_frames(placements, removes, moves):
    events = collections.defaultdict(list)
    for kind, records in (('place', placements), ('remove', removes), ('move', moves)):
        for p in records:
            events[p['frame']].append((p['offset'], kind, p))
    stage = {}
    for frame, batch in sorted(events.items()):
        new = []
        for _, kind, p in sorted(batch, key=lambda e: e[0]):
            dep = p['depth']
            if kind == 'remove':
                stage.pop(dep, None)
            elif kind == 'move':
                if dep in stage and 'matrix' in p:
                    stage[dep] = dict(stage[dep], matrix=p['matrix'])
            else:
                old = stage.get(dep)
                current = dict(p)
                if 'matrix' not in current:
                    current['matrix'] = old['matrix'] if p.get('move') and old else dict(tx=0, ty=0, sx=1, sy=1)
                stage[dep] = current
                new.append(current)
        yield (frame, stage, [stage[p['depth']] for p in new if stage.get(p['depth'], {}).get('offset') == p['offset']])

def source_files(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        prefix = "[PC-EN]Anicon - Animal Complex - Rabbit's Path"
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

def metadata_from(files, parsed):
    metadata = dict(version=VERSION, sources={name: dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) for name, raw in files.items()}, resources={name: dict(text_objects=len(d['texts']), edit_fields=d['edit_fields'], fonts=len(d['fonts'])) for name, d in parsed.items()})
    raw = files[MEMBERS[0]]
    size, = struct.unpack_from('<I', raw, len(raw) - 4)
    metadata['projector_swf_offset'] = len(raw) - 8 - size
    metadata['projector_swf_bytes'] = size
    return metadata

def parse(source, sevenzip):
    files = source_files(source, sevenzip)
    parsed = {}
    for i, name in enumerate(MEMBERS):
        data = swf_data(files[name], i == 0)
        parsed[name] = enrich_timeline(parse_swf(data), data)
    assert [(len(parsed[n]['texts']), parsed[n]['edit_fields']) for n in MEMBERS] == [(1, 0), (6, 0), (6277, 94)]
    return (parsed, metadata_from(files, parsed))

def render(parsed, metadata):
    d = parsed[MEMBERS[2]]
    texts, owners, removes = indexes(d)
    roots = {p['frame']: p['id'] for p in owners[0] if p['name'] == 'base'}
    assert set(roots) == set(CHAPTERS) | {34}
    stops = collections.defaultdict(set)
    moves = collections.defaultdict(list)
    for p in d['moves']:
        moves[p['owner']].append(p)
    for a in d['actions']:
        if 7 in a['ops']:
            stops[a['owner']].add(a['frame'])
    lines, mapping, consumed, chapters = ([], [], set(), [])
    stats = collections.Counter()

    def emit(ps, kind, chapter, owner, frame, speaker='', source=MEMBERS[2], prefix=''):
        tx = texts if source == MEMBERS[2] else {t['id']: t for t in parsed[source]['texts']}
        line = ' '.join((join_runs(tx[p['id']]) for p in ps))
        assert line and (not any((ord(c) < 32 for c in line)))
        if speaker:
            line = speaker + ' ' + line
        if prefix:
            line = prefix + line
        lines.append(line)
        mapping.append(dict(line=len(lines), chapter=chapter, owner=owner, frame=frame, source=source, ids=[p['id'] for p in ps], offsets=[tx[p['id']]['offset'] for p in ps], placement_offsets=[p['offset'] for p in ps], placement_frames=[p['frame'] for p in ps], kind=kind, speaker=speaker))
        if source == MEMBERS[2]:
            consumed.update((p['id'] for p in ps))
        stats[kind] += 1
    cards, cardowners, _ = indexes(parsed[MEMBERS[1]])
    cardroots = {p['frame']: p['id'] for p in cardowners[0] if p['name'] == 'base'}
    for chapter in CHAPTERS:
        root = roots[chapter]
        nameplaces = [p for p in owners[root] if p['id'] in texts and NAME.fullmatch(texts[p['id']]['text'])]
        depths = {p['depth'] for p in nameplaces}
        assert len(depths) == 1
        namedepth = next(iter(depths))
        bodydepth = namedepth - 1
        start = len(lines)
        if chapter in (29, 30, 28):
            cardroot = cardroots[chapter]
            ps = [p for p in cardowners[cardroot] if p['id'] in cards]
            assert len(ps) == 2 and len({p['frame'] for p in ps}) == 1
            emit(sorted(ps, key=lambda p: p['matrix']['ty']), 'extra_title', chapter, cardroot, ps[0]['frame'], source=MEMBERS[1])
        for frame, stage, new in display_frames(owners[root], removes[root], moves[root]):
            placed = [p for p in new if p['id'] in texts]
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
            if any((p['id'] == 2178 for p in placed)):
                opts = [p for p in placed if 2170 <= p['id'] <= 2177]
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
                        continue
                    name = stage.get(namedepth)
                    speaker = texts[name['id']]['text'] if name and name['id'] in texts else ''
                    assert not speaker or NAME.fullmatch(speaker)
                    if speaker:
                        consumed.add(name['id'])
                    emit([p], 'message', chapter, root, frame, speaker)
                    stats['message_stop' if frame in stops[root] else 'message_auto'] += 1
                elif p['depth'] == 1:
                    emit([p], 'title' if s.startswith('- ') and s.endswith(' -') else 'caption', chapter, root, frame)
        chapters.append(dict(chapter=chapter, owner=root, body_depth=bodydepth, name_depth=namedepth, lines=len(lines) - start))
    catalogue = next((p['id'] for p in owners[0] if p['name'] == 'menu_rabbit_present'))
    assert catalogue == 229
    for frame, stage, new in display_frames(owners[catalogue], removes[catalogue], []):
        if not 16 <= frame <= 27:
            continue
        desc, heading = (stage[300], stage[301])
        name = join_runs(texts[heading['id']])
        consumed.add(heading['id'])
        emit([desc], 'item', None, catalogue, frame, prefix='【' + name + '】')
        mapping[-1]['heading_id'] = heading['id']
    assert stats['item'] == 12
    unused = [t for t in d['texts'] if t['id'] not in consumed]
    stats['total_lines'] = len(lines)
    assert len(lines) == sum((stats[k] for k in ('message', 'choice', 'location_choice', 'title', 'caption', 'extra_title', 'item')))
    assert stats['location_groups'] == 12 and stats['extra_title'] == 3
    metadata.update(statistics=dict(stats), chapters=chapters, mapping=mapping, consumed_text_objects=len(d['texts']) - len(unused), excluded_text_objects=len(unused))
    return (lines, metadata, unused)

def extract(source, sevenzip):
    parsed, metadata = parse(source, sevenzip)
    lines, metadata, _ = render(parsed, metadata)
    return (lines, metadata)
