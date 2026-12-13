"""Plan punctuation-first soft wraps for the DistortedCode Switch build."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b1c821ee4a as _ptp_config
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sys
WORK = Path(_ptp_config.value('input_149ea8860a'))
BUILD = WORK / 'build'
sys.path.insert(0, _ptp_config.value('input_3c68fe0a92'))
sys.path.insert(1, _ptp_config.value('input_703882a955'))
sys.path.insert(2, _ptp_config.value('input_efc60d68d9'))
from _lib import gss_lsdarc as arc
from _lib.gss_scr3 import disasm
from distortedcode_layout import fit_lines
import jieba
jieba.setLogLevel(40)
jieba.dt.tmp_dir = str(WORK / '.deps')
SOURCE_SYSTEM = {'AUTOEXEC', 'INIT', 'PRG_ROUTE', 'PRG_BG', 'PRG_EFFECT', 'PRG_EFFECTSTOP', 'PRG_NAME', 'PRG_PLATE', 'PRG_STAND', 'PRG_TEXT', 'RELOAD', 'SELECT', 'SELECT2', 'YURASHI', 'NAZOTOKI'}
WIDTH_LIMIT = 27
MIN_REVIEW_LENGTH = 15
MIN_LINE_CELLS = 8.0
SCREEN_TOP = 134.0
SCREEN_BOTTOM = 1080.0
GLYPH_HEIGHT = 58.5
LINE_ADVANCE = 68.0
MAX_DISPLAY_ROWS = int((SCREEN_BOTTOM - SCREEN_TOP - GLYPH_HEIGHT) // LINE_ADVANCE) + 1
OPENING = set('「『（《【([{“‘')
CLOSING = set('」』）》】)]}”’')
CLOSING_PUNCT = set('，。！？；：、,.!?;:')
PRIMARY_PUNCT = set('。！？!?，,、')
SECONDARY_PUNCT = set('；：;:')
PAUSE_PUNCT = set('…—–-')
WEAK_ENDINGS = set('的地得了着过和与或把被在对从向为而但及')
WEAK_STARTS = set('的地得了着过')
LATIN_RUN = re.compile("[A-Za-z0-9][A-Za-z0-9._'’\\-]*")
PUNCT_RUN = re.compile('[。！？!?，,、；：;:…—–\\-]+')
SOFT_BREAK = '\\n'
PAUSE_INCOMPLETE_ENDINGS = _ptp_config.value('pause_incomplete_endings_c4b9c19178')
APPROVED_PAUSE_BREAKS = _ptp_config.value('approved_pause_breaks_31d7841423')
HELD_PAUSE_BREAKS = _ptp_config.value('held_pause_breaks_01796422b0')
PROTECTED_TERMS = _ptp_config.value('protected_terms_27d2578b1c')
for _term in PROTECTED_TERMS:
    jieba.add_word(_term, freq=1000000)

def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def visible_cells(text):
    """Count displayed advance units while keeping dynamic slots atomic."""
    cells = 0.0
    pos = 0
    while pos < len(text):
        if text.startswith('%s', pos):
            cells += 1.0
            pos += 2
            continue
        char = text[pos]
        try:
            cells += 0.5 if len(char.encode('cp932')) == 1 else 1.0
        except UnicodeError:
            cells += 1.0
        pos += 1
    return cells

def expanded_for_measurement(text):
    """Use the default name only for measuring, never for editing text."""
    return text.replace('%s', '澪')

def fit_lines_atomic(text):
    """Wrap by expanded glyphs, then map every cut back around whole `%s` slots."""
    measured = expanded_for_measurement(text)
    cuts = {0: 0}
    source_pos = measured_pos = 0
    while source_pos < len(text):
        if text.startswith('%s', source_pos):
            source_pos += 2
            measured_pos += 1
        else:
            source_pos += 1
            measured_pos += 1
        cuts[measured_pos] = source_pos
    result = []
    measured_pos = 0
    for line in fit_lines(measured):
        next_measured_pos = measured_pos + len(line)
        assert next_measured_pos in cuts
        result.append(text[cuts[measured_pos]:cuts[next_measured_pos]])
        measured_pos = next_measured_pos
    assert measured_pos == len(measured)
    assert ''.join(result) == text
    return result

def tokenize(text):
    """Return display atoms; keep names, Latin runs, pauses and marks intact."""
    result = []
    pos = 0
    while pos < len(text):
        if text.startswith('%s', pos):
            result.append('%s')
            pos += 2
            continue
        match = LATIN_RUN.match(text, pos)
        if match:
            result.append(match.group())
            pos = match.end()
            continue
        match = PUNCT_RUN.match(text, pos)
        if match:
            result.append(match.group())
            pos = match.end()
            continue
        char = text[pos]
        if char in OPENING or char in CLOSING or char.isspace():
            result.append(char)
            pos += 1
            continue
        next_pos = pos + 1
        while next_pos < len(text):
            if text.startswith('%s', next_pos):
                break
            if LATIN_RUN.match(text, next_pos) or PUNCT_RUN.match(text, next_pos):
                break
            if text[next_pos] in OPENING or text[next_pos] in CLOSING or text[next_pos].isspace():
                break
            next_pos += 1
        run = text[pos:next_pos]
        words = list(jieba.cut(run, HMM=False))
        if not words or ''.join(words) != run:
            words = list(run)
        result.extend(words)
        pos = next_pos
    assert ''.join(result) == text
    return result

def split_long_word_atoms(tokens):
    """Expose internal word boundaries only for an otherwise impossible fit."""
    expanded = []
    internal_cuts = set()
    for token in tokens:
        if len(token) > 1 and token not in PROTECTED_TERMS and all(('㐀' <= char <= '鿿' for char in token)):
            expanded.extend(token)
            internal_cuts.update(range(len(expanded) - len(token) + 1, len(expanded)))
        else:
            expanded.append(token)
    return (expanded, internal_cuts)

def boundary_tier(tokens, cut, approved_pause=False):
    """Return a lexicographic cost tier or None for an unsafe boundary."""
    if not 0 < cut < len(tokens):
        return None
    left = ''.join(tokens[:cut])
    right = ''.join(tokens[cut:])
    if not left or not right:
        return None
    if left[-1] in OPENING or right[0] in CLOSING or right[0] in CLOSING_PUNCT or (right[0] in PAUSE_PUNCT):
        return None
    if left[-1] in WEAK_ENDINGS or right[0] in WEAK_STARTS:
        repeated_protected_term = cut < len(tokens) and tokens[cut - 1] == tokens[cut] and (tokens[cut] in PROTECTED_TERMS)
        if not repeated_protected_term:
            return None
    before_closers = left.rstrip(''.join(CLOSING))
    match = re.search('[。！？!?，,、；：;:…—–\\-]+$', before_closers)
    if not match:
        return (1, 0, 0, 0)
    run = match.group()
    if any((char in PRIMARY_PUNCT for char in run)):
        return (0, 0, 0, 0)
    if any((char in SECONDARY_PUNCT for char in run)):
        return (0, 0, 0, 1)
    if any((char in PAUSE_PUNCT for char in run)):
        if approved_pause:
            left_cells = visible_cells(left)
            right_cells = visible_cells(right)
            if left_cells >= MIN_LINE_CELLS and right_cells >= MIN_LINE_CELLS:
                return (0, 0, 1, 0)
            return None
        right_cells = visible_cells(right)
        left_cells = visible_cells(left)
        pause_core = before_closers.rstrip(''.join(PAUSE_PUNCT))
        if left_cells >= MIN_LINE_CELLS and right_cells >= MIN_LINE_CELLS and (not pause_core.endswith(PAUSE_INCOMPLETE_ENDINGS)):
            return (0, 0, 1, 0)
        return None
    return (1, 0, 0, 0)

def approved_pause_cut(tokens, key):
    """Return a reviewed title-specific cut only when both exact sides match."""
    expected = APPROVED_PAUSE_BREAKS.get(key)
    if expected is None:
        return None
    left_expected, right_expected = expected
    if ''.join(tokens) != left_expected + right_expected:
        raise AssertionError((key, 'approved_pause_text_mismatch'))
    left = ''
    for index, token in enumerate(tokens, 1):
        left += token
        if left == left_expected:
            return index
    raise AssertionError((key, 'approved_pause_not_a_token_boundary'))

def is_legal_span(value, minimum_cells):
    if not value or len(fit_lines(expanded_for_measurement(value))) != 1:
        return False
    if visible_cells(value) + 1e-06 < minimum_cells:
        return False
    if value[0] in CLOSING_PUNCT or value[0] in CLOSING:
        return False
    if value[-1] in OPENING:
        return False
    return True

def plan_fixed_rows(text, row_count, key=None):
    """Choose a punctuation-first partition with exactly the native row count."""
    tokens = tokenize(text)
    if row_count <= 1:
        return ((text,), 'semantic_partition') if len(fit_lines_atomic(text)) == 1 else None
    if len(tokens) < row_count:
        fallback_tokens, internal_cuts = split_long_word_atoms(tokens)
        if len(fallback_tokens) < row_count:
            return None
        tokens = fallback_tokens
    else:
        internal_cuts = set()
    original_tokens = tokenize(text)
    original_approved_cut = approved_pause_cut(original_tokens, key) if key is not None else None
    approved_prefix = ''.join(original_tokens[:original_approved_cut]) if original_approved_cut is not None else None
    approved_cut = None
    if approved_prefix is not None:
        prefix = ''
        for index, token in enumerate(tokens, 1):
            prefix += token
            if prefix == approved_prefix:
                approved_cut = index
                break
    cuts = {}
    for index in range(1, len(tokens)):
        tier = boundary_tier(tokens, index, approved_pause=index == approved_cut)
        if tier is not None and index in internal_cuts:
            tier = (tier[0] + 2, *tier[1:])
        cuts[index] = tier
    line_text = {}

    def phrase(start, end):
        key = (start, end)
        if key not in line_text:
            line_text[key] = ''.join(tokens[start:end])
        return line_text[key]

    @lru_cache(maxsize=None)
    def solve(start, rows_left, minimum_cells):
        if rows_left == 1:
            line = phrase(start, len(tokens))
            if not is_legal_span(line, minimum_cells):
                return None
            return ((0, 0, 0, 0), (len(tokens),))
        latest_end = len(tokens) - rows_left + 1
        best = None
        best_key = None
        for end in range(start + 1, latest_end + 1):
            line = phrase(start, end)
            cells = visible_cells(line)
            if cells > WIDTH_LIMIT + 0.01:
                break
            if not is_legal_span(line, minimum_cells):
                continue
            tier = cuts.get(end)
            if tier is None:
                continue
            tail = solve(end, rows_left - 1, minimum_cells)
            if tail is None:
                continue
            tail_score, tail_ends = tail
            score = (tail_score[0] + tier[0], tail_score[1] + tier[1], tail_score[2] + tier[2], tail_score[3] + tier[3])
            ends = (end,) + tail_ends
            candidate_key = (score, tuple((-cut for cut in ends[:-1])))
            if best_key is None or candidate_key < best_key:
                best_key = candidate_key
                best = (score, ends)
        return best
    for minimum_cells in (MIN_LINE_CELLS, 5.0, 1.0):
        solved = solve(0, row_count, minimum_cells)
        if solved is None:
            continue
        ends = solved[1]
        starts = (0,) + ends[:-1]
        lines = tuple((phrase(a, b) for a, b in zip(starts, ends)))
        assert len(lines) == row_count
        assert ''.join(lines) == text
        assert all((len(fit_lines(expanded_for_measurement(line))) == 1 for line in lines))
        assert all((line and line[0] not in CLOSING_PUNCT and (line[-1] not in OPENING) for line in lines))
        if internal_cuts.intersection(ends[:-1]):
            return (lines, 'last_resort_word_internal')
        return (lines, 'semantic_partition')
    if not internal_cuts:
        fallback_tokens, internal_cuts = split_long_word_atoms(tokens)
        if internal_cuts:
            return plan_fixed_rows_expanded(text, row_count, fallback_tokens, internal_cuts, key)
    return None

def plan_fixed_rows_expanded(text, row_count, tokens, internal_cuts, key=None):
    """Retry a fixed-row fit with explicitly penalized word-internal cuts."""
    original_tokens = tokenize(text)
    approved_cut = approved_pause_cut(original_tokens, key) if key is not None else None
    approved_prefix = ''.join(original_tokens[:approved_cut]) if approved_cut is not None else None
    cuts = {}
    for index in range(1, len(tokens)):
        tier = boundary_tier(tokens, index, approved_pause=approved_prefix is not None and ''.join(tokens[:index]) == approved_prefix)
        if tier is not None and index in internal_cuts:
            tier = (tier[0] + 2, *tier[1:])
        cuts[index] = tier

    def phrase(start, end):
        return ''.join(tokens[start:end])

    @lru_cache(maxsize=None)
    def solve(start, rows_left, minimum_cells):
        if rows_left == 1:
            line = phrase(start, len(tokens))
            if not is_legal_span(line, minimum_cells):
                return None
            return ((0, 0, 0, 0), (len(tokens),))
        latest_end = len(tokens) - rows_left + 1
        best = None
        best_key = None
        for end in range(start + 1, latest_end + 1):
            line = phrase(start, end)
            cells = visible_cells(line)
            if cells > WIDTH_LIMIT + 0.01:
                break
            if not is_legal_span(line, minimum_cells):
                continue
            tier = cuts.get(end)
            if tier is None:
                continue
            tail = solve(end, rows_left - 1, minimum_cells)
            if tail is None:
                continue
            tail_score, tail_ends = tail
            score = (tail_score[0] + tier[0], tail_score[1] + tier[1], tail_score[2] + tier[2], tail_score[3] + tier[3])
            ends = (end,) + tail_ends
            candidate_key = (score, tuple((-cut for cut in ends[:-1])))
            if best_key is None or candidate_key < best_key:
                best_key = candidate_key
                best = (score, ends)
        return best
    for minimum_cells in (MIN_LINE_CELLS, 5.0, 1.0):
        solved = solve(0, row_count, minimum_cells)
        if solved is None:
            continue
        ends = solved[1]
        starts = (0,) + ends[:-1]
        lines = tuple((phrase(a, b) for a, b in zip(starts, ends)))
        assert len(lines) == row_count and ''.join(lines) == text
        assert all((len(fit_lines(expanded_for_measurement(line))) == 1 for line in lines))
        assert all((line and line[0] not in CLOSING_PUNCT and (line[-1] not in OPENING) for line in lines))
        return (lines, 'last_resort_word_internal')
    return None

def optional_punctuation_split(text, key=None):
    """Select a punctuation split; never add phrase cuts just to balance lines."""
    tokens = tokenize(text)
    approved_cut = approved_pause_cut(tokens, key) if key is not None else None
    choices_by_tier = {}
    for cut in range(1, len(tokens)):
        tier = boundary_tier(tokens, cut, approved_pause=cut == approved_cut)
        if tier is None:
            continue
        left = ''.join(tokens[:cut])
        right = ''.join(tokens[cut:])
        if not is_legal_span(left, MIN_LINE_CELLS) or not is_legal_span(right, MIN_LINE_CELLS):
            continue
        if tier[0] != 0:
            continue
        choices_by_tier.setdefault(tier, []).append((cut, (left, right)))
    if not choices_by_tier:
        return None
    return min(choices_by_tier[min(choices_by_tier)])[1]

def pause_review_entries(text, key=None):
    """Collect plausible but context-ambiguous pause splits for human review."""
    tokens = tokenize(text)
    result = []
    approved_cut = approved_pause_cut(tokens, key) if key is not None else None
    for cut in range(1, len(tokens)):
        left = ''.join(tokens[:cut])
        right = ''.join(tokens[cut:])
        if not re.search('(?:…{2,}|—{1,}|–{1,})[」』）》】）］〕〉》”’]*$', left):
            continue
        if boundary_tier(tokens, cut, approved_pause=cut == approved_cut) is not None:
            continue
        if not is_legal_span(left, MIN_LINE_CELLS) or not is_legal_span(right, MIN_LINE_CELLS):
            continue
        result.append({'cut': len(left), 'left': left, 'right': right, 'left_cells': round(visible_cells(left), 2), 'right_cells': round(visible_cells(right), 2)})
    return result

def source_pages():
    entries, archive = arc.load(BUILD / 'resources/SCRDATA.BIN', BUILD / 'resources/SCRDATA.ARC')
    pages = []
    for entry in entries:
        name = entry['name']
        if name in SOURCE_SYSTEM:
            continue
        blob = arc.unpack_entry(archive, entry)
        rows, error = disasm(blob)
        assert error is None, (name, error)
        current_page = []
        pending = []
        for row in rows:
            offset, opcode, size, ident, operands = row
            if opcode not in (90, 252) or not operands or operands[0][0] != 3:
                if pending:
                    raise AssertionError(('noncontiguous pending message', name, pending[-1][3], ident))
                continue
            pending.append(row)
            raw = operands[0][1]
            if re.search('\\\\u(?:\\\\d)?$', raw):
                continue
            ids = tuple((piece[3] for piece in pending))
            current_page.append({'script': name, 'ids': list(ids), 'first_offset': pending[0][0]})
            pending = []
            if not re.search('(?:\\\\d|\\\\u)$', raw):
                pages.append(current_page)
                current_page = []
        assert not pending, (name, pending[-1][3] if pending else None)
        if current_page:
            pages.append(current_page)
    return pages

def main():
    events = json.loads((BUILD / 'translation_events.json').read_text(encoding='utf-8'))
    event_map = {(event['script'], tuple(event['ids'])): event for event in events if event.get('kind') == 'message' and event.get('translation') is not None}
    pages = source_pages()
    page_rows_before = Counter()
    page_rows_after = Counter()
    overrides = {}
    report_pages = []
    changed_entries = []
    pause_markers_seen = 0
    pause_boundaries_used = 0
    pause_reviews = []
    break_tier_counts = Counter()
    evaluated = 0
    optional_no_eligible_punctuation = 0
    optional_deferred = 0
    required_groups = 0
    required_reflowed = 0
    required_fallback = 0
    required_layout_deferred = 0
    required_extra_rows = 0
    required_capacity_deferred_count = 0
    missing_events = []
    seen_keys = set()
    for page_index, page in enumerate(pages):
        page_id = f"{page[0]['script']}:{page[0]['ids'][0]}-{page[-1]['ids'][-1]}"
        prepared = []
        optional = []
        baseline_rows = 0
        for source_group in page:
            key = (source_group['script'], tuple(source_group['ids']))
            event = event_map.get(key)
            if event is None:
                missing_events.append({'page': page_id, 'key': [key[0], list(key[1])]})
                continue
            seen_keys.add(key)
            flat = event['translation']
            body_for_measure = flat
            greedy = tuple(fit_lines_atomic(body_for_measure))
            required_count = len(greedy)
            baseline_rows += required_count
            line_plan = greedy
            status = 'native_wrap_retained'
            extra_semantic_candidate = None
            if required_count > 1:
                required_groups += 1
                planned_result = plan_fixed_rows(body_for_measure, required_count, key)
                if planned_result is None:
                    extra_result = plan_fixed_rows(body_for_measure, required_count + 1, key)
                    if extra_result is not None and extra_result[1] == 'semantic_partition':
                        extra_semantic_candidate = extra_result[0]
                        status = 'required_extra_semantic_pending_capacity'
                    else:
                        required_fallback += 1
                        status = 'native_wrap_fallback_no_legal_partition'
                else:
                    planned, plan_kind = planned_result
                    if plan_kind == 'last_resort_word_internal':
                        extra_result = plan_fixed_rows(body_for_measure, required_count + 1, key)
                        if extra_result is not None and extra_result[1] == 'semantic_partition':
                            extra_semantic_candidate = extra_result[0]
                    else:
                        line_plan = planned
                    if plan_kind == 'last_resort_word_internal' and extra_semantic_candidate is not None:
                        status = 'required_extra_semantic_pending_capacity'
                    elif plan_kind == 'last_resort_word_internal':
                        line_plan = planned
                        status = 'required_last_resort_word_internal'
                    elif planned != greedy:
                        required_reflowed += 1
                        status = 'required_semantic_reflow'
            visible_length = len(expanded_for_measurement(body_for_measure))
            optional_candidate = None
            optional_rank = None
            if visible_length > MIN_REVIEW_LENGTH:
                evaluated += 1
                if required_count == 1:
                    optional_candidate = optional_punctuation_split(body_for_measure, key)
                    if optional_candidate is None:
                        optional_no_eligible_punctuation += 1
                    else:
                        tokens = tokenize(body_for_measure)
                        cut = next((index for index in range(1, len(tokens)) if ''.join(tokens[:index]) == optional_candidate[0]))
                        tier = boundary_tier(tokens, cut, approved_pause=cut == approved_pause_cut(tokens, key))
                        optional_rank = (tier, cut, key)
                pause_reviews.extend(({'script': key[0], 'ids': list(key[1]), 'page': page_id, **candidate} for candidate in pause_review_entries(body_for_measure, key)))
            pause_markers_seen += len(re.findall('(?:…{2,}|—{1,}|–{1,})', body_for_measure))
            prepared.append({'key': key, 'event': event, 'flat': flat, 'body_for_measure': body_for_measure, 'greedy': greedy, 'line_plan': line_plan, 'required_count': required_count, 'status': status, 'optional_candidate': optional_candidate, 'optional_rank': optional_rank, 'extra_semantic_candidate': extra_semantic_candidate, 'page_id': page_id, 'source_group': source_group})
        page_rows_before[baseline_rows] += 1
        available = max(0, MAX_DISPLAY_ROWS - baseline_rows)
        extra_candidates = sorted((item for item in prepared if item['extra_semantic_candidate'] is not None), key=lambda item: (max((visible_cells(line) for line in item['extra_semantic_candidate'])), item['key']))
        selected_extra = extra_candidates[:available]
        for item in selected_extra:
            item['line_plan'] = item['extra_semantic_candidate']
            item['status'] = 'required_extra_semantic_rows'
            required_extra_rows += 1
        available -= len(selected_extra)
        required_capacity_deferred = extra_candidates[len(selected_extra):]
        required_capacity_deferred_count += len(required_capacity_deferred)
        for item in required_capacity_deferred:
            item['status'] = 'required_native_wrap_retained_capacity_limit'
            required_layout_deferred += 1
        candidates = sorted((item for item in prepared if item['optional_candidate'] is not None), key=lambda item: item['optional_rank'])
        selected = candidates[:available]
        optional_deferred += max(0, len(candidates) - len(selected))
        for item in selected:
            item['line_plan'] = item['optional_candidate']
            item['status'] = 'optional_semantic_split'
        final_rows = sum((len(item['line_plan']) for item in prepared))
        page_rows_after[final_rows] += 1
        assert final_rows <= MAX_DISPLAY_ROWS, (page_id, baseline_rows, final_rows)
        group_summaries = []
        for item in prepared:
            line_plan = item['line_plan']
            flat = item['flat']
            wrapped = SOFT_BREAK.join(line_plan)
            assert wrapped.replace(SOFT_BREAK, '') == flat, (item['key'], flat, wrapped)
            assert all((visible_cells(line) <= WIDTH_LIMIT + 0.01 for line in line_plan)), (item['key'], line_plan)
            assert all((line and line[0] not in CLOSING_PUNCT and (line[0] not in CLOSING) and (line[-1] not in OPENING) for line in line_plan)), (item['key'], line_plan)
            assert wrapped.count('%s') == flat.count('%s'), (item['key'], 'dynamic_name_slot_count_changed')
            if wrapped != flat:
                layout = {'script': item['key'][0], 'ids': list(item['key'][1]), 'source_page': page_id, 'translation_sha256': digest(flat), 'status': item['status'], 'flat_translation': flat, 'lines': list(line_plan), 'cuts': [], 'line_widths_cells': [round(visible_cells(line), 2) for line in line_plan]}
                cursor = 0
                for line in line_plan[:-1]:
                    cursor += len(line)
                    layout['cuts'].append(cursor)
                overrides[f"{item['key'][0]}|{','.join(map(str, item['key'][1]))}"] = {'translation_sha256': digest(flat), 'wrapped': wrapped, 'lines': list(line_plan), 'status': item['status'], 'page': page_id, 'ids': list(item['key'][1])}
                changed_entries.append(layout)
                for index in range(len(line_plan) - 1):
                    prefix = ''.join(line_plan[:index + 1])
                    tokens = tokenize(flat)
                    token = boundary_tier(tokens, len(tokenize(prefix)))
                    if token is not None:
                        break_tier_counts[str(token)] += 1
                    if token == (0, 0, 1, 0):
                        pause_boundaries_used += 1
            group_summaries.append({'ids': list(item['key'][1]), 'source_row_index': len(group_summaries) + 1, 'status': item['status'], 'visible_chars': len(expanded_for_measurement(item['body_for_measure'])), 'required_rows': item['required_count'], 'planned_rows': len(line_plan), 'line_widths_cells': [round(visible_cells(line), 2) for line in line_plan]})
        report_pages.append({'page': page_id, 'source_rows': len(page), 'native_required_rows': baseline_rows, 'final_rows': final_rows, 'max_display_rows': MAX_DISPLAY_ROWS, 'rows': group_summaries})
    missing_after = set(event_map) - seen_keys
    assert not missing_events, missing_events[:10]
    assert not missing_after, list(missing_after)[:10]
    all_groups = len(seen_keys)
    report = _ptp_config.value('text_mapping_11bcfcffea')
    (WORK / 'soft_wrap_overrides.json').write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding='utf-8')
    (WORK / 'audit' / 'soft_wrap_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'counts': report['counts'], 'override_entries': len(overrides), 'pages': len(pages)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
