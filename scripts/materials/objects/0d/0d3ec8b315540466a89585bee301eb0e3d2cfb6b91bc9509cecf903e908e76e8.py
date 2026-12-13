"""Anicon Party: nested Flash 8 dialogue timelines and character profiles."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
from pathlib import Path
import re
import subprocess
from _lib.anicon_cat import join_runs, parse_swf, swf_data
VERSION = 'anicon-party-flash8-1'
MEMBERS = ('anicon-party.exe', 'anicon-party_data.swf')
CHAPTERS = (81, 82, 83, 84, 85)
CHOICES = {2082, 2083, 2084}
PROFILE_FRAMES = (10, 44, 82, 106, 161, 183, 221, 243, 262, 275, 300, 312, 327, 347, 372, 393, 400, 412, 421, 474, 481, 491, 504, 510, 520, 530, 540, 541)
NAME = re.compile('[A-Z? &]+:')

def source_files(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        prefix = '[PC-EN]Anicon - Animal Complex - Party'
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
    main = parse_swf(swf_data(files[MEMBERS[0]], True))
    gallery = parse_swf(swf_data(files[MEMBERS[1]]))
    assert len(main['texts']) == 1414 and main['edit_fields'] == 23
    assert len(gallery['texts']) == 4 and gallery['edit_fields'] == 0
    metadata = dict(version=VERSION, sources={k: dict(bytes=len(v), sha256=hashlib.sha256(v).hexdigest()) for k, v in files.items()}, main_text_objects=len(main['texts']), external_text_objects=len(gallery['texts']), main_edit_fields=main['edit_fields'], main_fonts=len(main['fonts']), external_fonts=len(gallery['fonts']))
    return (main, gallery, metadata)

def indexes(d):
    owners = collections.defaultdict(list)
    removes = collections.defaultdict(list)
    for p in d['placements']:
        owners[p['owner']].append(p)
    for p in d['removes']:
        removes[p['owner']].append(p)
    return ({t['id']: t for t in d['texts']}, owners, removes)

def frames(placements, removes):
    events = collections.defaultdict(list)
    for p in placements:
        events[p['frame']].append((p['offset'], True, p))
    for p in removes:
        events[p['frame']].append((p['offset'], False, p))
    stage = {}
    for frame, batch in sorted(events.items()):
        new = []
        for _, place, p in sorted(batch, key=lambda e: e[0]):
            if place:
                stage[p['depth']] = p
                new.append(p)
            else:
                stage.pop(p['depth'], None)
        yield (frame, stage, [p for p in new if stage.get(p['depth']) is p])

def render(d):
    texts, owners, removes = indexes(d)
    bases = {p['frame']: p['id'] for p in owners[0] if p['name'] == 'base'}
    assert tuple((bases[ch] for ch in CHAPTERS)) == (1932, 2348, 2645, 3129, 3227)
    lines, mapping, consumed = ([], [], set())
    stats = collections.Counter()
    chapterstats = []

    def emit(ps, kind, owner, frame, chapter=None, speaker='', prefix=''):
        line = ' '.join((join_runs(texts[p['id']]) for p in ps))
        if prefix:
            line = prefix + line
        if speaker:
            line = speaker + ' ' + line
        assert line and (not any((ord(c) < 32 for c in line)))
        lines.append(line)
        mapping.append(dict(line=len(lines), chapter=chapter, owner=owner, frame=frame, ids=[p['id'] for p in ps], offsets=[texts[p['id']]['offset'] for p in ps], kind=kind, speaker=speaker))
        consumed.update((p['id'] for p in ps))
        stats[kind] += 1
    for chapter in CHAPTERS:
        base = bases[chapter]
        child = [p for p in owners[base] if p['name'] == 'text']
        assert len(child) == 1 and child[0]['frame'] == 1
        owner = child[0]['id']
        stops = {a['frame'] for a in d['actions'] if a['owner'] == owner and 7 in a['ops']}
        events = []
        for frame, stage, new in frames(owners[owner], removes[owner]):
            placed = [p for p in new if p['id'] in texts]
            body = [p for p in placed if p['depth'] == 34]
            assert len(body) <= 1
            name = stage.get(35)
            speaker = texts[name['id']]['text'] if name and name['id'] in texts else ''
            assert not speaker or NAME.fullmatch(speaker)
            if body:
                assert frame in stops, (owner, frame, 'dialogue without Stop')
                if speaker:
                    consumed.add(name['id'])
                events.append((frame, 'message', body, speaker))
            choices = [p for p in placed if p['id'] in CHOICES]
            if choices:
                assert frame in stops and {p['id'] for p in choices} == CHOICES
                assert chapter in (82, 83, 84)
                for p in sorted(choices, key=lambda p: p['matrix']['ty']):
                    events.append((frame, 'choice', [p], ''))
                stats['choice_groups'] += 1
            for p in placed:
                if p['depth'] == 1:
                    events.append((frame, 'caption', [p], ''))
        cards = [p for p in owners[base] if p['id'] in texts]
        if chapter == 81:
            assert not cards
        else:
            assert len(cards) == 2 and {p['depth'] for p in cards} == {285, 286}
            assert len({p['frame'] for p in cards}) == 1
            events.append((cards[0]['frame'], 'chapter_card', sorted(cards, key=lambda p: p['matrix']['ty']), ''))
        start = len(lines)
        for frame, kind, ps, speaker in sorted(events, key=lambda e: e[0]):
            emit(ps, kind, base if kind == 'chapter_card' else owner, frame, chapter, speaker)
        chapterstats.append(dict(chapter=chapter, base=base, text_owner=owner, lines=len(lines) - start))
    assert stats['message'] == 1354 and stats['choice'] == 9
    assert stats['caption'] == 18 and stats['chapter_card'] == 4
    gallery = next((p['id'] for p in owners[0] if p['name'] == 'gallery'))
    assert gallery == 1721
    count = 0
    for frame, stage, new in frames(owners[gallery], removes[gallery]):
        if frame not in PROFILE_FRAMES:
            continue
        visible = [p for p in stage.values() if p['id'] in texts and p['depth'] >= 316]
        age = [p for p in visible if texts[p['id']]['text'].startswith('Age:')]
        assert len(age) == 1, (frame, age)
        title = [p for p in visible if re.fullmatch('[A-Z? ]+', texts[p['id']]['text']) and texts[p['id']]['text'] not in ('ANIMAL', 'HUMAN')]
        assert len(title) == 1, (frame, title)
        name = join_runs(texts[title[0]['id']])
        consumed.add(title[0]['id'])
        fields = [p for p in visible if p not in title and texts[p['id']]['text'] not in ('ANIMAL', 'HUMAN')]
        factual = [p for p in fields if texts[p['id']]['text'].startswith(('Age:', 'Trigger:', 'Incompatible:', 'Compatible:', 'Series:'))]
        descriptions = [p for p in fields if p not in factual]
        assert len(descriptions) <= 1, (frame, descriptions)
        factual.sort(key=lambda p: (p.get('matrix', {}).get('tx', 0), p.get('matrix', {}).get('ty', 0), p['depth']))
        emit(factual + descriptions, 'profile', gallery, frame, prefix='【' + name + '】')
        mapping[-1]['heading_id'] = title[0]['id']
        count += 1
    assert count == 28
    stats['total_lines'] = len(lines)
    assert len(lines) == sum((stats[k] for k in ('message', 'choice', 'caption', 'chapter_card', 'profile')))
    unused = [t for t in d['texts'] if t['id'] not in consumed]
    return (lines, dict(stats), mapping, chapterstats, unused)

def extract(source, sevenzip):
    main, gallery, metadata = parse(source, sevenzip)
    lines, stats, mapping, chapters, unused = render(main)
    metadata.update(statistics=stats, mapping=mapping, chapters=chapters, consumed_main_text_objects=len(main['texts']) - len(unused), excluded_main_text_objects=len(unused))
    return (lines, metadata)
