"""Patch the four native memo tables while retaining IDs, flags, and line coordinates."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import defaultdict
import re
import struct
from mouju_memo_text import FLOWER, SNOW
from mouju_targets import WORDS
TABLES = {'GAME_01.cpk': ('script/12', 'script/13', 222, 80, FLOWER), 'GAME_02.cpk': ('SCRIPT/15', 'SCRIPT/16', 166, 82, SNOW)}
WORD_OVERRIDES = _ptp_config.value('word_overrides_0746f00110')
OPEN = '「『【《（〔〈'
CLOSE = '，。！？；：、」』】》）〕〉…'

def records(data, stride, expected):
    count, start = struct.unpack_from('<II', data)
    assert count == expected and start == 8 and (len(data) == start + stride * count)
    return range(start, len(data), stride)

def value(data, at, capacity):
    slot = data[at:at + capacity]
    end = slot.index(0)
    assert slot[end + 1:] == b'\xff' * (len(slot) - end - 1), (hex(at), slot.hex())
    return slot[:end].decode('utf-8')

def wrap_body(body, slots, layout=None):
    result = []
    for paragraph in body.split('|'):
        tokens = re.findall('\\*\\*|……|[\\s\\S]', paragraph)
        while tokens:
            used, boundary = (0, 0)
            limit = layout.width if layout else 22
            payload = 0
            for index, token in enumerate(tokens):
                used += layout.advance(token) if layout else 6 if token == '**' else len(token)
                payload += len(token.encode('utf-8'))
                if used > limit or payload >= 72:
                    break
                if index == len(tokens) - 1 or (token[-1] not in OPEN and tokens[index + 1][0] not in CLOSE):
                    boundary = index + 1
            assert boundary, paragraph
            result.append(''.join(tokens[:boundary]))
            del tokens[:boundary]
    assert len(result) <= slots, (body, slots, result)
    return result + [''] * (slots - len(result))

def make_tables(archive, names, details, exact, layout=None):
    names_file, details_file, name_stride, detail_stride, prose = TABLES[archive]
    name_out, detail_out = (bytearray(names), bytearray(details))
    detail_rows = defaultdict(list)
    rows = []

    def edit(output, original, file, at, capacity, term, target, role, origin):
        source = value(original, at, capacity)
        if source == target:
            return
        payload = target.encode('utf-8') + b'\x00'
        assert len(payload) <= capacity and (not re.search('[ぁ-ゖァ-ヺー]', target)), (file, term, target)
        output[at:at + capacity] = payload.ljust(capacity, b'\xff')
        assert value(output, at, capacity) == target
        rows.append(dict(archive=archive, file=file, field=at, capacity=capacity, memo_id=term, source=source, target=target, role=role, origin=origin))
    for at in records(details, detail_stride, 487 if archive == 'GAME_01.cpk' else 145):
        term, kind, continued = struct.unpack_from('<3H', details, at)
        assert kind == 1 and continued == int(bool(detail_rows[term])), (term, continued)
        detail_rows[term].append(at + 6)
    for index, at in enumerate(records(names, name_stride, len(prose))):
        second = name_stride - 80
        term, = struct.unpack_from('<H', names, at + second - 2)
        assert term == 601 + index and names[at + name_stride - 36:at + name_stride - 29] == f'memo{index + 1:02d}\x00'.encode('ascii')
        title_capacity = 68 if archive == 'GAME_01.cpk' else 40
        source = value(names, at + 4, title_capacity)
        assert source == value(names, at + second, 40)
        target = WORD_OVERRIDES[source] if source in WORD_OVERRIDES else WORDS[source]
        if source == 'ファザーン王国':
            target = '法扎恩王国'
        origin = '本作 SQLite rengong' if target in exact.get(source, ()) else '本作用语表及剧情校对译文'
        for field, capacity in ((at + 4, title_capacity), (at + second, 40)):
            edit(name_out, names, names_file, field, capacity, term, target, '备忘录词头', origin)
        offsets = detail_rows.pop(term)
        originals = [value(details, field, 72) for field in offsets]
        end = originals.index('フランツの手記') if archive == 'GAME_02.cpk' else len(originals)
        occupied = max((i + 1 for i, text in enumerate(originals[:end]) if text))
        source_body = ''.join(originals[:occupied])
        provided = exact.get(source_body, ())
        body = prose[index]
        origin = '备忘录原文补译；沿用本作 SQLite rengong 专名'
        if len(provided) == 1:
            body, = provided
            origin = '本作 SQLite rengong'
        assert source_body.count('**') == body.count('**'), (term, body)
        body_slots = min(end, layout.rows) if layout else occupied
        if layout and end < len(originals):
            body_slots = end - 1
        translated = wrap_body(body, body_slots, layout) + [''] * (end - body_slots)
        if end < len(originals):
            label, date, notice = originals[end:end + 3]
            assert label == 'フランツの手記' and notice == 'が開放されました。'
            assert re.fullmatch('[０-９]{4}年[０-９]{1,2}月××日', date)
            translated.extend(('弗兰茨的手记', date, '已解锁。'))
            assert not any(originals[end + 3:])
            translated.extend(originals[end + 3:])
        if layout:
            assert all((not line or (index < layout.rows and layout.advance(line) <= layout.width) for index, line in enumerate(translated))), (archive, term, translated)
        for field, target_line in zip(offsets, translated, strict=True):
            edit(detail_out, details, details_file, field, 72, term, target_line, '备忘录释义', origin)
    assert not detail_rows
    for source, output, file in ((names, name_out, names_file), (details, detail_out, details_file)):
        verify_table(source, output, [row for row in rows if row['file'] == file])
    return ({names_file: bytes(name_out), details_file: bytes(detail_out)}, rows)

def verify_table(source, output, rows):
    restored = bytearray(output)
    for row in rows:
        at, size = (row['field'], row['capacity'])
        assert value(source, at, size) == row['source'] and value(output, at, size) == row['target']
        restored[at:at + size] = source[at:at + size]
    assert restored == source
