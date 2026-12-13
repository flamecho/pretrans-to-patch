"""Voices from the Sea Plus: nested Flash 8 messages and visible profiles."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from _lib.anicon_cat import swf_data
from _lib.anicon_rabbit import display_frames
from _lib.phantom_seeds import parse
VERSION = 'voices-sea-plus-flash8-1'
MEMBER = '[PC-EN]Voices from the Sea - Plus\\voices_plus.exe'
CHAPTERS = (83, 84, 85, 86, 87, 88, 89, 90, 71, 73, 75, 77, 79, 81)
TEXT_OWNERS = (1885, 2174, 2419, 2674, 2933, 3179, 3488, 3734, 1223, 1288, 1335, 1420, 1608, 1765)
PAGE_GROUPS = {1885: ((362, 363, 364),), 2419: ((614, 615),), 3179: ((321, 322, 323), (442, 443, 444)), 1765: ((259, 260, 261),)}
NAME = re.compile('[A-Z?]+:')

def render(d):
    assert len(d['texts']) == 2252 and len(d['edits']) == 94
    assert d['root_frames'] == 90
    assert d['action_audit'] == dict(frame=32483, operations=139898, button=764, clip=88)
    assert all((not e['text'] for e in d['edits']))
    assert not any((' ' in s for a in d['actions'] for s in a['strings']))
    texts = {t['id']: t for t in d['texts']}
    pidx, ridx, midx, aidx = (collections.defaultdict(list) for _ in range(4))
    for key, index in (('placements', pidx), ('removes', ridx), ('moves', midx), ('actions', aidx)):
        for p in d[key]:
            index[p['owner']].append(p)
    roots = {p['frame']: p['id'] for p in pidx[0] if p.get('name') == 'base'}
    owners = []
    for chapter in CHAPTERS:
        children = [p['id'] for p in pidx[roots[chapter]] if p.get('name') == 'text']
        assert len(children) == 1
        owners.append(children[0])
    assert tuple(owners) == TEXT_OWNERS
    lines, mapping, pages, chapters = ([], [], [], [])
    stats = collections.Counter()
    classes = {}
    uses = collections.defaultdict(set)

    def mark(p, kind):
        classes[p['offset']] = kind
        uses[p['id']].add(kind)

    def emit(owner, frame, ps, kind, value=None, speaker=''):
        value = ' '.join((texts[p['id']]['text'] for p in ps)) if value is None else value
        assert value and (not any((ord(c) < 32 for c in value)))
        assert '�' not in value and (not any((57344 <= ord(c) <= 63743 for c in value)))
        if speaker:
            value = speaker + ' ' + value
        lines.append(value)
        mapping.append(dict(line=len(lines), owner=owner, frame=frame, kind=kind, speaker=speaker, sources=[dict(id=p['id'], frame=p['frame'], offset=p['offset']) for p in ps]))
        stats[kind] += 1
        for p in ps:
            mark(p, kind)
        return len(lines)
    for chapter, owner in zip(CHAPTERS, owners):
        before = stats.copy()
        stops = {a['frame'] for a in aidx[owner] if a['kind'] == 'frame' and any((v['op'] == 7 for v in a['ops']))}
        pending = {}
        groups = PAGE_GROUPS.get(owner, ())
        for frame, stage, new in display_frames(pidx[owner], ridx[owner], midx[owner]):
            static = [p for p in new if p['id'] in texts]
            cards = [p for p in static if p['depth'] in (1, 2)]
            if len(cards) == 2 and all((p['matrix']['ty'] > 0 for p in cards)):
                cards.sort(key=lambda p: p['matrix']['ty'])
                assert cards[0]['depth'] == 2 and cards[1]['depth'] == 1
                emit(owner, frame, cards, 'chapter_card')
            for p in static:
                cid, dep = (p['id'], p['depth'])
                if dep == 27:
                    stats['primary_source_records'] += 1
                    assert frame in stops
                    label = stage.get(28)
                    speaker = texts[label['id']]['text'] if label and label['id'] in texts and NAME.fullmatch(texts[label['id']]['text']) else ''
                    if speaker:
                        assert p['matrix']['ty'] - label['matrix']['ty'] == 900 and p['matrix']['ty'] in (4940, 5040), (owner, frame, p, label)
                        mark(label, 'nameplate')
                    group = next((g for g in groups if frame in g), None)
                    if group:
                        pending[frame] = (p, speaker)
                        if frame != group[-1]:
                            continue
                        ps = [pending[f][0] for f in group]
                        speakers = [pending[f][1] for f in group]
                        assert len(set(speakers)) == 1
                        assert all((f in stops for f in group))
                        assert len({tuple((v['matrix'][k] for k in ('tx', 'ty', 'sx'))) for v in ps}) == 1
                        if owner == 1885:
                            assert [v['matrix']['sy'] for v in ps] == [65547 / 65536, 65558 / 65536, 65458 / 65536]
                        else:
                            assert len({v['matrix']['sy'] for v in ps}) == 1
                        first_run = texts[ps[0]['id']]['runs'][0]
                        previous = ''
                        segments = []
                        for f, src in zip(group, ps):
                            t = texts[src['id']]
                            assert t['text'].startswith(previous) and len(t['text']) > len(previous)
                            assert all((t['runs'][0][k] == first_run[k] for k in ('x', 'y', 'font', 'height')))
                            delta = t['text'][len(previous):]
                            segments.append(emit(owner, f, [src], 'message', delta.lstrip(' ') if previous else delta, speakers[0]))
                            previous = t['text']
                        merged_value = (speakers[0] + ' ' if speakers[0] else '') + previous
                        merged = emit(owner, frame, ps, 'merged_page', merged_value)
                        pages.append(dict(segments=segments, merged=merged, merged_text=merged_value, source=dict(owner=owner, frames=list(group), ids=[p['id'] for p in ps])))
                    else:
                        emit(owner, frame, [p], 'message', speaker=speaker)
                elif dep in (7, 8):
                    if any((v['depth'] == 7 for v in static)) and dep == 7:
                        assert frame in stops
                        opts = [v for v in stage.values() if v['depth'] in (7, 8) and v['id'] in texts]
                        opts.sort(key=lambda v: (v['matrix']['ty'], v['matrix']['tx']))
                        assert len(opts) == 2
                        for v in opts:
                            emit(owner, frame, [v], 'choice')
                        stats['choice_groups'] += 1
                elif dep in (1, 2):
                    if p in cards and len(cards) == 2:
                        continue
                    if cid in (1163, 3718):
                        mark(p, 'excluded: copyright / completion thanks')
                    else:
                        assert dep == 1
                        emit(owner, frame, [p], 'caption')
                elif dep == 28:
                    if NAME.fullmatch(texts[cid]['text']):
                        mark(p, 'nameplate')
                    else:
                        assert cid in (2069, 3413)
                        mark(p, 'excluded: item acquisition banner')
                elif dep == 4:
                    assert owner == 3734 and cid == 1164
                    emit(owner, frame, [p], 'ending_title')
                elif dep in (33, 34, 36, 37, 38):
                    assert cid in (1193, 1264)
                    mark(p, 'excluded: hide message button')
                elif dep in (55, 56, 57, 59, 60, 62, 63, 64, 65, 66) or 73 <= dep <= 82:
                    mark(p, 'excluded: help / unlock / weather evaluation / credits / HUD')
                else:
                    raise AssertionError(('unknown narrative placement', owner, frame, p, texts[cid]['text']))
        chapters.append(dict(root_frame=chapter, base=roots[chapter], owner=owner, frames=d['sprites'][owner], statistics=dict(stats - before)))
    clone = [p for p in pidx[1302] if p['id'] in texts]
    assert len(clone) == 1 and (clone[0]['frame'], clone[0]['id']) == (206, 1276)
    original = next((p for p in pidx[1288] if p['frame'] == 206 and p['id'] == 1276))
    assert clone[0]['matrix'] == original['matrix']
    mark(clone[0], 'excluded: synchronized foreground clone')
    profile_ids = {624, 630, 720, 750, 754}
    seen = set()
    for frame, stage, new in display_frames(pidx[819], ridx[819], midx[819]):
        for p in new:
            if p['id'] in profile_ids:
                assert p['id'] not in seen
                seen.add(p['id'])
                heading = stage[294]
                title_runs = texts[heading['id']]['runs']
                assert title_runs[0]['height'] == 660 and title_runs[1]['text'].startswith('     VOICE:')
                title = title_runs[0]['text']
                emit(819, frame, [heading, p], 'profile', '【' + title + '】' + texts[p['id']]['text'])
            elif p['id'] == 817:
                heading = next((v for v in stage.values() if v['id'] == 818))
                emit(819, frame, [heading, p], 'author_note', texts[heading['id']]['text'] + ' ' + texts[p['id']]['text'])
            elif p['id'] in texts and p['offset'] not in classes:
                mark(p, 'excluded: gallery navigation / actor credits')
    assert seen == profile_ids
    for p in d['placements']:
        if p['id'] not in texts or p['offset'] in classes:
            continue
        assert p['owner'] not in owners, ('unconsumed narrative', p)
        mark(p, 'excluded: loading / menu / inventory / save / music / opening cast introduction')
    unknown = []
    refs = {r['id'] for b in d['buttons'] for r in b['refs']}
    for cid, t in texts.items():
        if cid in uses:
            continue
        if cid in refs:
            uses[cid].add('excluded: button states')
        else:
            unknown.append(dict(id=cid, text=t['text'], owner=t['owner'], frame=t['frame']))
    assert not unknown, unknown
    included = {cid for cid, kinds in uses.items() if any((not k.startswith('excluded:') and k != 'nameplate' for k in kinds))}
    assert stats['primary_source_records'] == 2187
    assert stats['choice'] == 60 and stats['choice_groups'] == 30 and (len(pages) == 5)
    assert stats['chapter_card'] == 13 and stats['profile'] == 5 and (stats['author_note'] == 1)
    stats.update(total_lines=len(lines), multi_segment_pages=len(pages))
    return (lines, dict(statistics=dict(stats), chapters=chapters, layout=dict(pages=pages), mapping=mapping, text_classifications={k: sorted(v) for k, v in uses.items()}, placement_classifications=classes, unique_included_static_objects=len(included), excluded_static_objects=len(texts) - len(included), unclassified_static_objects=0, dynamic_field_classification='94 empty initial UI fields; action strings contain no prose'))

def extract(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        raw = subprocess.run([str(sevenzip), 'e', '-so', '-y', str(source), MEMBER], capture_output=True, check=True).stdout
        assert raw[:2] == b'MZ', 'voices_plus.exe archive member missing'
        projector = True
    elif source.is_dir():
        paths = list(source.rglob('voices_plus.exe'))
        assert len(paths) == 1
        raw = paths[0].read_bytes()
        projector = True
    else:
        raw = source.read_bytes()
        projector = source.suffix.lower() == '.exe'
    data = swf_data(raw, projector)
    d = parse(data)
    lines, summary = render(d)
    summary.update(version=VERSION, source_bytes=len(raw), source_sha256=hashlib.sha256(raw).hexdigest(), swf_bytes=len(data), swf_version=data[3], root_frames=d['root_frames'], fonts={k: dict(name=v['name'], flags=v['flags'], glyphs=len(v['chars'])) for k, v in d['fonts'].items()}, tag_counts=d['tag_counts'], action_audit=d['action_audit'])
    if projector:
        packed, = struct.unpack_from('<I', raw, len(raw) - 4)
        summary.update(swf_offset=len(raw) - 8 - packed, swf_packed_bytes=packed)
    return (lines, summary)
