"""Train of Afterlife 2.0: Flash 8 timelines, click additions and story menus."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from _lib.anicon_cat import swf_data
from _lib.anicon_rabbit import display_frames
from _lib.phantom_seeds import parse
VERSION = 'train-afterlife-flash8-1'
MENU_OWNERS = {'choice_06': 264, 'choice_07': 234, 'choice_08': 221, 'choice_09': 195, 'choice_map': 275}
PAGE_GROUPS = ((31, 32), (34, 35), (37, 38), (278, 279), tuple(range(1728, 1732)), tuple(range(1741, 1745)), tuple(range(4106, 4109)), (5720, 5721), (7453, 7454), (9467, 9468), tuple(range(10717, 10720)))
PHASES = (885, 1135, 1405, 1959, 2171, 2387, 2550, 2729, 2904, 3086, 3255)

def menu_calls(action):
    """Read literal menu gotoAndStop calls inside bounded AVM1 With scopes.

    Both conditional arms are retained; nested `choice` is the invisible
    event-state indicator, rather than a second visible choice caption.
    """
    scopes = []
    ops = action['ops']
    calls = []
    for i, op in enumerate(ops):
        while scopes and op['offset'] >= scopes[-1][0]:
            scopes.pop()
        if op['op'] == 148:
            raw = bytes.fromhex(op['value']['hex'])
            assert len(raw) == 2
            name = None
            if i >= 2 and ops[i - 1]['op'] in (28, 78) and (ops[i - 2]['op'] == 150):
                vals = ops[i - 2]['value']
                if len(vals) == 1 and isinstance(vals[0], str):
                    name = vals[0]
            scopes.append((op['offset'] + 5 + struct.unpack('<H', raw)[0], name))
        if op['op'] == 150 and isinstance(op['value'], list):
            vals = op['value']
            if len(vals) == 3 and isinstance(vals[0], int) and (vals[1:] == [1, 'gotoAndStop']):
                if scopes and scopes[-1][1] in MENU_OWNERS:
                    calls.append((scopes[-1][1], vals[0]))
    return calls

def render(d):
    assert len(d['texts']) == 2374 and len(d['edits']) == 55
    assert d['root_frames'] == 84 and d['sprites'][2304] == 11380
    assert d['sprites'][3087] == 820 and d['sprites'][3334] == 155
    assert d['action_audit'] == dict(frame=26187, operations=156429, clip=115, button=406)
    texts = {t['id']: t for t in d['texts']}
    pidx, ridx, midx, aidx = (collections.defaultdict(list) for _ in range(4))
    for key, index in (('placements', pidx), ('removes', ridx), ('moves', midx), ('actions', aidx)):
        for p in d[key]:
            index[p['owner']].append(p)
    assert not any((' ' in s and len(s) > 10 for a in d['actions'] for s in a['strings']))
    assert [e['id'] for e in d['edits'] if e['text']] == [2310]
    assert {(p['frame'], p['id']) for p in pidx[0] if p.get('name') == 'base'} == {(67, 2304), (81, 3087), (82, 3334)}
    lines, mapping, pages = ([], [], [])
    stats = collections.Counter()
    uses = collections.defaultdict(set)
    placement_classes = {}

    def mark(p, kind):
        placement_classes[p['offset']] = kind
        uses[p['id']].add(kind)

    def emit(owner, frame, ps, kind, value=None):
        value = ' '.join((texts[p['id']]['text'] for p in ps)) if value is None else value
        assert value and (not any((ord(c) < 32 for c in value)))
        assert '�' not in value and (not any((57344 <= ord(c) <= 63743 for c in value)))
        lines.append(value)
        mapping.append(dict(line=len(lines), owner=owner, frame=frame, kind=kind, sources=[dict(id=p['id'], frame=p['frame'], offset=p['offset']) for p in ps]))
        stats[kind] += 1
        for p in ps:
            mark(p, kind)
        return len(lines)

    def menu(owner, frame, states):
        snapshots = {}
        last = {}
        for f, stage, new in display_frames(pidx[owner], ridx[owner], midx[owner]):
            last = dict(stage)
            snapshots[f] = last
        signatures = set()
        for state in sorted(set(states)):
            candidates = [f for f in snapshots if f <= state]
            assert candidates
            opts = [p for p in snapshots[max(candidates)].values() if p['id'] in texts]
            opts.sort(key=lambda p: (p['matrix']['ty'], p['matrix']['tx']))
            signature = tuple(((p['id'], p['offset']) for p in opts))
            if signature in signatures:
                continue
            signatures.add(signature)
            for p in opts:
                emit(owner, frame, [p], 'navigation_choice')
            stats['navigation_groups'] += 1
    phase_calls = collections.defaultdict(lambda: collections.defaultdict(list))
    for a in aidx[2304]:
        if a['kind'] == 'frame' and a['frame'] in PHASES:
            for name, state in menu_calls(a):
                phase_calls[a['frame']][MENU_OWNERS[name]].append(state)
    assert set(phase_calls) == set(PHASES)
    group_frames = {f for g in PAGE_GROUPS for f in g}
    pending = {}
    stopframes = {a['frame'] for a in aidx[2304] if a['kind'] == 'frame' and any((v['op'] == 7 for v in a['ops']))}
    direct_choices = 0
    primary_records = 0
    for frame, stage, new in display_frames(pidx[2304], ridx[2304], midx[2304]):
        static = [p for p in new if p['id'] in texts]
        static.sort(key=lambda p: (p['depth'] not in (44, 45), p['offset']))
        if any((p['depth'] in (49, 50, 53, 54, 55) for p in static)):
            assert frame in stopframes
            opts = [p for p in stage.values() if p['id'] in texts and p['depth'] in (49, 50, 53, 54, 55)]
            opts.sort(key=lambda p: (p['matrix']['ty'], p['matrix']['tx']))
            assert len(opts) in (2, 3)
            for p in opts:
                emit(2304, frame, [p], 'choice')
            stats['choice_groups'] += 1
            direct_choices += 1
            continue
        for p in static:
            cid, dep = (p['id'], p['depth'])
            if dep in (44, 45):
                primary_records += 1
                if frame in group_frames:
                    pending[frame] = p
                    group = next((g for g in PAGE_GROUPS if frame in g))
                    if frame != group[-1]:
                        continue
                    assert all((f in stopframes for f in group))
                    ps = [pending[f] for f in group]
                    assert len({(v['depth'], json.dumps(v['matrix'], sort_keys=True)) for v in ps}) == 1
                    first = texts[ps[0]['id']]
                    first_run = first['runs'][0]
                    speaker = first_run['text'] if first_run['font'] == 2 and first_run['text'].endswith(':') else ''
                    previous = ''
                    segment_rows = []
                    for f, src in zip(group, ps):
                        t = texts[src['id']]
                        assert t['text'].startswith(previous) and len(t['text']) > len(previous)
                        assert all((t['runs'][0][k] == first_run[k] for k in ('x', 'y', 'height', 'font')))
                        delta = t['text'][len(previous):]
                        value = speaker + ' ' + delta.lstrip(' ') if previous and speaker else delta.lstrip(' ') if previous else delta
                        segment_rows.append(emit(2304, f, [src], 'message', value))
                        previous = t['text']
                    merged = emit(2304, frame, ps, 'merged_page', previous)
                    pages.append(dict(segments=segment_rows, merged=merged, merged_text=previous, source=dict(owner=2304, frames=list(group), ids=[v['id'] for v in ps])))
                else:
                    emit(2304, frame, [p], 'message')
            elif dep == 1:
                if cid in (1226, 1227):
                    mark(p, 'excluded: production copyright / closing thanks')
                else:
                    emit(2304, frame, [p], 'chapter' if frame in PHASES or frame == 3724 else 'caption')
            elif dep == 2:
                assert cid == 1225
                emit(2304, frame, [p], 'title_card')
            elif dep == 8:
                emit(2304, frame, [p], 'card_caption')
            elif texts[cid]['text'].startswith('ENDING ') and ' Director:' in texts[cid]['text']:
                emit(2304, frame, [p], 'ending_title', texts[cid]['text'].split(' Director:', 1)[0])
            elif dep in (7, 3, 4, 12, 13, 14, 15, 16, 17, 18, 19, 20, 140, 213, 145, 146, 151, 152, 157, 158, 163, 164, 169, 170, 175, 176, 181, 182, 187, 188, 193, 194, 199, 200, 205, 206, 211, 212):
                mark(p, 'excluded: card credits / navigation / password / completion UI')
            else:
                raise AssertionError(('unknown story placement', frame, p, texts[cid]['text']))
        if frame in (385, 465, 529, 593, 657):
            menu({385: 275, 465: 264, 529: 234, 593: 221, 657: 195}[frame], frame, [1])
        if frame in phase_calls:
            for owner, states in phase_calls[frame].items():
                menu(owner, frame, states)
        if frame in (3435, 9933):
            cards = [p for p in pidx[169] if p['id'] in texts and p['id'] != 110]
            cards.sort(key=lambda p: (p['matrix']['ty'], p['matrix']['tx']))
            assert len(cards) == 12
            for p in cards:
                emit(169, frame, [p], 'card_choice')
            stats['card_choice_groups'] += 1
    assert primary_records == 2114
    assert direct_choices == 21 and len(pages) == 11
    side_primary = 0
    for frame, stage, new in display_frames(pidx[3087], ridx[3087], midx[3087]):
        static = [p for p in new if p['id'] in texts]
        static.sort(key=lambda p: (p['depth'] not in (4, 6, 8, 9), p['offset']))
        for p in static:
            cid, dep = (p['id'], p['depth'])
            if dep in (4, 6, 8, 9) and cid not in (1225, 3083):
                emit(3087, frame, [p], 'side_message')
                side_primary += 1
            elif dep == 1:
                emit(3087, frame, [p], 'side_title' if cid == 2891 else 'side_caption')
            elif dep == 2 and cid == 1225:
                emit(3087, frame, [p], 'side_title')
            elif cid == 3085:
                emit(3087, frame, [p], 'side_ending_title', texts[cid]['text'].split(' Director:', 1)[0])
            else:
                mark(p, 'excluded: title reposition / password / ending navigation')
    assert side_primary == 195
    for frame, stage, new in display_frames(pidx[3334], ridx[3334], midx[3334]):
        for p in new:
            cid = p['id']
            if cid in (3267, 3270, 3271, 3272, 3273, 3274):
                emit(3334, frame, [p], 'profile')
            elif cid in (3332, 3333):
                emit(3334, frame, [p], 'author_note')
            elif cid in texts:
                mark(p, 'excluded: gallery navigation / card artwork repeated in gallery')
    assert stats['profile'] == 6 and stats['author_note'] == 2
    missing_menu = [p for owner in MENU_OWNERS.values() for p in pidx[owner] if p['id'] in texts and p['offset'] not in placement_classes]
    covered_menu_ids = {p['id'] for owner in MENU_OWNERS.values() for p in pidx[owner] if p['offset'] in placement_classes}
    unresolved = [p for p in missing_menu if p['id'] not in covered_menu_ids]
    assert not unresolved, [(p['owner'], p['frame'], p['id'], texts[p['id']]['text']) for p in unresolved]
    for p in missing_menu:
        mark(p, 'excluded: menu source restoration already covered by visible snapshots')
    for p in d['placements']:
        if p['id'] not in texts or p['offset'] in placement_classes:
            continue
        assert p['owner'] not in (2304, 3087, 3334), ('unconsumed narrative', p)
        mark(p, 'excluded: loading / title menu / help / save / sound / ending and gallery navigation')
    button_only = []
    for cid, t in texts.items():
        if cid in uses:
            continue
        refs = [b['id'] for b in d['buttons'] if any((r['id'] == cid for r in b['refs']))]
        assert refs and len(t['text']) <= 35, ('unclassified text', cid, t['text'])
        uses[cid].add('excluded: button states')
        button_only.append(cid)
    assert len(uses) == 2374
    included = {cid for cid, kinds in uses.items() if any((not k.startswith('excluded:') for k in kinds))}
    stats.update(total_lines=len(lines), multi_segment_pages=len(pages), primary_source_records=primary_records, side_source_records=side_primary)
    return (lines, dict(statistics=dict(stats), mapping=mapping, layout=dict(pages=pages), unique_included_static_objects=len(included), excluded_static_objects=len(texts) - len(included), unclassified_static_objects=0, text_classifications={k: sorted(v) for k, v in uses.items()}, placement_classifications=placement_classes, dynamic_field_classification='2310 ending guide; all other 54 menu/save/status/input values', phase_menu_calls={f: dict(v) for f, v in phase_calls.items()}))

def extract(source, sevenzip):
    source = Path(source)
    if source.suffix.lower() in ('.rar', '.7z', '.zip'):
        raw = subprocess.run([str(sevenzip), 'e', '-so', '-y', str(source), source.stem + '\\toa.exe'], capture_output=True, check=True).stdout
        assert raw[:2] == b'MZ'
    elif source.is_dir():
        matches = list(source.rglob('toa.exe'))
        assert len(matches) == 1
        raw = matches[0].read_bytes()
    else:
        raw = source.read_bytes()
    data = swf_data(raw, True)
    d = parse(data)
    lines, summary = render(d)
    length = struct.unpack_from('<I', raw, len(raw) - 4)[0]
    summary.update(version=VERSION, source_bytes=len(raw), source_sha256=hashlib.sha256(raw).hexdigest(), swf_bytes=len(data), swf_version=data[3], swf_offset=len(raw) - 8 - length, tag_counts=d['tag_counts'], action_audit=d['action_audit'], fonts={k: dict(name=v['name'], flags=v['flags'], glyphs=len(v['chars'])) for k, v in d['fonts'].items()})
    return (lines, summary)
