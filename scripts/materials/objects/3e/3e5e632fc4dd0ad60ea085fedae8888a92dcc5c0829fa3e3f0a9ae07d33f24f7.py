"""Validated Flash 6 scenario and display fields for Bois 星くずと鉄くずの箱庭."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import hashlib
from html.parser import HTMLParser
import pathlib
import re
import struct
import subprocess
import zlib
from pnm_pc_extract import action_blocks, assignments, read_actions
from swf_definetext_text import BR
VERSION = 'bois-hosi-avm1-1'
ARCHIVE_GAME = 'karin-hosi-preservation/site_mirror/bois/ss_hosi_mst/001_bois_ss'

def read_source(source, member, sevenzip):
    source = pathlib.Path(source)
    if source.is_file():
        result = subprocess.run([str(sevenzip), 'e', '-so', '-y', str(source), (ARCHIVE_GAME + '/' + member).replace('/', '\\')], capture_output=True, check=True)
        assert result.stdout, 'archive member missing: ' + member
        return result.stdout
    for base in (source, source / ARCHIVE_GAME, source / ARCHIVE_GAME.split('/', 1)[1]):
        candidate = base / member
        if candidate.is_file():
            return candidate.read_bytes()
    raise FileNotFoundError(member)

def decompress_swf(raw):
    assert raw[:3] in (b'FWS', b'CWS') and raw[3] == 6
    if raw[:3] == b'CWS':
        decoder = zlib.decompressobj()
        body = decoder.decompress(raw[8:]) + decoder.flush()
        assert decoder.eof and (not decoder.unused_data)
        data = b'FWS' + raw[3:8] + body
    else:
        data = raw
    assert len(data) == struct.unpack_from('<I', data, 4)[0]
    return data

def tags(data, start, end, owner=0):
    p, frame = (start, 1)
    while p < end:
        header, = struct.unpack_from('<H', data, p)
        p += 2
        code, size = (header >> 6, header & 63)
        if size == 63:
            size, = struct.unpack_from('<I', data, p)
            p += 4
        assert p + size <= end
        yield (code, p, size, owner, frame)
        if code == 39:
            sprite, = struct.unpack_from('<H', data, p)
            yield from tags(data, p + 4, p + size, sprite)
        elif code == 1:
            frame += 1
        p += size
        if code == 0:
            assert p == end
            return
    raise ValueError('SWF End tag missing')

def edit_text(data, p, size):
    cid, = struct.unpack_from('<H', data, p)
    reader = BR(data, p + 2)
    reader.rect()
    reader.align()
    flags, = struct.unpack_from('>H', data, reader.p)
    q = reader.p + 2

    def string(q):
        end = data.index(0, q, p + size)
        return (data[q:end].decode('utf-8'), end + 1)
    if flags & 256:
        q += 2
    if flags & 128:
        _, q = string(q)
    if flags & 256:
        q += 2
    if flags & 1024:
        q += 4
    if flags & 512:
        q += 2
    if flags & 32:
        q += 9
    variable, q = string(q)
    text, q = string(q) if flags & 32768 else ('', q)
    assert q == p + size
    return dict(id=cid, variable=variable, text=text, html=bool(flags & 2))

class VisibleHTML(HTMLParser):

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, text):
        self.parts.append(text)

def parse(source, sevenzip):
    raw = read_source(source, 'sys/scriptdata.swf', sevenzip)
    data = decompress_swf(raw)
    tables = collections.defaultdict(dict)
    records, overrides, action_counts = ([], [], {})
    blocks = list(action_blocks(data))
    assert [frame for frame, _, _ in blocks] == list(range(1, 11))
    for frame, offset, block in blocks:
        actions = list(read_actions(block))
        action_counts[frame] = len(actions)
        initializers = actions
        if frame == 10:
            assert actions[1][1:] == (7, b'')
            initializers = actions[:1] + actions[2:]
        for off, path, key, value in assignments(initializers, strict=frame in (2, 3, 4, 9, 10)):
            row = dict(frame=frame, offset=offset + off, path=path, key=key, value=value)
            records.append(row)
            if len(path) == 2:
                table = tables[path[1]]
                if key in table:
                    assert path[1] == 'charaNum' and table[key]['value'] == value
                    overrides.append(dict(table=path[1], key=key, offset=row['offset']))
                table[key] = row
    expected = set(range(1, 4206))
    for name in ('serifulist', 'elements', 'charaNum'):
        assert set(tables[name]) == expected, name
    assert set(tables['title']) == set(range(1, 10))
    chapters = []
    for chapter, title in tables['title'].items():
        limits = tables['implist' + str(chapter)]
        chapters.append(dict(chapter=chapter, start=limits[0]['value'], end=limits[1]['value'], title=title['value'], title_offset=title['offset']))
    assert chapters[0]['start'] == 1 and chapters[-1]['end'] == 4205
    assert all((a['end'] + 1 == b['start'] for a, b in zip(chapters, chapters[1:])))
    assert sum((len(r['value']) == 9 for r in tables['elements'].values())) == 11
    assert all((len(r['value']) in (4, 9) for r in tables['elements'].values()))
    engine_raw = read_source(source, 'boisWeb_01.swf', sevenzip)
    engine = decompress_swf(engine_raw)
    start = 8 + (5 + 4 * (engine[8] >> 3) + 7) // 8 + 4
    all_tags = list(tags(engine, start, len(engine)))
    fields = {r['id']: r for c, p, n, _, _ in all_tags if c == 37 for r in [edit_text(engine, p, n)]}
    assert fields[403]['variable'] == 'serifu2'
    assert fields[570]['variable'] == 'serifu2'
    assert fields[419]['variable'] == fields[424]['variable'] == 'b'
    assert not fields[423]['variable'] and fields[423]['html']
    placements = [(frame, struct.unpack_from('<H', engine, p + 3)[0]) for c, p, n, owner, frame in all_tags if c == 26 and owner == 425 and engine[p] & 2]
    assert (12, 419) in placements and (96, 423) in placements and ((96, 424) in placements)
    visible = VisibleHTML()
    visible.feed(fields[423]['text'])
    closing = ''.join(visible.parts)
    assert closing == 'to be continued....'
    metadata = dict(version=VERSION, scenario_sha256=hashlib.sha256(raw).hexdigest(), engine_sha256=hashlib.sha256(engine_raw).hexdigest(), initializer_assignments=len(records), action_counts=action_counts, overrides=overrides, engine_text_fields=len(fields), engine_static_text_fields=sum((c in (11, 33) for c, _, _, _, _ in all_tags)))
    return (tables, chapters, closing, metadata)

def join_box(text):
    return text.replace('\r', '').replace('\n', '')

def split_name(text):
    match = re.match('^【[^】]+】(?:[\\u3000 ]*【[^】]+】)*', text)
    if not match:
        return ('', join_box(text))
    name = match[0].replace('【', '').replace('】', '')
    return (name, join_box(text[match.end():]))

def associate(name, text):
    if not name:
        return text
    if not text:
        return ''
    if text.lstrip().startswith(('「', '『', '（', '(', '”', '“')):
        return name + text
    return name + '「' + text + '」'

def render(tables, chapters, closing):
    lines, mapping = ([], [])
    stat = collections.Counter()

    def emit(text, kind, source):
        assert text and '\r' not in text and ('\n' not in text)
        assert '�' not in text and (not any((57344 <= ord(c) <= 63743 for c in text)))
        assert not any((ord(c) < 32 for c in text))
        lines.append(text)
        mapping.append(dict(line=len(lines), kind=kind, **source))
        stat[kind] += 1
    for chapter in chapters:
        chap = chapter['chapter']
        title = join_box(chapter['title'])
        emit(title, 'chapter_title', dict(chapter=chap, offset=chapter['title_offset']))
        for seq in range(chapter['start'], chapter['end'] + 1):
            row, element = (tables['serifulist'][seq], tables['elements'][seq])
            name, body = split_name(row['value'])
            source = dict(chapter=chap, seq=seq, offset=row['offset'], speaker=name)
            if name:
                stat['named_record'] += 1
            if body:
                emit(associate(name, body), 'message', source)
            else:
                assert len(element['value']) == 9 and name
                stat['speaker_only_prompt'] += 1
            if len(element['value']) == 9:
                arr = element['value']
                assert arr[3] == '' and all((isinstance(s, str) for s in arr[4:6]))
                assert all((type(n) is int and n in tables['serifulist'] for n in arr[6:8]))
                for slot in (4, 5):
                    emit(associate(name, join_box(arr[slot])), 'choice', dict(chapter=chap, seq=seq, offset=element['offset'], slot=slot, target=arr[slot + 2], speaker=name))
                stat['choice_blocks'] += 1
        emit(title + closing, 'chapter_closing', dict(chapter=chap, sprite=425, frame=96))
    assert len(lines) == stat['message'] + stat['choice'] + stat['chapter_title'] + stat['chapter_closing']
    stat['total_lines'] = len(lines)
    stat['multi_segment_pages'] = 0
    return (lines, mapping, dict(stat))
