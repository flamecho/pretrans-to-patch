"""Reflow the previously localized dialogue in its original native page slots."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter, defaultdict
from functools import lru_cache
import json
import re
from bws_ffu_font import read_uf, utf8key
from ghp_stcm_rewrite import layout
from mouju_memo import CLOSE, OPEN
from mouju_targets import MARK, NAME, SEMANTIC
from stcm_typed_rewrite import u
CANVAS = (58, 74, 1753, 986)
TEXT_START = 176
TEXT_RIGHT = 1620
STANDARD_STEP = 31 * CANVAS[2] / 960
LIMIT = (TEXT_RIGHT - TEXT_START) / STANDARD_STEP
PROFILE = {'eden_capture': '.screenshots/Mouju_20261123_194648_window.png', 'canvas_xywh_px': CANVAS, 'text_start_px': TEXT_START, 'text_right_safe_px': TEXT_RIGHT, 'full_width_step_eden_px': STANDARD_STEP, 'line_limit_in_full_width_steps': LIMIT, 'native_standard_step': 31, 'coordinates_reference_width': 960, 'runtime_tested': False}
CLOSE += ',.!?;:)]}”’'
OPEN += '([{“‘'
ALLOWED = re.compile('#Color\\[[017]\\]|#Name\\[[12]\\]|!\\[\\d+\\]|!e')
UNSUPPORTED = re.compile('#[A-Za-z]|[\\x00-\\x1f]')
PIECES = re.compile(MARK.pattern + '|……|——|[A-Za-z0-9]+|[\\s\\S]')

def load_groups(work, legacy_report):
    scripts = defaultdict(list)
    with (work / 'aligned_rows.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            row = json.loads(line)
            if row['kind'] == 'B':
                scripts[row['archive'] + '.cpk', row['file']].append(row)
    additions = defaultdict(Counter)
    for row in legacy_report['targets']['additions']:
        additions[row['archive'] + '.cpk', row['file']][row['owner']] += 1
    return (scripts, additions)

def current_positions(original, current, additions):
    before, _ = layout(original, u(original, 40))
    after, _ = layout(current, u(current, 40))
    iterator = iter(after.items())
    positions, extra = ({}, {})
    for old, (old_op, count, _) in before.items():
        new, (new_op, new_count, _) = next(iterator)
        assert new_count == count and (old_op == new_op or 4096 <= old_op < 1073741824), (old, new)
        positions[old] = new
        extra[old] = []
        for _ in range(additions[old]):
            added, (op, params, _) = next(iterator)
            assert (old_op, op, params) == (1210, 1210, 1)
            extra[old].append(added)
    assert next(iterator, None) is None
    return (positions, extra, before)

def text_field(data, command, index):
    at = u(data, command + 12 + 12 * index)
    kind, words, one, length = (u(data, at + offset) for offset in (0, 4, 8, 12))
    assert kind == 0 and one == 1 and (length == words * 4)
    blob = data[at + 16:at + 16 + length]
    assert not any(blob[blob.index(0):])
    return (at, blob.rstrip(b'\x00').decode('utf-8'))

def group_fields(original, current, group, positions, added, commands):
    owner = group[0][4]
    opcode, count, _ = commands[owner]
    if opcode == 1210:
        assert all((commands[line_owner][:2] == (1210, 1) for _, _, _, _, line_owner in group))
        return [text_field(current, command, 0) for _, _, _, _, line_owner in group for command in (positions[line_owner], *added[line_owner])]
    if (count == 4 and opcode == 1223 or (count == 8 and opcode >= 4096)) and all((line[4] == owner for line in group)):
        fields = {line[0] for line in group}
        candidates = (range(1, 4),) if count == 4 else (range(1, 4), range(5, 8))
        for indexes in candidates:
            if fields <= {u(original, owner + 12 + 12 * index) for index in indexes}:
                return [text_field(current, positions[owner], index) for index in indexes]
    return None

def measure_factory(font_paths):
    fonts = [read_uf(path.read_bytes()) for path in font_paths]

    @lru_cache(maxsize=8192)
    def measure(token):
        if NAME.fullmatch(token):
            return 6.0
        value = MARK.sub('', token)
        ratios = []
        for font, normal in zip(fonts, (58, 84), strict=True):
            ratios.append(sum((font.glyphs[font.mapping[utf8key(char)]][0] for char in value)) / normal)
        return max(ratios)
    return measure

def reflow(parts, measure, limit=LIMIT, close=CLOSE):
    initial = [part.startswith('#Color[0]') for part in parts]
    body = [part.removeprefix('#Color[0]') if prefix else part for part, prefix in zip(parts, initial, strict=True)]
    joined = ''.join(body)
    if not joined.strip() or UNSUPPORTED.search(MARK.sub('', joined)) or any((not ALLOWED.fullmatch(mark) for mark in MARK.findall(joined))):
        return (parts, '专用控制')
    if '#Color[0]' in joined or (any(initial) and MARK.search(joined) and any((not NAME.fullmatch(mark) for mark in MARK.findall(joined)))):
        return (parts, '专用控制')
    tokens = []
    start = 0
    for match in SEMANTIC.finditer(joined):
        tokens.extend(PIECES.findall(joined[start:match.start()]))
        tokens.append(match[0])
        start = match.end()
    tokens.extend(PIECES.findall(joined[start:]))
    count = len(tokens)
    labels = [MARK.sub('', token) or ('姓' if NAME.fullmatch(token) else '') for token in tokens]
    advances = [0.0]
    for token in tokens:
        advances.append(advances[-1] + measure(token))
    if len(parts) == 1 or advances[-1] == 0:
        return (parts, '单槽')

    def can_break(index):
        left, right = (labels[index - 1], labels[index])
        return left and right and (left[-1] not in OPEN) and (right[0] not in close)

    @lru_cache(maxsize=None)
    def split(start, remaining):
        if count == start:
            return ('',) * remaining
        if remaining and advances[-1] - advances[start] <= limit:
            return (''.join(tokens[start:]),) + ('',) * (remaining - 1)
        if remaining <= 1 or advances[-1] - advances[start] > limit * remaining:
            return None
        for end in range(count - 1, start, -1):
            if advances[end] - advances[start] <= limit and can_break(end):
                rest = split(end, remaining - 1)
                if rest is not None:
                    return (''.join(tokens[start:end]), *rest)
        return None
    result = split(0, len(parts))
    if result is None:
        return (parts, '原槽不足')
    output = ['#Color[0]' + part if prefix else part for part, prefix in zip(result, initial, strict=True)]
    assert MARK.sub('', ''.join(output)) == MARK.sub('', ''.join(parts))
    assert MARK.findall(''.join(result)) == MARK.findall(joined)
    assert Counter(MARK.findall(''.join(output))) == Counter(MARK.findall(''.join(parts)))
    assert [mark for mark in NAME.findall(''.join(output))] == NAME.findall(''.join(parts))
    assert all((sum((measure(token) for token in PIECES.findall(part))) <= limit + 1e-06 for part in output))
    return (output, '已按窗口排字')

def script_targets(original, current, rows, additions, measure):
    positions, extra, commands = current_positions(original, current, additions)
    targets, counts, examples = ({}, Counter(), [])
    for row in rows:
        for group in (row['records'], *row['alternates']):
            fields = group_fields(original, current, group, positions, extra, commands)
            if fields is None:
                counts['非常规消息结构'] += 1
                continue
            parts = [text for _, text in fields]
            new, status = reflow(parts, measure)
            counts[status] += 1
            if parts == new:
                continue
            counts['实际改排'] += 1
            if '卡特莱亚王国#Color[7]入口的喷泉广场' in ''.join(parts):
                examples.append({'script': row['file'], 'before': parts, 'after': new})
            for (field, text), replacement in zip(fields, new, strict=True):
                if text == replacement:
                    continue
                assert targets.setdefault(field, replacement) == replacement, (row['file'], field)
    return (targets, counts, examples)
