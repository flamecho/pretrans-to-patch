"""Strict Flash 8 reader for Phantom Seeds; shares existing SWF primitives."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from html.parser import HTMLParser
from _lib.anicon_cat import fonts_from, join_runs, matrix, swf_data
from _lib.bois_hosi import edit_text, tags
from _lib.anicon_rabbit import display_frames
from pnm_pc_extract import read_actions
from swf_definetext_text import BR

def font_tables(data, ts):
    fonts = fonts_from(data, ts)
    for code, p, size, owner, frame in ts:
        if code != 48:
            continue
        fid, = struct.unpack_from('<H', data, p)
        flags, language, nl = data[p + 2:p + 5]
        name = data[p + 5:p + 5 + nl].decode('utf-8')
        q = p + 5 + nl
        count, = struct.unpack_from('<H', data, q)
        q += 2
        width = 4 if flags & 8 else 2
        fmt = '<I' if width == 4 else '<H'
        offsets = [struct.unpack_from(fmt, data, q + i * width)[0] for i in range(count + 1)]
        assert offsets == sorted(offsets)
        assert offsets[0] == (count + 1) * width
        ct = q + offsets[-1]
        cw = 2 if flags & 4 else 1
        assert ct + count * cw <= p + size
        codes = [struct.unpack_from('<H', data, ct + i * 2)[0] for i in range(count)] if cw == 2 else list(data[ct:ct + count])
        if not flags & 128:
            assert ct + count * cw == p + size
        else:
            metrics = ct + count * cw + 6 + count * 2
            r = BR(data, metrics)
            for _ in range(count):
                r.rect()
                r.align()
            kern_count, = struct.unpack_from('<H', data, r.p)
            assert r.p + 2 + kern_count * (2 * cw + 2) == p + size
        fonts[fid] = dict(name=name, flags=flags, chars=[chr(c) for c in codes], kind='DefineFont2')
    return fonts

def static_text(data, p, size, fonts, rgba):
    cid, = struct.unpack_from('<H', data, p)
    r = BR(data, p + 2)
    bounds = r.rect()
    r.align()
    transform = matrix(r)
    gb, ab = data[r.p:r.p + 2]
    r.p += 2
    runs = []
    fid = None
    x = y = height = 0
    while True:
        r.align()
        flags = data[r.p]
        r.p += 1
        if not flags:
            break
        assert flags & 128 and (not flags & 112)
        if flags & 8:
            fid, = struct.unpack_from('<H', data, r.p)
            r.p += 2
        if flags & 4:
            r.p += 4 if rgba else 3
        if flags & 1:
            x, = struct.unpack_from('<h', data, r.p)
            r.p += 2
        if flags & 2:
            y, = struct.unpack_from('<h', data, r.p)
            r.p += 2
        if flags & 8:
            height, = struct.unpack_from('<H', data, r.p)
            r.p += 2
        count = data[r.p]
        r.p += 1
        chars = []
        xx = x
        for _ in range(count):
            gi, advance = (r.ub(gb), r.sb(ab))
            assert gi < len(fonts[fid]['chars'])
            chars.append(fonts[fid]['chars'][gi])
            xx += advance
        runs.append(dict(text=''.join(chars), x=x, y=y, height=height, font=fid))
        x = xx
    assert r.p == p + size, (cid, rgba, p, size, r.p, data[r.p:p + size].hex(), runs)
    return dict(id=cid, bounds=bounds, transform=transform, runs=runs, text=join_runs(dict(runs=runs)), offset=p)

def parse(data):
    start = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    ts = list(tags(data, start, len(data)))
    fonts = font_tables(data, ts)
    texts, edits, placements, removes, moves, labels, actions, buttons, sprites = ([], [], [], [], [], [], [], [], {})
    audit = collections.Counter()

    def action(block, kind, owner, frame, offset):
        aa = list(read_actions(block))
        assert not any((op in (155, 142) for _, op, _ in aa)), 'Function body requires recursive audit'
        audit[kind] += 1
        audit['operations'] += len(aa)
        ops = [dict(offset=off, op=op, value=value if not isinstance(value, bytes) else dict(hex=value.hex())) for off, op, value in aa]
        strings = sorted({s for _, op, vals in aa if op in (136, 150) for s in vals if isinstance(s, str)})
        actions.append(dict(kind=kind, owner=owner, frame=frame, offset=offset, ops=ops, strings=strings))
        return len(actions) - 1
    for code, p, size, owner, frame in ts:
        end = p + size
        if code in (11, 33):
            texts.append(dict(static_text(data, p, size, fonts, code == 33), owner=owner, frame=frame))
        elif code == 37:
            edits.append(edit_text(data, p, size))
        elif code == 39:
            sid, frames = struct.unpack_from('<HH', data, p)
            sprites[sid] = frames
        elif code == 26:
            flags = data[p]
            depth, = struct.unpack_from('<H', data, p + 1)
            q = p + 3
            rec = dict(owner=owner, frame=frame, depth=depth, offset=p, move=bool(flags & 1))
            if flags & 2:
                rec['id'], = struct.unpack_from('<H', data, q)
                q += 2
            r = BR(data, q)
            if flags & 4:
                rec['matrix'] = matrix(r)
            if flags & 8:
                add, mul = (r.ub(1), r.ub(1))
                bits = r.ub(4)
                for _ in range((add + mul) * 4):
                    r.sb(bits)
                r.align()
            q = r.p
            if flags & 16:
                q += 2
            if flags & 32:
                se = data.index(0, q, end)
                rec['name'] = data[q:se].decode('utf-8')
                q = se + 1
            if flags & 64:
                rec['clip_depth'], = struct.unpack_from('<H', data, q)
                q += 2
            if flags & 128:
                assert struct.unpack_from('<H', data, q)[0] == 0
                q += 6
                while struct.unpack_from('<I', data, q)[0]:
                    ef, length = struct.unpack_from('<II', data, q)
                    q += 8
                    ae = q + length
                    assert ae <= end
                    action(data[q + (1 if ef & 131072 else 0):ae], 'clip', owner, frame, q)
                    q = ae
                q += 4
            assert q == end
            (placements if flags & 2 else moves).append(rec)
        elif code == 28:
            removes.append(dict(owner=owner, frame=frame, depth=struct.unpack_from('<H', data, p)[0], offset=p))
        elif code == 43:
            labels.append(dict(owner=owner, frame=frame, label=data[p:end].split(b'\x00')[0].decode('utf-8')))
        elif code == 12:
            action(data[p:end], 'frame', owner, frame, p)
        elif code == 34:
            cid, = struct.unpack_from('<H', data, p)
            ao, = struct.unpack_from('<H', data, p + 3)
            q = p + 5
            refs = []
            while data[q]:
                flags = data[q]
                cc, depth = struct.unpack_from('<HH', data, q + 1)
                q += 5
                r = BR(data, q)
                transform = matrix(r)
                add, mul = (r.ub(1), r.ub(1))
                bits = r.ub(4)
                for _ in range((add + mul) * 4):
                    r.sb(bits)
                r.align()
                q = r.p
                assert not flags & 48
                refs.append(dict(id=cc, depth=depth, flags=flags, matrix=transform))
            q += 1
            acts = []
            if ao:
                assert q == p + 3 + ao
                while q < end:
                    length, condition = struct.unpack_from('<HH', data, q)
                    ae = q + length if length else end
                    acts.append(action(data[q + 4:ae], 'button', cid, condition, q + 4))
                    q = ae
            assert q == end
            buttons.append(dict(id=cid, refs=refs, actions=acts))
        elif code in (7, 59, 70, 82):
            raise AssertionError(('unsupported script/display carrier', code))
    assert len({t['id'] for t in texts}) == len(texts)
    for code, p, size, owner, frame in ts:
        if code == 10:
            fid, first = struct.unpack_from('<HH', data, p)
            assert first % 2 == 0 and first // 2 == len(fonts[fid]['chars'])
    return dict(texts=texts, edits=edits, placements=placements, moves=moves, removes=removes, labels=labels, actions=actions, buttons=buttons, sprites=sprites, fonts=fonts, action_audit=dict(audit), tag_counts=dict(collections.Counter((c for c, p, n, o, f in ts))), root_frames=struct.unpack_from('<H', data, start - 2)[0])

class PlainHTML(HTMLParser):

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

def render(d):
    texts = {t['id']: t for t in d['texts']}
    edits = {t['id']: t for t in d['edits']}
    owners, removes, moves = (collections.defaultdict(list) for _ in range(3))
    for key, index in (('placements', owners), ('removes', removes), ('moves', moves)):
        for p in d[key]:
            index[p['owner']].append(p)
    assert {(p['id'], p.get('name')) for p in owners[0] if p.get('name') in ('story', 'gallery')} == {(486, 'story'), (585, 'gallery')}
    assert len(texts) == 312 and len(edits) == 4
    assert d['root_frames'] == 70 and d['sprites'][486] == 3400 and (d['sprites'][585] == 70)
    assert {e['variable'] for e in edits.values()} == {'', 'per', 'password'}
    assert d['action_audit'] == dict(frame=397, operations=2115, clip=3, button=72)
    assert not any((len(s) > 50 for a in d['actions'] for s in a['strings']))
    lines, mapping, classifications = ([], [], {})
    stats = collections.Counter()
    stopframes = {a['frame'] for a in d['actions'] if a['owner'] == 486 and a['kind'] == 'frame' and any((v['op'] == 7 for v in a['ops']))}
    ui_story = {394: 'production credits', 395: 'copyright', 401: 'replay navigation', 402: 'gallery password help', 485: 'gallery password help'}
    choice_frames = {908: (224, 223), 1229: (269, 268), 2568: (269, 268)}

    def emit(owner, frame, ps, kind, value=None):
        value = value if value is not None else ' '.join((texts[p['id']]['text'] for p in ps))
        assert value and (not any((ord(c) < 32 for c in value)))
        assert '�' not in value and (not any((57344 <= ord(c) <= 63743 for c in value)))
        lines.append(value)
        mapping.append(dict(line=len(lines), owner=owner, frame=frame, kind=kind, sources=[dict(id=p['id'], placement_frame=p['frame'], offset=p['offset']) for p in ps]))
        stats[kind] += 1
        for p in ps:
            classifications[p['id']] = kind
    for frame, stage, new in display_frames(owners[486], removes[486], moves[486]):
        tp = [p for p in new if p['id'] in texts]
        if frame in choice_frames:
            opts = [p for p in stage.values() if p['id'] in choice_frames[frame]]
            opts.sort(key=lambda p: (p['matrix']['ty'], p['matrix']['tx']))
            assert tuple((p['id'] for p in opts)) == choice_frames[frame]
            assert frame in stopframes and len(tp) == 2
            for p in opts:
                emit(486, frame, [p], 'choice')
            stats['choice_groups'] += 1
            continue
        for p in tp:
            if p['id'] in ui_story:
                classifications[p['id']] = ui_story[p['id']]
                continue
            assert len(tp) == 1
            x, y = (p['matrix']['tx'], p['matrix']['ty'])
            assert (x, y) in ((-4995, 2130), (-6501, -210), (-6501, -240)), (frame, p)
            kind = 'message' if frame in stopframes else 'caption'
            if p['id'] == 396:
                kind = 'ending_card'
            emit(486, frame, [p], kind)
    profile_ids = {520, 525, 526, 529, 530}
    notes_ids = {579, 581, 582, 583, 584}
    seen_profiles = set()
    for frame, stage, new in display_frames(owners[585], removes[585], moves[585]):
        for p in new:
            cid = p['id']
            if cid in profile_ids:
                if cid in seen_profiles:
                    stats['profile_repositions_excluded'] += 1
                    continue
                seen_profiles.add(cid)
                emit(585, frame, [p], 'profile')
            if cid in notes_ids:
                heading = next((v for v in stage.values() if v['id'] == 580))
                if cid == 584:
                    parser = PlainHTML()
                    parser.feed(edits[cid]['text'])
                    value = ''.join(parser.parts)
                    assert '<' not in value and '>' not in value
                else:
                    value = texts[cid]['text']
                emit(585, frame, [heading, p], 'author_note', texts[580]['text'] + ' ' + value)
    assert seen_profiles == profile_ids
    assert stats['author_note'] == 5
    assert 579 in classifications
    unknown = []
    for cid, t in texts.items():
        if cid in classifications:
            continue
        ps = [p for p in d['placements'] if p['id'] == cid]
        refs = [b['id'] for b in d['buttons'] if any((r['id'] == cid for r in b['refs']))]
        if ps and all((p['owner'] in (0, 49) for p in ps)):
            classifications[cid] = 'loading/menu/credits/sound controls'
        elif ps and all((p['owner'] in (0, 585) for p in ps)):
            classifications[cid] = 'gallery navigation or music replay'
        elif refs and (not ps):
            classifications[cid] = 'button states or character selection'
        else:
            unknown.append(dict(id=cid, text=t['text'], placements=ps, buttons=refs))
    assert not unknown, unknown
    assert len(classifications) == 312 + 1
    stats['total_lines'] = len(lines)
    stats['multi_segment_pages'] = 0
    return (lines, dict(statistics=dict(stats), mapping=mapping, text_classifications=classifications, unique_included_static_objects=sum((v in ('message', 'caption', 'ending_card', 'choice', 'profile', 'author_note') for k, v in classifications.items() if k in texts)), excluded_static_objects=sum((v not in ('message', 'caption', 'ending_card', 'choice', 'profile', 'author_note') for k, v in classifications.items() if k in texts)), unclassified_static_objects=0))

def extract(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        command = [str(sevenzip), 'e', '-so', '-y', str(source), '[PC-EN]Phantom Seeds\\phantom.exe']
        raw = subprocess.run(command, capture_output=True, check=True).stdout
        assert raw[:2] == b'MZ', 'Archive game member not found'
        projector = True
    elif source.is_dir():
        paths = list(source.rglob('phantom.exe'))
        assert len(paths) == 1, ('phantom.exe', len(paths))
        raw = paths[0].read_bytes()
        projector = True
    else:
        raw = source.read_bytes()
        projector = source.suffix.lower() == '.exe'
    data = swf_data(raw, projector)
    d = parse(data)
    lines, summary = render(d)
    summary.update(version='phantom-seeds-flash8-1', source_bytes=len(raw), source_sha256=hashlib.sha256(raw).hexdigest(), swf_bytes=len(data), swf_version=data[3], root_frames=d['root_frames'], story_frames=d['sprites'][486], gallery_frames=d['sprites'][585], fonts={k: dict(name=v['name'], flags=v['flags'], glyphs=len(v['chars'])) for k, v in d['fonts'].items()}, edit_fields=d['edits'], tag_counts=d['tag_counts'], action_audit=d['action_audit'])
    if projector:
        packed, = struct.unpack_from('<I', raw, len(raw) - 4)
        summary.update(swf_offset=len(raw) - 8 - packed, swf_packed_bytes=packed)
    return (lines, summary)
