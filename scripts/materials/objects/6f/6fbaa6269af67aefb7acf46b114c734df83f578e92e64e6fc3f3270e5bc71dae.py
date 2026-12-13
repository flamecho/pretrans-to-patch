"""Other Age: Flash 6 static messages and interactive narrative records."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
from pathlib import Path
import struct
import subprocess
import zlib
from _lib.anicon_cat import join_runs, matrix, parse_swf
from _lib.anicon_rabbit import display_frames
from _lib.bois_hosi import edit_text, tags
from _lib.dragon_essence import article
from pnm_pc_extract import read_actions
from swf_definetext_text import BR
VERSION = 'other-age-flash6-1'
BODY = (2592, 7288)
DISPATCH_FRAMES = {759, 1972, 3129, 4475, 5602, 6564, 7846, 9941}
ANIMATED_MESSAGE_FRAMES = {788, 907, 2114, 5632, 5704, 6764, 6767, 6770, 7874, 7919, 8037, 10437, 10466, 10494, 10601}
CHOICE_POSITIONS = {(3327, y) for y in (7288, 8115, 8941)}
CAPTIONS = {396, 719, 1627, 1972, 2204, 2948}
LOCATIONS = {349, 355, 359, 362, 365}
FOOD_DESCRIPTIONS = {2160, 2163, 2165, 2167, 2178, 2180, 2182, 2184, 2195, 2197, 2199, 2201}
FOOD_CHOICES = {2156, 2157, 2158, 2159, 2173, 2174, 2175, 2176, 2190, 2191, 2192, 2193}
FOOD_RESULTS = {2206, 2207, 2208, 2219, 2228, 2238, 2240, 2241, 2242, 2260, 2305, 2346, 2371}
ITEMS = {1214, 1218, 1221, 1224, 1227, 1230, 1232, 1235, 1238, 1240, 1242, 1244, 1246, 1248, 1250}
PROFILE_FACTS = {3726, 3735, 3742, 3753, 3756, 3763, 3766, 3772, 3778, 3785, 3791, 3798}
PROFILE_DESCRIPTIONS = {3734, 3741, 3748, 3755, 3762, 3771, 3777, 3784, 3790, 3797}
WITNESS_NAMES = {3059, 3061, 3063, 3065}
WITNESS_CHOICES = set(range(3171, 3177)) | {3183}
EVIDENCE = {3071, 3296, 3323, 3353, 3384, 3410, 3467}
UNPLACED_UI = {36, 38, 41, 54, 56, 61}
ROOT_UI = {20, 22, 28, 354, 407, 409, 414, 489, 491, 532, 610, 612, 623, 637, 638, 639, 640, 645, 1047, 1080, 1634, 1637, 1643, 1669, 1675, 1683, 1687, 1699, 1709, 1710, 1836, 1837, 1838, 1840, 1842, 1861, 1865, 1870, 2148, 2149, 2155, 2162, 2177, 2194, 2205, 2529, 2530, 2572, 2765, 2768, 2769, 2981, 2983, 2985, 2987, 2989, 2991, 2993, 3003, 3046, 3050, 3054, 3058, 3068, 3069, 3070, 3073, 3264, 3614, 3616, 3617, 3646, 3647, 3651, 3678, 3679, 3681, 3689, 3694, 3695, 3696, 3697, 3712, 3713, 3820, 3909, 3943, 3946, 3947, 3948, 3952, 3994, 3997, 3998, 3999, 4000, 4001, 4002}
HELP_OWNERS = {53, 126, 275, 412, 424, 729, 969, 1590, 1667, 1787, 1986, 2464, 2696, 2918, 3494, 3551}
SYSTEM_OWNERS = {124, 261, 422, 524, 526, 1177, 1183, 1197, 1199, 1212, 1217, 1220, 1223, 1226, 1229, 1234, 1237, 2552, 2589, 3031, 3549, 3630}
POPUP_UI = {1065, 1066, 1067, 1068, 1105, 1106, 1109, 1124, 1126, 1127, 1128, 1129}

def load(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        raw = subprocess.run([str(sevenzip), 'e', '-so', '-y', str(source), 'other_age.swf'], capture_output=True, check=True).stdout
    elif source.is_file():
        raw = source.read_bytes()
    else:
        paths = list(source.rglob('other_age.swf'))
        assert len(paths) == 1, ('other_age.swf', len(paths))
        raw = paths[0].read_bytes()
    assert raw[:3] in (b'FWS', b'CWS') and raw[3] == 6
    data = raw
    if raw[:3] == b'CWS':
        dec = zlib.decompressobj()
        body = dec.decompress(raw[8:]) + dec.flush()
        assert dec.eof and (not dec.unused_data) and (not dec.unconsumed_tail)
        data = b'FWS' + raw[3:8] + body
    assert len(data) == struct.unpack_from('<I', data, 4)[0]
    return (raw, data)

def parse(source, sevenzip):
    raw, data = load(source, sevenzip)
    d = parse_swf(data)
    assert len(d['texts']) == 1430 and d['edit_fields'] == 1
    assert all((32 <= ord(c) <= 126 for t in d['texts'] for c in t['text']))
    start = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    ts = list(tags(data, start, len(data)))
    byoffset = {p['offset']: p for p in d['placements']}
    d['moves'] = []
    action_stats = collections.Counter()
    variables = []
    literal_strings = set()

    def audit_actions(block):
        for _, op, value in read_actions(block):
            action_stats['operations'] += 1
            assert op not in (155, 142), 'function body needs separate audit'
            if op in (136, 150):
                assert not any((isinstance(v, str) and len(v) > 50 for v in value)), 'dynamic prose'
                literal_strings.update((v for v in value if isinstance(v, str)))
    for code, pos, size, owner, frame in ts:
        if code == 26:
            flags = data[pos]
            if flags & 128:
                q = pos + 3 + (2 if flags & 2 else 0)
                r = BR(data, q)
                if flags & 4:
                    matrix(r)
                if flags & 8:
                    add, mul = (r.ub(1), r.ub(1))
                    bits = r.ub(4)
                    for _ in range((add + mul) * 4):
                        r.sb(bits)
                    r.align()
                q = r.p + (2 if flags & 16 else 0)
                if flags & 32:
                    q = data.index(0, q, pos + size) + 1
                if flags & 64:
                    q += 2
                assert struct.unpack_from('<H', data, q)[0] == 0
                q += 6
                while struct.unpack_from('<I', data, q)[0]:
                    event_flags, length = struct.unpack_from('<II', data, q)
                    q += 8
                    end = q + length
                    assert end <= pos + size
                    audit_actions(data[q + (1 if event_flags & 131072 else 0):end])
                    action_stats['ClipAction_records'] += 1
                    q = end
                assert q + 4 == pos + size
            if flags & 2:
                p = byoffset[pos]
                p['move'] = bool(flags & 1)
                if flags & 4:
                    p['matrix'] = matrix(BR(data, pos + 5))
            else:
                event = dict(owner=owner, frame=frame, offset=pos, depth=struct.unpack_from('<H', data, pos + 1)[0])
                if flags & 4:
                    event['matrix'] = matrix(BR(data, pos + 3))
                d['moves'].append(event)
        elif code == 37:
            field = edit_text(data, pos, size)
            assert not field['text'].strip()
            variables.append(field['variable'])
        elif code == 12:
            audit_actions(data[pos:pos + size])
            action_stats['DoAction'] += 1
        elif code == 7:
            q = pos + 2
            while data[q]:
                assert not data[q] & 240
                r = BR(data, q + 5)
                matrix(r)
                q = r.p
            audit_actions(data[q + 1:pos + size])
            action_stats['DefineButton'] += 1
        elif code == 34:
            button = next((b for b in d['buttons'] if b['id'] == struct.unpack_from('<H', data, pos)[0]))
            for action in button['actions']:
                q = action['offset']
                length = struct.unpack_from('<H', data, q - 4)[0]
                end = q - 4 + length if length else pos + size
                audit_actions(data[q:end])
                action_stats['DefineButton2_conditions'] += 1
    metadata = dict(version=VERSION, source_bytes=len(raw), source_sha256=hashlib.sha256(raw).hexdigest(), swf_bytes=len(data), swf_version=data[3], root_frames=struct.unpack_from('<H', data, start - 2)[0], text_objects=len(d['texts']), edit_variables=variables, action_string_literals=sorted(literal_strings), tag_counts=d['tag_counts'], action_audit=dict(action_stats), font_tables={str(k): dict(name=v['name'], flags=v['flags'], glyphs=len(v['chars'])) for k, v in d['fonts'].items()})
    return (d, metadata)

def render(d, metadata):
    texts = {t['id']: t for t in d['texts']}
    placements, removes, moves = (collections.defaultdict(list) for _ in range(3))
    for key, target in (('placements', placements), ('removes', removes), ('moves', moves)):
        for p in d[key]:
            target[p['owner']].append(p)
    stops = collections.defaultdict(set)
    for a in d['actions']:
        if 7 in a['ops']:
            stops[a['owner']].add(a['frame'])
    lines, mapping, articles = ([], [], [])
    classifications = collections.defaultdict(set)
    excluded = collections.Counter()
    counts = collections.Counter()
    menus_seen, displays_seen = (set(), set())

    def classify(ps, kind):
        for p in ps:
            classifications[p['id']].add(kind)

    def emit(owner, frame, ps, kind, value=None, deferred=False):
        value = value if value is not None else ' '.join((join_runs(texts[p['id']]) for p in ps))
        assert value.strip() and (not any((ord(c) < 32 or 57344 <= ord(c) <= 63743 or c == '�' for c in value)))
        row = dict(owner=owner, frame=frame, kind=kind, ids=[p['id'] for p in ps], text_offsets=[texts[p['id']]['offset'] for p in ps], placement_offsets=[p['offset'] for p in ps])
        classify(ps, kind)
        counts[kind] += 1
        if deferred:
            articles.append((value, row))
        else:
            lines.append(value)
            mapping.append(row)

    def exclude(ps, reason):
        classify(ps, 'excluded:' + reason)
        excluded[reason] += len(ps)

    def once(owner, frame, ps, kind, value=None, deferred=False, variant=''):
        key = (kind, tuple((p['id'] for p in ps)), variant)
        if key in displays_seen:
            exclude(ps, 'reopened_record')
        else:
            displays_seen.add(key)
            emit(owner, frame, ps, kind, value, deferred)

    def frames(owner):
        return display_frames(placements[owner], removes[owner], moves[owner])
    for frame, stage, new in frames(0):
        ps = [p for p in new if p['id'] in texts]
        if not ps:
            continue
        used = set()

        def take(p):
            used.add(p['offset'])
        new_choices = [p for p in ps if (p['matrix']['tx'], p['matrix']['ty']) in CHOICE_POSITIONS]
        if new_choices:
            opts = [p for p in stage.values() if p['id'] in texts and (p['matrix']['tx'], p['matrix']['ty']) in CHOICE_POSITIONS]
            assert frame in stops[0] and 1 <= len(opts) <= 3
            for p in sorted(opts, key=lambda p: (p['matrix']['ty'], p['depth'])):
                emit(0, frame, [p], 'choice')
            counts['choice_groups'] += 1
            for p in new_choices:
                take(p)
        topics = [p for p in ps if p['id'] in WITNESS_CHOICES]
        if topics:
            opts = sorted([p for p in stage.values() if p['id'] in WITNESS_CHOICES], key=lambda p: (p['matrix']['ty'], p['depth']))
            names = [p for p in stage.values() if p['id'] in WITNESS_NAMES]
            assert len(names) == 1 and len(opts) == 6 and (frame in stops[0])
            key = (names[0]['id'], tuple((p['id'] for p in opts)))
            if key not in menus_seen:
                menus_seen.add(key)
                for p in opts:
                    emit(0, frame, [p], 'investigation_choice')
                counts['investigation_choice_groups'] += 1
            else:
                exclude(topics, 'reopened_choice_menu')
            for p in topics:
                take(p)
        attack = [p for p in ps if p['id'] in (3674, 3675)]
        if attack:
            if len(attack) == 2:
                emit(0, frame, sorted(attack, key=lambda p: p['matrix']['ty']), 'attack_caption')
            else:
                assert attack[0]['id'] == 3675
                exclude(attack, 'attack_caption_animation')
            for p in attack:
                take(p)
        for p in ps:
            if p['offset'] in used:
                continue
            cid, pos = (p['id'], (p['matrix']['tx'], p['matrix']['ty']))
            if pos == BODY:
                if frame in DISPATCH_FRAMES:
                    assert cid == 385
                    exclude([p], 'ending_dispatch_copy')
                else:
                    assert frame in stops[0] or frame in ANIMATED_MESSAGE_FRAMES, ('non-stopped body', frame, cid)
                    emit(0, frame, [p], 'message')
            elif cid in ROOT_UI or 3882 <= cid <= 3942:
                exclude([p], 'root_system_ui')
            elif cid in CAPTIONS or cid in (769, 778):
                emit(0, frame, [p], 'narrative_caption')
            elif cid == 347:
                emit(0, frame, [p], 'location_prompt')
            elif cid in LOCATIONS:
                emit(0, frame, [p], 'location_description')
            elif pos in ((2840, 1610), (2840, 2310)):
                emit(0, frame, [p], 'serve_choice')
            elif cid in FOOD_CHOICES:
                once(0, frame, [p], 'food_choice')
            elif cid in FOOD_DESCRIPTIONS:
                once(0, frame, [p], 'food_description', article(texts[cid]), True)
            elif cid in FOOD_RESULTS:
                emit(0, frame, [p], 'meal_caption')
            elif 2509 <= cid <= 2513:
                classify([p], 'typed_caption')
                if cid == 2513:
                    emit(0, frame, [p], 'typed_caption')
                else:
                    excluded['typed_caption_intermediate'] += 1
            elif cid in WITNESS_NAMES:
                classify([p], 'visible_speaker')
            elif 10246 <= frame <= 10600:
                if cid in EVIDENCE:
                    once(0, frame, [p], 'case_evidence', article(texts[cid]), True)
                elif pos == (3349, 2040):
                    names = [p for p in stage.values() if p['id'] in WITNESS_NAMES]
                    assert len(names) == 1 and frame in stops[0]
                    name = join_runs(texts[names[0]['id']])
                    once(0, frame, [p], 'witness_message', name + ': ' + join_runs(texts[cid]), variant=name)
                elif pos == (-25, 1740):
                    assert frame in stops[0]
                    once(0, frame, [p], 'case_record')
                elif pos[0] == 2240:
                    assert frame in stops[0]
                    once(0, frame, [p], 'investigation_choice')
                else:
                    raise AssertionError(('unknown case field', frame, cid, pos))
            elif cid in PROFILE_FACTS or cid in PROFILE_DESCRIPTIONS:
                once(0, frame, [p], 'profile_facts' if cid in PROFILE_FACTS else 'profile_description', article(texts[cid]), True)
            elif cid == 3944:
                emit(0, frame, [p], 'world_note', article(texts[cid]), True)
            elif 3951 <= cid <= 3989:
                assert frame in stops[0]
                emit(0, frame, [p], 'extra_conversation')
            else:
                raise AssertionError(('unknown root text', frame, cid, pos, join_runs(texts[cid])))
        if frame == 3509:
            for inner, visible, added in frames(1175):
                popup = [p for p in added if p['id'] in texts]
                for p in popup:
                    cid = p['id']
                    if cid in POPUP_UI:
                        exclude([p], 'forest_popup_ui')
                    elif 1152 <= cid <= 1156:
                        emit(1175, inner, [p], 'map_legend')
                    else:
                        emit(1175, inner, [p], 'forest_message')
    for frame, stage, new in frames(1253):
        for p in new:
            if p['id'] not in texts:
                continue
            if p['id'] in ITEMS:
                once(1253, frame, [p], 'item_description', article(texts[p['id']]), True)
            else:
                assert p['id'] in {1179, 52, 1065, 1066, 1067, 1068, 1216, 1105, 1106, 1109}
                exclude([p], 'inventory_ui')
    for owner in placements:
        if owner in (0, 1175, 1253):
            continue
        ps = [p for p in placements[owner] if p['id'] in texts]
        if not ps:
            continue
        assert owner in HELP_OWNERS | SYSTEM_OWNERS, ('unknown text owner', owner)
        exclude(ps, 'help' if owner in HELP_OWNERS else 'nested_system_ui')
    for cid in UNPLACED_UI:
        assert cid not in classifications
        classifications[cid].add('excluded:button_or_logo')
    assert set(classifications) == set(texts), ('unclassified objects', [(cid, join_runs(texts[cid])) for cid in set(texts) - set(classifications)])
    for value, row in articles:
        lines.append(value)
        mapping.append(row)
    for i, row in enumerate(mapping, 1):
        row['line'] = i
    assert len(lines) == sum((n for k, n in counts.items() if not k.endswith('_groups')))
    selected = {cid for cid, kinds in classifications.items() if any((not k.startswith('excluded:') for k in kinds))}
    metadata.update(statistics=dict(counts), total_lines=len(lines), segment_lines=len(lines), multi_segment_pages=0, consumed_text_objects=len(selected), excluded_text_objects=len(texts) - len(selected), exclusion_placements=dict(excluded), mapping=mapping, text_classifications={str(cid): sorted(kinds) for cid, kinds in classifications.items()}, unresolved_text_objects=0)
    return (lines, metadata)

def extract(source, sevenzip):
    return render(*parse(source, sevenzip))
