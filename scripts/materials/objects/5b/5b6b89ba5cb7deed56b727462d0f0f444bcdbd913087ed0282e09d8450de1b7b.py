"""Build and read back a native script candidate; dictionary integration is separate."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import struct
import sys
from audit_shini_translation import shini
from prepare_shini import archive
from build_distortedcode_zh import read_operands, pack_archive
sys.path.insert(0, _ptp_config.value('input_1e3f8a3068'))
from semantic_wrap import plan_wrap
sys.path.insert(0, str(Path(_ptp_config.value('input_479153f678'))))
import jieba
jieba.setLogLevel(40)
jieba.dt.tmp_dir = str(Path(_ptp_config.value('input_479153f678')))
for word in ('悠希', '夏目悠希', '夏目', '路易斯', '罗莎', '威廉', '亚瑟', '纱夜', '远野纱夜', '远野十夜', '远野白雪', '远野椿姬', '太宰知惠', '千代', '桐岛七葵', '宫泽夏帆', '日生光', '卧待春夫', '伊利亚·尼古拉耶维奇·梅什金', '威廉·猫田', '黑裙少女', '笼中鸟', '荆棘之门', '本职工作', '橱窗', '毛绒玩具', '商店街', '钟楼', '森林深处', '女王的城堡', '设陷阱', '男高音', '熟面孔', '直升式', '金发', '苍色', '翡翠眼眸'):
    jieba.add_word(word, freq=1000000)
CTRL = re.compile('(#[^#]{0,80}#|@[zZ0]|\\\\[ndu]|%s|\\$)')
VISIBLE_CTRL = re.compile('#[^#]{0,80}#|@[zZ0]|\\\\[du]|\\$')
SOFT_BREAK = '\\n'
AFTER_PUNCT = '，。！？：；、,.;:!?」』）》…—'
BEFORE_PUNCT = '「『（《【'
SENTENCE_END = '。！？!?'
FIRST_TIER_PAUSE = '，,'
OTHER_PUNCT = '；：、;:'
OPENING = '「『（《【([{“‘'
CLOSING = '」』）》】)]}”’'
WEAK_ENDINGS = set('的地得了着过和与或把被在对从向为而但及')
WEAK_STARTS = set('的地得了着过')
MAX_FULL_LINES = 17
NAME_MACRO_CELLS = 8
BOX_GEOMETRY = {'FULL_WINDOW_ON': {'width_px': 1856, 'height_px': 1024}, 'FULL_WINDOW_FRAME_ON': {'width_px': 1856, 'height_px': 1024}, 'NORMAL_WINDOW_ON': {'width_px': 1760, 'height_px': 1024}, 'CENTER_WINDOW_SMALL_ON': {'width_px': 1600, 'height_px': 1024}, 'CENTER_WINDOW_SMALL_FRAME_ON': {'width_px': 1600, 'height_px': 1024}, 'CENTER_WINDOW_LARGE_ON': {'width_px': 1600, 'height_px': 1024}, 'CENTER_WINDOW_LARGE_FRAME_ON': {'width_px': 1600, 'height_px': 1024}}
PROTECTED_TERMS = _ptp_config.value('protected_terms_a44edac631')
EMPHASIS = _ptp_config.value('emphasis_c8fc7a74bc')
NAME_EDITS = _ptp_config.value('name_edits_e806b1cac0')

def text_target(row, raw, events):
    t = row['translation']
    loc = (row['script'], row['id'])
    assert t and (not any((c in t for c in '\x00\r\n\\@$#%')))
    if '\u200b' in t:
        assert loc == ('2-16', 219) and t.count('\u200b') == 2 and ('时\u200b\u200b间' in t)
        events.append({'where': loc, 'reason': 'Two U+200B between the characters of a word', 'original': t})
        t = t.replace('时\u200b\u200b间', '时间')
    if '%s' in raw:
        t = t.replace('纱夜', '%s')
        if loc in NAME_EDITS:
            old, new = NAME_EDITS[loc]
            assert t.count(old) == 1
            events.append({'where': loc, 'reason': 'Retain native dynamic name where the translator used a pronoun', 'old': old, 'new': new})
            t = t.replace(old, new)
        assert t.count('%s') == raw.count('%s'), (loc, t, raw)
    return t

def _visible_width(text):
    width = 0.0
    pos = 0
    while pos < len(text):
        if text.startswith('%s', pos):
            width += NAME_MACRO_CELLS
            pos += 2
            continue
        char = text[pos]
        if char == '\u200b':
            pos += 1
            continue
        try:
            width += 0.5 if len(char.encode('cp932')) == 1 else 1.0
        except UnicodeError:
            width += 1.0
        pos += 1
    return width

def _protected_cut(flat, cut):
    if cut <= 0 or cut >= len(flat):
        return True
    left, right = (flat[:cut], flat[cut:])
    if left.endswith('%') and right.startswith('s'):
        return True
    if re.search("[A-Za-z0-9][._\\'’-]*$", left) and re.match('^[A-Za-z0-9]', right):
        return True
    for term in PROTECTED_TERMS | set(EMPHASIS.values()):
        start = max(0, cut - len(term) + 1)
        for begin in range(start, cut):
            inside = cut - begin
            if inside < len(term) and flat.startswith(term, begin) and (begin + len(term) > cut):
                return True
    return False

def _wrap_boundary(flat, cut, line_count):
    if _protected_cut(flat, cut):
        return None
    left, right = (flat[:cut], flat[cut:])
    if not left or not right or left[-1] in OPENING or (right[0] in CLOSING):
        return None
    if left[-1] in WEAK_ENDINGS or right[0] in WEAK_STARTS:
        return None
    if right[0] in AFTER_PUNCT or left[-1] in BEFORE_PUNCT:
        return None
    before_closers = left.rstrip(CLOSING)
    punctuation = before_closers[-1] if before_closers else ''
    if left[-1].isspace():
        punctuation = ' '
    total = _visible_width(flat)
    ideal = total / line_count
    current = _visible_width(left)
    remainder = total - current
    nearest = max(1, min(line_count - 1, round(current / max(ideal, 0.01))))
    distance = abs(current - nearest * ideal)
    short_row = int(min(current, remainder) < max(8.0, ideal * 0.45))
    left_average = current / nearest
    right_average = remainder / max(1, line_count - nearest)
    severe_imbalance = int(max(left_average, right_average) > 1.8 * max(0.01, min(left_average, right_average)))
    imbalance = int(distance > max(3.0, ideal * 0.35))
    if punctuation in SENTENCE_END or punctuation in FIRST_TIER_PAUSE:
        return (short_row, severe_imbalance * 3 + imbalance, 0)
    if punctuation in OTHER_PUNCT:
        return (short_row, severe_imbalance * 3 + imbalance, 1)
    if punctuation in '…—–-':
        return (short_row, severe_imbalance * 3 + imbalance, 3)
    return (short_row, severe_imbalance * 3 + imbalance, 2)

def _atoms(flat):
    out = []
    i = 0
    protected = sorted(PROTECTED_TERMS | set(EMPHASIS.values()), key=lambda value: (-len(value), value))
    while i < len(flat):
        if flat.startswith('%s', i):
            out.append('%s')
            i += 2
            continue
        punctuation_run = re.match('[.…—–-]{2,}', flat[i:])
        if punctuation_run:
            token = punctuation_run.group(0)
            out.append(token)
            i += len(token)
            continue
        term = next((value for value in protected if flat.startswith(value, i)), None)
        if term:
            out.append(term)
            i += len(term)
            continue
        next_break = len(flat)
        macro = flat.find('%s', i)
        if macro >= 0:
            next_break = min(next_break, macro)
        for value in protected:
            at = flat.find(value, i + 1)
            if at >= 0:
                next_break = min(next_break, at)
        run = flat[i:next_break]
        tokens = list(jieba.cut(run, HMM=False))
        if not tokens:
            tokens = [flat[i]]
            next_break = i + 1
        assert ''.join(tokens) == run, (flat, run, tokens)
        out.extend(tokens)
        i = next_break
    assert ''.join(out) == flat, (flat, out)
    return out

def _soft_reflow(raw, markup, text, loc, width_limit, max_lines, report):
    source_parts = raw.split(SOFT_BREAK)
    leading = 0
    while leading < len(source_parts) and (not VISIBLE_CTRL.sub('', source_parts[leading]).strip(' \u3000')):
        leading += 1
    visible_source = [VISIBLE_CTRL.sub('', part).strip(' \u3000') for part in source_parts[leading:]]
    visible_source = [part for part in visible_source if part]
    if not visible_source:
        if report is not None:
            report.append({'where': loc, 'status': 'preserved', 'reason': 'source field contains positioning rows but no visible body'})
        return markup
    translated_characters = len(text.replace('%s', '名').replace('\u200b', ''))
    evaluate_single_row = translated_characters > 15 and len(visible_source) == 1
    if len(visible_source) < 2 and (not evaluate_single_row) and (_visible_width(text) <= width_limit):
        return markup
    body_parts = source_parts[leading:]
    nonempty = [i for i, part in enumerate(body_parts) if VISIBLE_CTRL.sub('', part).strip(' \u3000')]
    if any((not VISIBLE_CTRL.sub('', body_parts[i]).strip(' \u3000') for i in range(nonempty[0], nonempty[-1] + 1))):
        if report is not None:
            report.append({'where': loc, 'status': 'preserved', 'reason': 'source contains an interior empty layout row'})
        return markup
    kept_prefix = ''
    tail = markup
    while tail.startswith(SOFT_BREAK):
        kept_prefix += SOFT_BREAK
        tail = tail[len(SOFT_BREAK):]
    chunks = []
    controls = []
    offset = 0
    sequence = 0
    cursor = 0
    for match in CTRL.finditer(tail):
        literal = tail[cursor:match.start()]
        chunks.append(literal)
        offset += len(literal)
        token = match.group(0)
        if token == SOFT_BREAK:
            pass
        elif token == '%s':
            chunks.append(token)
            offset += len(token)
        else:
            controls.append((offset, sequence, token))
            sequence += 1
        cursor = match.end()
    literal = tail[cursor:]
    chunks.append(literal)
    flat = ''.join(chunks)
    assert flat == text, (loc, flat, text)
    old_cuts = []
    cursor = 0
    visible_line = ''
    for segment in re.split(f'({re.escape(SOFT_BREAK)})', tail):
        if segment == SOFT_BREAK:
            if visible_line:
                cursor += len(visible_line)
                old_cuts.append(cursor)
                visible_line = ''
            continue
        visible_line += CTRL.sub(lambda m: '' if m.group(0) != '%s' else '%s', segment)
    body_line_count = max(1, len(visible_source))
    if len(old_cuts) != body_line_count - 1:
        total = max(1, _visible_width(flat))
        old_cuts = []
        accumulated = 0.0
        source_widths = [_visible_width(part) for part in visible_source]
        if not source_widths:
            source_widths = [total]
        for part_width in source_widths[:-1]:
            accumulated += part_width
            target = total * accumulated / max(1.0, sum(source_widths))
            old_cuts.append(min(range(1, len(flat)), key=lambda p: (abs(_visible_width(flat[:p]) - target), p)))
    old_cuts = sorted(set((cut for cut in old_cuts if 0 < cut < len(flat))))
    total_width = _visible_width(flat)
    minimum = max(1, int((total_width + width_limit - 1e-09) // width_limit))
    if total_width > minimum * width_limit:
        minimum += 1
    punctuation_review_rows = 1
    if evaluate_single_row and minimum == 1:
        for cut in range(1, len(flat)):
            boundary = _wrap_boundary(flat, cut, 2)
            if boundary is None or boundary[0] != 0 or boundary[1] != 0 or (boundary[2] != 0):
                continue
            left_width = _visible_width(flat[:cut])
            right_width = _visible_width(flat[cut:])
            if max(left_width, right_width) <= width_limit and min(left_width, right_width) >= 8.0:
                punctuation_review_rows = 2
                break
    capacity = max_lines - len(kept_prefix)
    if capacity < 1:
        if report is not None:
            report.append({'where': loc, 'status': 'preserved', 'reason': 'positioning rows consume the text box'})
        return markup
    desired = min(capacity, max(body_line_count, minimum, punctuation_review_rows))
    if desired < minimum:
        if report is not None:
            report.append({'where': loc, 'status': 'overflow', 'reason': 'text exceeds the remaining vertical capacity', 'required_lines': minimum, 'available_lines': capacity})
        return markup
    plan = None
    line_counts = list(range(desired, minimum - 1, -1))
    line_counts.extend(range(desired + 1, capacity + 1))
    for line_count in line_counts:
        if line_count == 1:
            from semantic_wrap import WrapPlan
            plan = WrapPlan((flat,), (_visible_width(flat),), ())
            break
        baseline = []
        cuts = old_cuts[:]
        if len(cuts) != line_count - 1:
            cuts = [round(len(flat) * i / line_count) for i in range(1, line_count)]
        starts = [0] + cuts
        ends = cuts + [len(flat)]
        baseline = [flat[a:b] for a, b in zip(starts, ends)]
        baseline = [line if line else ' ' for line in baseline]
        candidate = plan_wrap(source_lines=[part for part in visible_source[:line_count]] if len(visible_source) >= line_count else visible_source + [visible_source[-1]] * (line_count - len(visible_source)), baseline_lines=baseline, atoms=_atoms(flat), measure=_visible_width, boundary_cost=lambda left, right: _wrap_boundary(flat, len(left), line_count), width_limit=width_limit, span_valid=lambda line, row: _visible_width(line) >= 8.0 or line_count == 1)
        if candidate is not None:
            plan = candidate
            break
    if plan is None:
        if report is not None:
            report.append({'where': loc, 'status': 'preserved', 'reason': 'no readable partition within native width'})
        return markup
    additions = iter(plan.cuts)
    next_cut = next(additions, None)
    by_offset = {}
    for position, order, token in controls:
        by_offset.setdefault(position, []).append((order, token))
    output = [kept_prefix]
    for position in range(len(flat) + 1):
        for _, token in sorted(by_offset.get(position, [])):
            output.append(token)
        while next_cut == position:
            output.append(SOFT_BREAK)
            next_cut = next(additions, None)
        if position < len(flat):
            output.append(flat[position])
    result = ''.join(output)
    assert next_cut is None
    assert VISIBLE_CTRL.sub('', result.replace(SOFT_BREAK, '')) == text
    assert [x for x in CTRL.findall(markup) if x != SOFT_BREAK] == [x for x in CTRL.findall(result) if x != SOFT_BREAK]
    if report is not None:
        report.append({'where': loc, 'status': 'reflowed' if result != markup else 'unchanged', 'source_body_lines': body_line_count, 'target_body_lines': len(plan.lines), 'positioning_rows': len(kept_prefix), 'width_limit_cells': width_limit, 'line_widths_cells': [round(value, 2) for value in plan.widths], 'lines': list(plan.lines), 'cuts': list(plan.cuts)})
    return result

def rebuild_markup(raw, t, loc, *, width_limit=26.0, max_lines=MAX_FULL_LINES, layout_report=None):
    parts = CTRL.split(raw)
    src_len = sum((len(p) for p in parts[::2]))
    target_len = len(t)
    assert src_len and target_len
    markers = []
    source_at = 0
    for i, marker in enumerate(parts[1::2]):
        source_at += len(parts[2 * i])
        markers.append((marker, source_at))
    fixed = {}
    ts = [m.start() for m in re.finditer('%s', t)]
    for j, pos in zip((j for j, (code, _) in enumerate(markers) if code == '%s'), ts):
        fixed[j] = (pos, pos + 2)
    dollars = [j for j, (code, _) in enumerate(markers) if code == '$']
    assert len(dollars) % 2 == 0
    for a, b in zip(dollars[::2], dollars[1::2]):
        assert b == a + 1, (loc, parts)
        source = parts[2 * a + 2]
        term = EMPHASIS[source]
        left = next((fixed[j][1] for j in range(a - 1, -1, -1) if j in fixed), 0)
        right = next((fixed[j][0] for j in range(b + 1, len(markers)) if j in fixed), target_len)
        candidates = [m.start() for m in re.finditer(re.escape(term), t) if left <= m.start() and m.end() <= right]
        if not candidates:
            raise ValueError((loc, source, term, t, left, right))
        proportion = target_len * markers[a][1] / src_len
        selected = min(candidates, key=lambda i: (abs(i - proportion), i))
        fixed[a] = (selected, selected)
        fixed[b] = (selected + len(term), selected + len(term))
    for i, (marker, p) in enumerate(markers):
        if i in fixed:
            continue
        if p == 0:
            fixed[i] = (0, 0)
        elif p == src_len:
            fixed[i] = (target_len, target_len)
    last = 0
    prev_src = 0
    acc = []
    emph = []
    for i, (marker, boundary) in enumerate(markers):
        if i in fixed:
            index, next_index = fixed[i]
        else:
            j = next((j for j in range(i + 1, len(markers)) if j in fixed), len(markers))
            right = fixed[j][0] if j < len(markers) else target_len
            right_src = markers[j][1] if j < len(markers) else src_len
            assert last <= right, (loc, markers, t)
            if boundary == prev_src:
                index = last
            else:
                ideal = last + (right - last) * (boundary - prev_src) / max(1, right_src - prev_src)
                candidates = [k for k in range(last, right + 1) if not any((n < k < n + 2 for n in ts))]
                weight = lambda k: (abs(k - ideal) + 2 * int(k < target_len and t[k] in AFTER_PUNCT) + int(k > 0 and t[k - 1] in BEFORE_PUNCT), k)
                index = min(candidates, key=weight)
            next_index = index
        assert last <= index <= next_index <= target_len, (loc, markers, t)
        piece = t[last:index]
        acc.extend((piece, marker))
        last = next_index
        prev_src = boundary
    suffix = t[last:]
    acc.append(suffix)
    new = ''.join(acc)
    assert CTRL.findall(raw) == CTRL.findall(new), (loc, raw, new)
    visible = VISIBLE_CTRL.sub('', new.replace(SOFT_BREAK, ''))
    assert visible == t, (loc, raw, t, new, visible)
    return _soft_reflow(raw, new, t, loc, width_limit, max_lines, layout_report)

def derive_window_profiles(scripts):
    profiles = {}
    for name, blob in scripts.items():
        ops, error = shini.D.disasm(blob)
        assert not error, (name, error)
        mode = None
        for offset, op, size, ident, args in ops:
            strings = [value for kind, value in args if kind == 3]
            if op == 30 and len(strings) >= 2 and strings[0].upper().endswith('PRG_TEXT.SCR'):
                mode = strings[1] if strings[1] in BOX_GEOMETRY else None
            if op in shini.MSG_OPS and strings:
                geometry = BOX_GEOMETRY.get(mode)
                if geometry is None:
                    geometry = {'width_px': 1600, 'height_px': 1024}
                    label = 'conservative_center'
                else:
                    label = mode
                width_cells = geometry['width_px'] // 60
                max_rows = geometry['height_px'] // 60
                profiles[name, offset] = {'mode': label, 'width_limit': float(width_cells), 'max_lines': max_rows, 'geometry': geometry}
    return profiles

def candidate(work):
    counts = Counter()
    events = []
    edits = defaultdict(dict)
    font = json.loads((work / 'font_candidate/font_summary.json').read_text('utf-8'))
    mapping = {k: bytes.fromhex(v) for k, v in font['text_encoding'].items()}
    reverse = {bytes.fromhex(row['code']): row['char'] for row in font['extension']}

    def encode(t):
        return b''.join((mapping[c] if c in mapping else c.encode('cp932') for c in t))

    def decode(raw):
        pieces = []
        i = 0
        while i < len(raw):
            length = 2 if 129 <= raw[i] <= 159 or 224 <= raw[i] <= 252 else 1
            code = raw[i:i + length]
            pieces.append(reverse.get(code) or code.decode('cp932'))
            i += length
        return ''.join(pieces)
    entries, data = archive.load(work / 'resources/SCRDATA.BIN', work / 'resources/SCRDATA.ARC')
    source_scripts = {entry['name']: archive.unpack_entry(data, entry) for entry in entries}
    profiles = derive_window_profiles(source_scripts)
    layout_report = []
    with (work / 'aligned_rows.jsonl').open(encoding='utf-8') as f:
        for line in f:
            row = json.loads(line)
            source = row['original']
            raw, separator, flag = source.rpartition(',') if row['op'] == 92 else (source, '', '')
            assert raw and (row['op'] != 92 or separator)
            target = text_target(row, raw, events)
            if row['op'] == 92:
                assert ',' not in target
            loc = (row['script'], row['id'])
            profile = profiles.get((row['script'], row['offset']), {})
            new = rebuild_markup(raw, target, loc, width_limit=profile.get('width_limit', 26.0), max_lines=profile.get('max_lines', MAX_FULL_LINES), layout_report=layout_report) + separator + flag
            key = (row['offset'], row['operand'])
            assert key not in edits[row['script']]
            raw_bytes = encode(new)
            assert decode(raw_bytes) == new, (loc, new, decode(raw_bytes))
            edits[row['script']][key] = (source, raw_bytes)
            counts[f"op_{row['op']:03x}"] += 1
    output = {}
    for entry in entries:
        name = entry['name']
        body = archive.unpack_entry(data, entry)
        ops, error = shini.D.disasm(body)
        assert not error
        pending = dict(edits[name])
        rebuilt = bytearray(body[:16])
        expected = []
        for offset, op, size, ident, args in ops:
            old = read_operands(body, offset, size)
            new = []
            serialized = bytearray()
            for oi, (kind, payload) in enumerate(old):
                candidate = pending.pop((offset, oi), None)
                if candidate is not None:
                    source, value = candidate
                    assert kind == 3 and payload.decode('cp932') == source
                    payload = value
                serialized.append(kind)
                serialized.extend(payload)
                if kind == 3:
                    serialized.append(0)
                new.append((kind, payload))
            expected.append((op, ident, new))
            rebuilt.extend(struct.pack('<HHH', op, len(serialized) + 6, ident))
            rebuilt.extend(serialized)
        assert not pending, name
        end = ops[-1][0] + ops[-1][2] if ops else 16
        rebuilt.extend(body[end:])
        actual, error = shini.D.disasm(rebuilt)
        assert not error and len(actual) == len(ops)
        for (offset, op, size, ident, args), (old_op, old_ident, ops_expected) in zip(actual, expected):
            assert (op, ident) == (old_op, old_ident) and read_operands(rebuilt, offset, size) == ops_expected
        counts['checked_instructions'] += len(ops)
        counts['modified_scripts'] += bool(edits[name])
        output[name] = bytes(rebuilt)
    assert len(events) == 7
    dir = work / 'script_candidate'
    dir.mkdir(exist_ok=True)
    index, blob = pack_archive(entries, output)
    (dir / 'SCRDATA.BIN').write_bytes(index)
    (dir / 'SCRDATA.ARC').write_bytes(blob)
    r_entries, r_data = archive.load(dir / 'SCRDATA.BIN', dir / 'SCRDATA.ARC')
    assert list(output) == [e['name'] for e in r_entries]
    assert all((archive.unpack_entry(r_data, e) == output[e['name']] for e in r_entries))
    layout_counts = Counter((row['status'] for row in layout_report))
    result = {'coverage': dict(counts), 'adaptations': events, 'layout': {'geometry': BOX_GEOMETRY, 'max_lines_by_geometry': {mode: geometry['height_px'] // 60 for mode, geometry in BOX_GEOMETRY.items()}, 'width_limit_cells_by_geometry': {mode: geometry['width_px'] // 60 for mode, geometry in BOX_GEOMETRY.items()}, 'reflow_status_counts': dict(layout_counts), 'records': layout_report, 'source_line_statistics': {'eligible_reflow_records': sum((row.get('status') == 'reflowed' for row in layout_report)), 'preserved_exception_records': sum((row.get('status') == 'preserved' for row in layout_report)), 'overflow_records': sum((row.get('status') == 'overflow' for row in layout_report))}}, 'dictionary_integrated': False, 'runtime_tested': False}
    (dir / 'script_summary.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Draft archive readback PASS', json.dumps(counts, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    candidate(p.parse_args().work)
