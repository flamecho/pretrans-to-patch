"""Dragon Essence: Flash 8 static dialogue, choices and reference pages."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
from pathlib import Path
import re
import struct
from _lib.anicon_cat import join_runs, matrix, parse_swf, swf_data
from _lib.anicon_party import indexes
from _lib.anicon_rabbit import display_frames
from _lib.bois_hosi import edit_text, tags
from pnm_pc_extract import read_actions
from swf_definetext_text import BR
VERSION = 'dragon-essence-flash8-1'
MEMBERS = ('dragon_first.exe', 'dragon_first_data.swf')
CHAPTERS = ((1, 1781, 'episode_00'), (1, 1833, 'opening'), (0, 732, 'episode_01'), (0, 1829, 'episode_02'), (0, 2835, 'episode_03'), (0, 4283, 'episode_04'), (0, 5741, 'episode_05'), (0, 7157, 'episode_06'), (0, 8667, 'episode_07'), (1, 4154, 'epilogue'), (1, 4503, 'side'))
BODY_POSITION = (-3760, 3940)
BOOK_POSITION = (-5460, -2760)
BOOK_IDS = {1073, 1074, 2372, 2373, 2895, 2896}
ITEM_IDS = (37, 40, 41, 50, 54, 57, 63, 67, 76)
PROFILE_FRAMES = (5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35, 38, 41)

def parse(source):
    source = Path(source)
    if source.is_file():
        source = source.parent
    files = {}
    for name in MEMBERS:
        paths = list(source.rglob(name))
        assert len(paths) == 1, (name, len(paths))
        files[name] = paths[0].read_bytes()
    parsed, resources = ({}, {})
    for i, name in enumerate(MEMBERS):
        data = swf_data(files[name], i == 0)
        d = parse_swf(data)
        start = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
        ts = list(tags(data, start, len(data)))
        d['moves'] = []
        byoffset = {p['offset']: p for p in d['placements']}
        editfields, urls, function_count, long_constants = ([], [], 0, [])
        for code, pos, size, owner, frame in ts:
            if code == 26:
                flags = data[pos]
                if flags & 2:
                    p = byoffset[pos]
                    p['move'] = bool(flags & 1)
                    if flags & 4:
                        p['matrix'] = matrix(BR(data, pos + 5))
                else:
                    event = dict(owner=owner, frame=frame, depth=struct.unpack_from('<H', data, pos + 1)[0], offset=pos)
                    if flags & 4:
                        event['matrix'] = matrix(BR(data, pos + 3))
                    d['moves'].append(event)
            elif code == 37:
                editfields.append(edit_text(data, pos, size))
            elif code == 12:
                for _, op, value in read_actions(data[pos:pos + size]):
                    if op == 131:
                        url, target, tail = value.split(b'\x00')
                        assert not tail
                        urls.append(dict(owner=owner, frame=frame, url=url.decode('utf-8'), target=target.decode('utf-8')))
                    if op in (155, 142):
                        function_count += 1
                    if op in (136, 150):
                        long_constants.extend((s for s in value if isinstance(s, str) and len(s) > 90))
        assert not function_count, 'function bodies require separate text audit'
        assert not long_constants, 'dynamic prose requires display-call classification'
        assert all((not e['text'] for e in editfields))
        parsed[name] = d
        resources[name] = dict(text_objects=len(d['texts']), fonts=len(d['fonts']), edit_fields=len(editfields), edit_variables=[e['variable'] for e in editfields], tag_counts=d['tag_counts'], loading_calls=urls, function_bodies=function_count, long_action_constants=len(long_constants))
    assert [len(parsed[n]['texts']) for n in MEMBERS] == [7092, 1584]
    assert [parsed[n]['edit_fields'] for n in MEMBERS] == [0, 71]
    mainroots = {(p['frame'], p['id']) for p in parsed[MEMBERS[0]]['placements'] if p['owner'] == 0 and p['name'] == 'base'}
    assert mainroots == {(96, 732), (97, 1829), (98, 2835), (99, 4283), (100, 5741), (101, 7157), (102, 8667), (103, 8668)}
    metadata = dict(version=VERSION, sources={n: dict(bytes=len(v), sha256=hashlib.sha256(v).hexdigest()) for n, v in files.items()}, resources=resources)
    return (parsed, metadata)

def article(text):
    """Use the heading baseline, preserving all subsequent English spacing."""
    runs = text['runs']
    y = runs[0]['y']
    split = next((i for i, r in enumerate(runs) if r['y'] != y))
    heading = join_runs(dict(runs=runs[:split]))
    body = join_runs(dict(runs=runs[split:]))
    assert heading and body
    return '【' + heading + '】' + body

def render(parsed, metadata):
    index = {n: indexes(d) for n, d in parsed.items()}
    lines, mapping, chapters = ([], [], [])
    stats = collections.Counter()
    consumed = {n: set() for n in MEMBERS}
    classified_placements = {n: set() for n in MEMBERS}
    exclusions = collections.Counter()
    articles = []

    def emit(source, owner, frame, ps, kind, chapter, text=None):
        tx = index[source][0]
        line = text if text is not None else ' '.join((join_runs(tx[p['id']]) for p in ps))
        assert line and (not any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or c == '�' for c in line)))
        lines.append(line)
        mapping.append(dict(line=len(lines), source=source, owner=owner, frame=frame, chapter=chapter, kind=kind, ids=[p['id'] for p in ps], offsets=[tx[p['id']]['offset'] for p in ps], placement_offsets=[p['offset'] for p in ps]))
        consumed[source].update((p['id'] for p in ps))
        stats[kind] += 1
    for source_index, owner, chapter in CHAPTERS:
        source = MEMBERS[source_index]
        d = parsed[source]
        texts, owners, removes = index[source]
        stops = {a['frame'] for a in d['actions'] if a['owner'] == owner and 7 in a['ops']}
        moves = [p for p in d['moves'] if p['owner'] == owner]
        start = len(lines)
        for frame, stage, new in display_frames(owners[owner], removes[owner], moves):
            ps = [p for p in new if p['id'] in texts]
            if not ps:
                continue
            classified_placements[source].update((p['offset'] for p in ps))
            positions = {(p['matrix']['tx'], p['matrix']['ty']) for p in ps}
            if chapter == 'opening':
                emit(source, owner, frame, ps, 'opening_caption', chapter)
                continue
            if chapter == 'episode_00' and frame == 10:
                assert {p['id'] for p in ps} == {1513, 27, 28, 29}
                exclusions['initial_help_placements'] += len(ps)
                continue
            if owner == 4283 and frame == 3226:
                assert len(ps) == 9 and {p['id'] for p in ps} == set(range(3634, 3641))
                exclusions['shopping_ui_placements'] += len(ps)
                continue
            if any((p['id'] in BOOK_IDS for p in ps)):
                book = [p for p in ps if p['id'] in BOOK_IDS]
                assert len(book) == 1 and frame in stops
                articles.append((source, owner, frame, book))
                consumed[source].add(book[0]['id'])
                exclusions['book_close_placements'] += len(ps) - 1
                continue
            if len(ps) > 1 and frame in stops:
                assert 2 <= len(ps) <= 3 and all((p['matrix']['tx'] == -9319 for p in ps))
                assert all((p['matrix']['ty'] in (-1510, -860, -210, 440, 1090) for p in ps))
                visible = [p for p in stage.values() if p['id'] in texts]
                assert {p['id'] for p in visible} == {p['id'] for p in ps}
                for p in sorted(visible, key=lambda p: (p['matrix']['ty'], p['depth'])):
                    emit(source, owner, frame, [p], 'choice', chapter)
                stats['choice_groups'] += 1
                continue
            if len(ps) > 1:
                if chapter.startswith('episode_'):
                    assert len(ps) == 4 and {p['depth'] for p in ps} == {13, 14, 15, 16}
                    p = next((p for p in ps if p['depth'] == 16))
                    assert re.fullmatch('- END OF EPISODE [1-6] -', join_runs(texts[p['id']]))
                    emit(source, owner, frame, [p], 'chapter_end', chapter)
                    exclusions['chapter_navigation_placements'] += 3
                else:
                    assert chapter in ('epilogue', 'side') and len(ps) == 3
                    title = [p for p in ps if p['depth'] in (11, 12)]
                    assert len(title) == 2
                    line = ' '.join((join_runs(texts[p['id']]) for p in sorted(title, key=lambda p: p['matrix']['ty'])))
                    if mapping and mapping[-1]['source'] == source and (mapping[-1]['owner'] == owner) and (mapping[-1]['kind'] == 'ending_card') and (lines[-1] == line):
                        exclusions['ending_card_reposition_placements'] += len(ps)
                    else:
                        emit(source, owner, frame, sorted(title, key=lambda p: p['matrix']['ty']), 'ending_card', chapter)
                        exclusions['ending_navigation_placements'] += 1
                continue
            assert len(ps) == 1
            p = ps[0]
            s = join_runs(texts[p['id']])
            if frame in stops:
                assert positions == {BODY_POSITION}, (source, owner, frame, s, positions)
                emit(source, owner, frame, ps, 'message', chapter)
            elif chapter == 'epilogue' and frame == 10:
                assert p['id'] == 3730
                exclusions['route_dispatch_caption_placements'] += 1
            elif chapter == 'epilogue' and p['depth'] == 4:
                assert s in ('T', 'TH', 'THE', 'THE E', 'THE EN', 'THE END')
                if mapping and mapping[-1]['source'] == source and (mapping[-1]['owner'] == owner) and (mapping[-1]['kind'] == 'typed_ending') and (mapping[-1]['frame'] == frame - 1):
                    assert s.startswith(lines[-1])
                    lines[-1] = s
                    mapping[-1]['frame'] = frame
                    mapping[-1]['ids'].append(p['id'])
                    mapping[-1]['offsets'].append(texts[p['id']]['offset'])
                    mapping[-1]['placement_offsets'].append(p['offset'])
                    consumed[source].add(p['id'])
                    stats['typed_animation_intermediate_placements'] += 1
                else:
                    emit(source, owner, frame, ps, 'typed_ending', chapter)
            else:
                assert p['depth'] in (1, 3), (source, owner, frame, s, p['depth'])
                emit(source, owner, frame, ps, 'title' if p['depth'] == 3 else 'caption', chapter)
        chapters.append(dict(chapter=chapter, source=source, owner=owner, lines=len(lines) - start))
    source = MEMBERS[1]
    d = parsed[source]
    texts, owners, removes = index[source]
    stages = {f: dict(stage) for f, stage, _ in display_frames(owners[2690], removes[2690], [p for p in d['moves'] if p['owner'] == 2690])}
    for frame in PROFILE_FRAMES:
        visible = [p for p in stages[frame].values() if p['id'] in texts]
        facts = [p for p in visible if join_runs(texts[p['id']]).startswith('Age:')]
        assert len(facts) == 1
        fact = facts[0]
        heading = next((p for p in visible if p['depth'] == fact['depth'] + 1))
        name = join_runs(texts[heading['id']])
        consumed[source].add(heading['id'])
        emit(source, 2690, frame, [heading, fact], 'profile', 'references', text='【' + name + '】' + join_runs(texts[fact['id']]))
        notes = [p for p in stages[frame + 1].values() if p['id'] in texts and p['depth'] == fact['depth']]
        assert len(notes) == 1
        marker = stages[frame + 1][heading['depth']]
        assert join_runs(texts[marker['id']]) == 'NOTE:'
        emit(source, 2690, frame + 1, [notes[0], marker], 'profile_note', 'references', text='【' + name + '】NOTE: ' + join_runs(texts[notes[0]['id']]))
    for cid in ITEM_IDS:
        p = next((p for p in owners[77] if p['id'] == cid))
        emit(source, 77, p['frame'], [p], 'item', 'references', text=article(texts[cid]))
    for source, owner, frame, ps in articles:
        emit(source, owner, frame, ps, 'book', 'references', text=article(index[source][0][ps[0]['id']]))
    storyowners = {name: {owner for i, owner, _ in CHAPTERS if MEMBERS[i] == name} for name in MEMBERS}
    coverage = {}
    for source, d in parsed.items():
        texts, owners, _ = index[source]
        storyplacements = [p for p in d['placements'] if p['owner'] in storyowners[source] and p['id'] in texts]
        assert {p['offset'] for p in storyplacements} == classified_placements[source]
        placedids = {p['id'] for p in d['placements']}
        buttonids = {r['id'] for b in d['buttons'] for r in b['refs']}
        assert set(texts) <= placedids | buttonids
        excluded = [t for t in d['texts'] if t['id'] not in consumed[source]]
        categories = collections.Counter()
        for t in excluded:
            uses = [p for p in d['placements'] if p['id'] == t['id']]
            if any((p['owner'] in storyowners[source] for p in uses)):
                category = 'story_system_fields'
            elif source == MEMBERS[0]:
                assert all((p['owner'] == 0 or join_runs(t) == 'ACHIEVEMENT UNLOCKED' or p['owner'] == 3556 for p in uses))
                category = 'projector_menu_achievement_money'
            elif any((p['owner'] == 3729 for p in uses)):
                category = 'ending_credits'
            elif any((p['owner'] == 1347 for p in uses)):
                category = 'gallery_menu_production_notes_password'
            elif any((p['owner'] == 2690 for p in uses)):
                assert all((join_runs(t) in ('RETURN', 'BONUS', 'EXTRA', 'MUSIC', 'IMAGE', 'ACHIEVEMENT') or len(join_runs(t)) < 35 for p in uses if p['owner'] == 2690))
                category = 'gallery_navigation'
            else:
                category = 'system_menu_counters_minigame_ui'
            categories[category] += 1
        coverage[source] = dict(text_objects=len(texts), consumed_text_objects=len(consumed[source]), excluded_text_objects=len(excluded), excluded_categories=dict(categories), story_text_placements=len(storyplacements), classified_story_placements=len(classified_placements[source]))
    stats['total_lines'] = len(lines)
    assert len(lines) == sum((stats[k] for k in ('opening_caption', 'choice', 'chapter_end', 'ending_card', 'message', 'typed_ending', 'title', 'caption', 'profile', 'profile_note', 'item', 'book')))
    assert stats['message'] == 9281 and stats['profile'] == stats['profile_note'] == 13
    assert stats['item'] == 9 and stats['book'] == 6 and (stats['typed_ending'] == 4)
    assert all((lines[m['line'] - 1] == 'THE END' for m in mapping if m['kind'] == 'typed_ending'))
    assert len(mapping) == len(lines) and [m['line'] for m in mapping] == list(range(1, len(lines) + 1))
    metadata.update(statistics=dict(stats), exclusions=dict(exclusions), coverage=coverage, chapters=chapters, mapping=mapping)
    return (lines, metadata)

def extract(source):
    return render(*parse(source))
