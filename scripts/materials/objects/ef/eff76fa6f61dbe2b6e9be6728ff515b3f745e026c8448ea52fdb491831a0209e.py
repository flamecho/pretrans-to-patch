"""Flash 8 timeline text and visible speaker fields for Anicon Cat's Path.

The English export writes Unicode values into FontInfo2's wide code table
even with its ShiftJIS flag set. Preserve Unicode accented English letters.
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import collections
import hashlib
import json
import re
import struct
import subprocess
import zlib
from _lib.bois_hosi import tags, edit_text
from pnm_pc_extract import read_actions
from swf_definetext_text import BR
VERSION = 'anicon-cat-flash8-1'

def fonts_from(data, ts):
    fonts = {}
    for c, p, n, o, f in ts:
        if c != 62:
            continue
        fid = struct.unpack_from('<H', data, p)[0]
        nl = data[p + 2]
        name = data[p + 3:p + 3 + nl].decode('utf-8')
        flags = data[p + 3 + nl]
        q = p + 5 + nl
        if flags & 1:
            codes = struct.unpack('<' + 'H' * ((p + n - q) // 2), data[q:p + n])
        else:
            codes = list(data[q:p + n])
        chars = [chr(v) for v in codes]
        fonts[fid] = dict(name=name, flags=flags, chars=chars)
    return fonts

def text_from(data, p, n, fonts):
    cid = struct.unpack_from('<H', data, p)[0]
    r = BR(data, p + 2)
    bounds = r.rect()
    r.align()
    r.matrix()
    r.align()
    gb, ab = data[r.p:r.p + 2]
    r.p += 2
    runs = []
    fid = None
    x = y = height = 0
    while True:
        r.align()
        fl = data[r.p]
        r.p += 1
        if not fl:
            break
        assert fl & 128 and (not fl & 112)
        if fl & 8:
            fid = struct.unpack_from('<H', data, r.p)[0]
            r.p += 2
        if fl & 4:
            r.p += 3
        if fl & 1:
            x = struct.unpack_from('<h', data, r.p)[0]
            r.p += 2
        if fl & 2:
            y = struct.unpack_from('<h', data, r.p)[0]
            r.p += 2
        if fl & 8:
            height = struct.unpack_from('<H', data, r.p)[0]
            r.p += 2
        count = data[r.p]
        r.p += 1
        chars = []
        xx = x
        for _ in range(count):
            gi = r.ub(gb)
            adv = r.sb(ab)
            chars.append(fonts[fid]['chars'][gi])
            xx += adv
        runs.append(dict(text=''.join(chars), x=x, y=y, height=height, font=fid))
        x = xx
    assert r.p == p + n, (cid, r.p, p + n)
    return dict(id=cid, bounds=bounds, runs=runs, text=''.join((v['text'] for v in runs)))

def matrix(r):
    sx = sy = 1
    if r.ub(1):
        n = r.ub(5)
        sx = r.sb(n) / 65536
        sy = r.sb(n) / 65536
    if r.ub(1):
        n = r.ub(5)
        r.sb(n)
        r.sb(n)
    n = r.ub(5)
    tx = r.sb(n)
    ty = r.sb(n)
    r.align()
    return dict(tx=tx, ty=ty, sx=sx, sy=sy)

def join_runs(text):
    parts = []
    last = None
    for r in text['runs']:
        if last is not None and r['y'] != last['y'] and parts and (not parts[-1].endswith((' ', '\t'))) and (not r['text'].startswith(' ')):
            parts.append(' ')
        parts.append(r['text'])
        last = r
    return ''.join(parts)

def render(d):
    texts = {t['id']: t for t in d['texts']}
    owners = collections.defaultdict(list)
    rem = collections.defaultdict(list)
    labs = collections.defaultdict(dict)
    for v in d['placements']:
        owners[v['owner']].append(v)
    for v in d['removes']:
        rem[v['owner']].append(v)
    for v in d['labels']:
        labs[v['owner']][v['frame']] = v['label']
    roots = {v['frame']: v['id'] for v in owners[0] if v['name'] == 'base'}
    lines = []
    mapping = []
    consumed = set()
    stats = collections.Counter()
    chapterstats = []
    for chapter in (32, 33, *range(35, 47), 29, 30, 28):
        root = roots[chapter]
        ps = owners[root]
        byframe = collections.defaultdict(list)
        for p in ps:
            byframe[p['frame']].append(p)
        rs = collections.defaultdict(list)
        for v in rem[root]:
            rs[v['frame']].append(v)
        nameplaces = [p for p in ps if p['id'] in texts and re.fullmatch('[A-Z? &]+:', texts[p['id']]['text'])]
        depths = collections.Counter((p['depth'] for p in nameplaces))
        assert len(depths) == 1, depths
        namedepth = next(iter(depths))
        bodydepth = namedepth - 1
        stat = collections.Counter()
        stage = {}

        def emit(p, kind, speaker=''):
            t = texts[p['id']]
            line = join_runs(t)
            assert line and (not any((ord(c) < 32 for c in line)))
            if speaker:
                line = speaker + ' ' + line
            lines.append(line)
            mapping.append(dict(line=len(lines), chapter=chapter, owner=root, frame=f, placement_frame=p['frame'], id=p['id'], offset=t['offset'], kind=kind, speaker=speaker))
            consumed.add(p['id'])
            stats[kind] += 1
            stat[kind] += 1
        for f in sorted(set(byframe) | set(rs)):
            for v in rs[f]:
                stage.pop(v['depth'], None)
            for p in byframe[f]:
                stage[p['depth']] = p
            new = [p for p in byframe[f] if p['id'] in texts]
            choices = [p for p in new if re.fullmatch('CHOICE \\d{3}', texts[p['id']]['text'])]
            if choices:
                assert len(choices) == 1
                marker = choices[0]
                opts = [stage[dep] for dep in range(marker['depth'] - 3, marker['depth']) if dep in stage and stage[dep]['id'] in texts]
                assert 1 <= len(opts) <= 3, (chapter, f, [(p['id'], texts[p['id']]['text']) for p in opts])
                for p in sorted(opts, key=lambda p: (p.get('matrix', {}).get('ty', 0), p['depth'])):
                    emit(p, 'choice')
                stats['choice_groups'] += 1
                stat['choice_groups'] += 1
                continue
            maps = [p for p in new if p['id'] == 1828]
            if maps:
                opts = [p for p in new if 1820 <= p['id'] <= 1827]
                assert len(opts) == 8
                for p in sorted(opts, key=lambda p: (p.get('matrix', {}).get('ty', 0), p.get('matrix', {}).get('tx', 0))):
                    emit(p, 'location_choice')
                continue
            for p in new:
                s = texts[p['id']]['text']
                if re.fullmatch('[A-Z? &]+:', s):
                    consumed.add(p['id'])
                    continue
                if p['depth'] == bodydepth:
                    if p['id'] in (3742, 3743):
                        continue
                    if s.startswith('- ') and s.endswith(' -'):
                        emit(p, 'title')
                        continue
                    name = stage.get(namedepth)
                    speaker = texts[name['id']]['text'] if name and name['id'] in texts and re.fullmatch('[A-Z? &]+:', texts[name['id']]['text']) else ''
                    emit(p, 'message', speaker)
                    continue
                if p['depth'] == 1 and s.startswith('- ') and s.endswith(' -') or (p['depth'] == 1 and p['id'] in (1320, 1159)):
                    emit(p, 'title')
        chapterstats.append(dict(chapter=chapter, owner=root, statistics=dict(stat)))
    unused = [t for t in d['texts'] if t['id'] not in consumed]
    return (lines, mapping, dict(stats), chapterstats, unused)

def source_files(source, sevenzip):
    source = Path(source)
    if source.is_file() and source.suffix.lower() in ('.rar', '.zip', '.7z'):
        prefix = "[PC-EN]Anicon - Animal Complex - Cat's Path/"
        files = {}
        for name in ('anicon_cat.exe', 'anicon_cat_data.swf'):
            command = [str(sevenzip), 'e', '-so', '-y', str(source), (prefix + name).replace('/', '\\')]
            raw = subprocess.run(command, capture_output=True, check=True).stdout
            assert raw, 'missing member: ' + name
            files[name] = raw
        return files
    if source.is_file():
        source = source.parent
    found = {}
    for name in ('anicon_cat.exe', 'anicon_cat_data.swf'):
        candidates = list(source.rglob(name))
        assert len(candidates) == 1, (name, len(candidates))
        found[name] = candidates[0].read_bytes()
    return found

def swf_data(raw, projector=False):
    if projector:
        assert raw[-8:-4] == bytes.fromhex('563412fa')
        size, = struct.unpack_from('<I', raw, len(raw) - 4)
        raw = raw[-8 - size:-8]
    assert raw[:3] in (b'FWS', b'CWS') and raw[3] == 8
    if raw[:3] == b'CWS':
        dec = zlib.decompressobj()
        body = dec.decompress(raw[8:]) + dec.flush()
        assert dec.eof and (not dec.unused_data)
        raw = b'FWS' + raw[3:8] + body
    assert len(raw) == struct.unpack_from('<I', raw, 4)[0]
    return raw

def parse_swf(data):
    start = 8 + (5 + 4 * (data[8] >> 3) + 7) // 8 + 4
    ts = list(tags(data, start, len(data)))
    fonts = fonts_from(data, ts)
    texts = [dict(text_from(data, p, n, fonts), owner=o, frame=f, offset=p) for c, p, n, o, f in ts if c == 11]
    tx = {t['id']: t for t in texts}
    assert len(tx) == len(texts)
    placements = []
    removes = []
    labels = []
    actions = []
    buttons = []
    glyphcounts = {}
    for c, p, n, o, f in ts:
        if c == 10:
            fid, first = struct.unpack_from('<HH', data, p)
            assert first % 2 == 0
            glyphcounts[fid] = first // 2
        elif c == 26 and data[p] & 2:
            fl = data[p]
            cid, depth = (struct.unpack_from('<HH', data, p + 3)[0], struct.unpack_from('<H', data, p + 1)[0])
            r = BR(data, p + 5)
            m = matrix(r) if fl & 4 else None
            if fl & 8:
                add, mul = (r.ub(1), r.ub(1))
                bits = r.ub(4)
                for _ in range((add + mul) * 4):
                    r.sb(bits)
                r.align()
            if fl & 16:
                r.p += 2
            name = ''
            if fl & 32:
                end = data.index(0, r.p, p + n)
                name = data[r.p:end].decode('utf-8')
            record = dict(owner=o, frame=f, id=cid, depth=depth, name=name, offset=p)
            if cid in tx and m is not None:
                record['matrix'] = m
            placements.append(record)
        elif c == 28:
            removes.append(dict(owner=o, frame=f, depth=struct.unpack_from('<H', data, p)[0], offset=p))
        elif c == 43:
            labels.append(dict(owner=o, frame=f, label=data[p:p + n].split(b'\x00')[0].decode('utf-8')))
        elif c == 12:
            aa = list(read_actions(data[p:p + n]))
            actions.append(dict(owner=o, frame=f, offset=p, ops=[op for _, op, _ in aa], strings=[s for _, op, vs in aa if op == 150 for s in vs if isinstance(s, str)]))
        elif c == 34:
            cid, = struct.unpack_from('<H', data, p)
            ao, = struct.unpack_from('<H', data, p + 3)
            q = p + 5
            refs = []
            while data[q]:
                fl = data[q]
                cc, dep = struct.unpack_from('<HH', data, q + 1)
                q += 5
                r = BR(data, q)
                matrix(r)
                add, mul = (r.ub(1), r.ub(1))
                bits = r.ub(4)
                for _ in range((add + mul) * 4):
                    r.sb(bits)
                r.align()
                q = r.p
                assert not fl & 48
                refs.append(dict(id=cc, depth=dep, flags=fl))
            q += 1
            acts = []
            if ao:
                assert q == p + 3 + ao
                while q < p + n:
                    size, condition = struct.unpack_from('<HH', data, q)
                    end = q + size if size else p + n
                    aa = list(read_actions(data[q + 4:end]))
                    acts.append(dict(condition=condition, offset=q + 4, ops=[op for _, op, _ in aa], strings=[s for _, op, vs in aa if op == 150 for s in vs if isinstance(s, str)]))
                    q = end
            assert q == p + n
            buttons.append(dict(id=cid, refs=refs, actions=acts))
    assert glyphcounts == {fid: len(v['chars']) for fid, v in fonts.items()}
    edits = [edit_text(data, p, n) for c, p, n, o, f in ts if c == 37]
    assert all((not t['text'].strip() for t in edits))
    return dict(texts=texts, placements=placements, removes=removes, labels=labels, actions=actions, buttons=buttons, fonts=fonts, tag_counts=dict(collections.Counter((c for c, _, _, _, _ in ts))), edit_fields=len(edits))

def parse(source, sevenzip):
    files = source_files(source, sevenzip)
    engine = parse_swf(swf_data(files['anicon_cat.exe'], True))
    scenario = parse_swf(swf_data(files['anicon_cat_data.swf']))
    assert len(engine['texts']) == 7 and len(scenario['texts']) == 4430
    assert scenario['edit_fields'] == 83 and engine['edit_fields'] == 0
    metadata = dict(version=VERSION, sources={k: dict(bytes=len(v), sha256=hashlib.sha256(v).hexdigest()) for k, v in files.items()}, scenario_text_objects=len(scenario['texts']), projector_text_objects=len(engine['texts']), scenario_fonts=len(scenario['fonts']), projector_fonts=len(engine['fonts']), scenario_edit_fields=scenario['edit_fields'])
    return (scenario, engine, metadata)

def extract(source, sevenzip):
    scenario, engine, metadata = parse(source, sevenzip)
    lines, mapping, stats, chapters, unused = render(scenario)
    titles = {t['id']: t for t in engine['texts']}
    titleids = {29: (126, 125), 30: (212, 211), 28: (15, 14)}
    for chapter, ids in titleids.items():
        index = next((i for i, m in enumerate(mapping) if m['chapter'] == chapter))
        line = ' '.join((join_runs(titles[cid]) for cid in ids))
        lines.insert(index, line)
        mapping.insert(index, dict(chapter=chapter, kind='extra_title', source='anicon_cat.exe', ids=list(ids)))
        stats['extra_title'] = stats.get('extra_title', 0) + 1
    for i, m in enumerate(mapping, 1):
        m['line'] = i
    stats['total_lines'] = len(lines)
    assert len(lines) == sum((stats.get(k, 0) for k in ('message', 'choice', 'location_choice', 'title', 'extra_title')))
    metadata.update(statistics=stats, chapters=chapters, consumed_scenario_text_objects=len(scenario['texts']) - len(unused), excluded_scenario_text_objects=len(unused), mapping=mapping)
    return (lines, metadata)
