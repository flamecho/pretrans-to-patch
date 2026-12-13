from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import json
import re
import sys
from collections import Counter
from pathlib import Path
WORK = Path(_ptp_config.value('input_ed7b1928bf'))
LAYOUT = WORK / 'layout_v102'
VENDOR = LAYOUT / 'vendor'
sys.path.insert(0, str(VENDOR))
import jieba
jieba.setLogLevel(40)
jieba.dt.tmp_dir = str(LAYOUT)
ROWS_PATH = WORK / 'wrapper_rows.json'
GLOSSARY_PATH = WORK / 'patched_system_glossary.json'
PLAN_PATH = LAYOUT / 'wrap_plan.json'
MAX_WIDTH = 25
MAX_LINES = 3
NAME_WIDTH = 10
MIN_LINE_WIDTH = 8
TAG_RE = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
NAME_RE = re.compile('#Name\\[(\\d+)\\]')
PUNCT_SENTENCE = set('。！？!?')
PUNCT_COMMA = set('，、,')
PUNCT_OTHER = set('；;：:')
PUNCT_DASH = set('—―–-')
PUNCT_ELLIPSIS = set('…⋯')
OPENING = set('「『（([{《〈【〔〖〘〚“‘')
CLOSING = set('」』）)]}》〉】〕〗〙〛”’')
PUNCT_ALL = PUNCT_SENTENCE | PUNCT_COMMA | PUNCT_OTHER | PUNCT_DASH | PUNCT_ELLIPSIS | {'.'}
PUNCT_BLOCK_START = CLOSING | PUNCT_ALL
PUNCT_BLOCK_END = OPENING
BAD_LINE_END = set('的地得和与及或在对从把被将为向给让由跟而且但而却虽若如因')
BAD_LINE_START = set('的地得了着过们吗呢吧啊呀哦么')
NAME_SUFFIXES = _ptp_config.value('name_suffixes_42360bab74')
CONNECTIVES = ('但是', '不过', '而且', '所以', '因此', '因为', '如果', '虽然', '然后', '于是', '可是', '然而', '接着', '同时', '但', '并', '而', '却')

def load_jieba_terms() -> list[str]:
    raw = json.loads(GLOSSARY_PATH.read_text(encoding='utf-8'))
    terms: list[str] = []
    for item in raw:
        if isinstance(item, dict):
            name = item.get('name')
            if isinstance(name, str) and len(name) >= 2:
                terms.append(name)
            aliases = item.get('aliases', [])
            if isinstance(aliases, list):
                terms.extend((alias for alias in aliases if isinstance(alias, str) and len(alias) >= 2))
    for term in sorted(set(terms), key=lambda value: (-len(value), value)):
        jieba.add_word(term, freq=10 ** 9, tag='nz')
    return sorted(set(terms), key=lambda value: (-len(value), value))

def parse_visible(text: str):
    """Return visible semantic characters and their exact original raw spans."""
    semantic: list[str] = []
    spans: list[tuple[int, int]] = []
    widths: list[int] = []
    names: list[int] = []
    i = 0
    while i < len(text):
        match = TAG_RE.match(text, i)
        if match:
            raw = match.group(0)
            name = NAME_RE.fullmatch(raw)
            if name:
                semantic.append('\ue000')
                spans.append((i, match.end()))
                widths.append(NAME_WIDTH)
                names.append(len(semantic) - 1)
            i = match.end()
            continue
        if text.startswith('#n', i):
            raise ValueError('The input already contains a soft break')
        semantic.append(text[i])
        spans.append((i, i + 1))
        widths.append(0 if text[i].isspace() else 1)
        i += 1
    return (''.join(semantic), spans, widths, names)

def term_protected_boundaries(semantic: str, terms: list[str]) -> set[int]:
    protected: set[int] = set()
    for term in terms:
        start = 0
        while True:
            pos = semantic.find(term, start)
            if pos < 0:
                break
            protected.update(range(pos + 1, pos + len(term)))
            start = pos + 1
    return protected

def name_protected_boundaries(semantic: str, names: list[int]) -> set[int]:
    protected: set[int] = set()
    for pos in names:
        if pos > 0:
            protected.add(pos)
        end = pos + 1
        suffix = next((candidate for candidate in NAME_SUFFIXES if semantic.startswith(candidate, end)), None)
        if suffix:
            protected.update(range(pos + 1, end + len(suffix)))
    return protected

def ascii_word_protected_boundaries(semantic: str) -> set[int]:
    protected: set[int] = set()
    for match in re.finditer("[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*", semantic):
        protected.update(range(match.start() + 1, match.end()))
    return protected

def punctuation_cluster_end(semantic: str, i: int) -> int:
    end = i + 1
    while end < len(semantic) and semantic[end] in PUNCT_ALL:
        end += 1
    while end < len(semantic) and semantic[end] in CLOSING:
        end += 1
    return end

def boundary_class(semantic: str, cut: int) -> tuple[int, str]:
    punctuation_end = cut
    while punctuation_end > 0 and semantic[punctuation_end - 1] in CLOSING:
        punctuation_end -= 1
    punctuation_start = punctuation_end
    while punctuation_start > 0 and semantic[punctuation_start - 1] in PUNCT_ALL:
        punctuation_start -= 1
    cluster = semantic[punctuation_start:punctuation_end]
    if not cluster:
        return (4, 'phrase')
    if any((char in PUNCT_SENTENCE for char in cluster)):
        return (0, 'sentence_punctuation')
    if any((char in PUNCT_COMMA for char in cluster)):
        return (1, 'comma_punctuation')
    if any((char in PUNCT_OTHER for char in cluster)):
        return (2, 'other_punctuation')
    if any((char in PUNCT_ELLIPSIS for char in cluster)):
        return (3, 'ellipsis')
    if any((char in PUNCT_DASH for char in cluster)):
        return (3, 'dash')
    return (4, 'phrase')

def candidate_boundaries(semantic: str, widths: list[int], terms: list[str], name_positions: list[int], allow_char_fallback: bool) -> dict[int, tuple[int, str]]:
    protected = term_protected_boundaries(semantic, terms)
    protected.update(name_protected_boundaries(semantic, name_positions))
    protected.update(ascii_word_protected_boundaries(semantic))
    result: dict[int, tuple[int, str]] = {}
    if not semantic:
        return result
    prefix_width = [0]
    for width in widths:
        prefix_width.append(prefix_width[-1] + width)
    for i, char in enumerate(semantic):
        if char not in PUNCT_ALL:
            continue
        cut = punctuation_cluster_end(semantic, i)
        if cut >= len(semantic) or cut in protected:
            continue
        if semantic[cut - 1] in PUNCT_BLOCK_END or semantic[cut] in PUNCT_BLOCK_START:
            continue
        rank, kind = boundary_class(semantic, cut)
        if kind in ('ellipsis', 'dash'):
            punctuation_end = cut
            while punctuation_end > 0 and semantic[punctuation_end - 1] in CLOSING:
                punctuation_end -= 1
            punctuation_start = punctuation_end
            while punctuation_start > 0 and semantic[punctuation_start - 1] in PUNCT_ALL:
                punctuation_start -= 1
            left_width = prefix_width[punctuation_start]
            right_width = prefix_width[-1] - prefix_width[cut]
            if left_width < MIN_LINE_WIDTH or right_width < MIN_LINE_WIDTH:
                continue
            if any((semantic.startswith(word, cut) for word in CONNECTIVES)):
                continue
        if semantic[cut] in BAD_LINE_START:
            continue
        result[cut] = (rank, kind)
    cursor = 0
    for word in jieba.cut(semantic, cut_all=False):
        cursor += len(word)
        cut = cursor
        if not 0 < cut < len(semantic) or cut in protected or cut in result:
            continue
        if semantic[cut - 1] in PUNCT_BLOCK_END or semantic[cut] in PUNCT_BLOCK_START:
            continue
        if semantic[cut - 1] in BAD_LINE_END or semantic[cut] in BAD_LINE_START:
            continue
        if semantic[cut - 1] in PUNCT_ELLIPSIS | PUNCT_DASH or semantic[cut] in PUNCT_ELLIPSIS | PUNCT_DASH:
            continue
        rank, kind = boundary_class(semantic, cut)
        result[cut] = (rank, kind)
    if allow_char_fallback:
        for cut in range(1, len(semantic)):
            if cut in protected or cut in result:
                continue
            if semantic[cut - 1] in PUNCT_BLOCK_END or semantic[cut] in PUNCT_BLOCK_START:
                continue
            if semantic[cut - 1] in BAD_LINE_END or semantic[cut] in BAD_LINE_START:
                continue
            if semantic[cut - 1] in OPENING or semantic[cut] in CLOSING:
                continue
            if semantic[cut - 1] in PUNCT_ELLIPSIS | PUNCT_DASH or semantic[cut] in PUNCT_ELLIPSIS | PUNCT_DASH:
                continue
            result[cut] = (8, 'character_fallback')
    return result

def plan_partition(semantic: str, widths: list[int], terms: list[str], name_positions: list[int], line_count: int, allow_char_fallback: bool, allow_phrase: bool):
    n = len(semantic)
    prefix = [0]
    for width in widths:
        prefix.append(prefix[-1] + width)
    breaks = candidate_boundaries(semantic, widths, terms, name_positions, allow_char_fallback)
    if not allow_phrase:
        breaks = {cut: candidate for cut, candidate in breaks.items() if candidate[1] != 'phrase'}
    points = sorted({0, n, *breaks})
    memo: dict[tuple[int, int], tuple[tuple[int, int, tuple[int, ...], int, tuple[int, ...]], list[int]] | None] = {}

    def solve(start: int, lines_left: int):
        key = (start, lines_left)
        if key in memo:
            return memo[key]
        if lines_left == 1:
            width = prefix[n] - prefix[start]
            previous_kind = breaks.get(start, (-1, ''))[1]
            min_width = MIN_LINE_WIDTH if previous_kind in ('ellipsis', 'dash') else 6 if previous_kind == 'sentence_punctuation' else MIN_LINE_WIDTH
            if min_width <= width <= MAX_WIDTH:
                memo[key] = ((0, 0, (), 0, ()), [])
                return memo[key]
            memo[key] = None
            return None
        best = None
        for cut in points:
            if cut <= start or cut >= n:
                continue
            width = prefix[cut] - prefix[start]
            if width > MAX_WIDTH:
                continue
            if prefix[n] - prefix[cut] < lines_left - 1:
                continue
            rank, kind = breaks[cut]
            previous_kind = breaks.get(start, (-1, ''))[1]
            if kind in ('ellipsis', 'dash') or previous_kind in ('ellipsis', 'dash'):
                min_width = MIN_LINE_WIDTH
            elif kind == 'sentence_punctuation':
                min_width = 6
            else:
                min_width = MIN_LINE_WIDTH
            if width < min_width:
                continue
            tail = solve(cut, lines_left - 1)
            if tail is None:
                continue
            left_over = max(0, len(semantic) - cut)
            if left_over and semantic[cut:cut + 2] in CONNECTIVES:
                connective_penalty = 3.0
            else:
                connective_penalty = 0.0
            special_penalty = 2.0 if kind in ('ellipsis', 'dash') else 0.0
            score = (int(kind == 'phrase') + tail[0][0], rank + tail[0][1], (rank, *tail[0][2]), connective_penalty + special_penalty + tail[0][3], (-width, *tail[0][4]))
            candidate = (score, [cut, *tail[1]])
            if best is None or candidate[0] < best[0]:
                best = candidate
        memo[key] = best
        return best
    answer = solve(0, line_count)
    return (answer, prefix, breaks)

def make_plan(row: dict, terms: list[str]) -> dict:
    original = row['text']
    semantic, spans, widths, name_positions = parse_visible(original)
    total = sum(widths)
    base = {'file': row['file'], 'offset': row['offset'], 'class': row['class'], 'original': original, 'semantic_width': total, 'changed': False, 'wrapped': original, 'line_widths': [total], 'cut_kinds': [], 'status': 'fits_single_line_not_review_threshold' if total <= 15 else 'pending'}
    if total <= 15:
        return base
    if total <= MAX_WIDTH:
        prefix = [0]
        for width in widths:
            prefix.append(prefix[-1] + width)
        candidates = candidate_boundaries(semantic, widths, terms, name_positions, False)
        assessed = []
        for cut, (rank, kind) in candidates.items():
            assessed.append({'cut': cut, 'kind': kind, 'rank': rank, 'left_width': prefix[cut], 'right_width': prefix[-1] - prefix[cut], 'selected': False})
        preferred = [item for item in assessed if item['rank'] <= 1 and item['left_width'] >= MIN_LINE_WIDTH and (item['right_width'] >= MIN_LINE_WIDTH)]
        if preferred:
            selected = min(preferred, key=lambda item: (item['rank'], -item['left_width']))
            selected['selected'] = True
            cut = selected['cut']
            raw_cut = spans[cut - 1][1]
            wrapped = original[:raw_cut] + '#n' + original[raw_cut:]
            if wrapped.replace('#n', '') != original:
                raise AssertionError((row['file'], row['offset'], 'flatten mismatch'))
            base.update({'changed': True, 'wrapped': wrapped, 'line_widths': [selected['left_width'], selected['right_width']], 'cut_kinds': [selected['kind']], 'line_count': 2, 'status': 'reviewed_16_to_25_wrapped_at_sentence_or_comma', 'review': {'decision': 'wrap', 'reason': 'natural sentence/comma boundary with two substantial lines', 'candidates': assessed}})
        else:
            special = [item for item in assessed if item['kind'] in ('ellipsis', 'dash')]
            base.update({'status': 'reviewed_16_to_25_kept_single_line', 'review': {'decision': 'keep_single_line', 'reason': 'special pause retained after context-sensitive ellipsis/dash assessment' if special else 'fits the verified width and has no suitable sentence/comma split', 'candidates': assessed}})
        return base
    required_lines = (total + MAX_WIDTH - 1) // MAX_WIDTH
    if required_lines > MAX_LINES:
        base['status'] = 'over_three_line_capacity'
        return base
    result = prefix = breaks = None
    planned_lines = required_lines
    for allow_phrase in (False, True):
        for line_count in range(required_lines, MAX_LINES + 1):
            result, prefix, breaks = plan_partition(semantic, widths, terms, name_positions, line_count, False, allow_phrase)
            if result is not None:
                planned_lines = line_count
                break
        if result is not None:
            break
    if result is None or prefix is None or breaks is None:
        base['status'] = 'no_legal_partition'
        return base
    cut_indices = result[1]
    cuts = [spans[cut - 1][1] for cut in cut_indices]
    wrapped = original
    for cut in reversed(cuts):
        wrapped = wrapped[:cut] + '#n' + wrapped[cut:]
    if wrapped.replace('#n', '') != original:
        raise AssertionError((row['file'], row['offset'], 'flatten mismatch'))
    line_widths = [prefix[cut_indices[0]], *[prefix[right] - prefix[left] for left, right in zip(cut_indices, cut_indices[1:])], prefix[len(semantic)] - prefix[cut_indices[-1]]]
    kinds = [breaks[cut][1] for cut in cut_indices]
    base.update({'changed': True, 'wrapped': wrapped, 'line_widths': line_widths, 'cut_kinds': kinds, 'line_count': len(line_widths), 'status': 'wrapped_with_extra_natural_line' if planned_lines > required_lines else 'wrapped'})
    if max(line_widths) > MAX_WIDTH:
        raise AssertionError((row['file'], row['offset'], line_widths))
    return base

def main() -> None:
    terms = load_jieba_terms()
    rows = json.loads(ROWS_PATH.read_text(encoding='utf-8'))
    plans = [make_plan(row, terms) for row in rows]
    status_counts = Counter((row['status'] for row in plans))
    review_16_25 = sum((15 < row['semantic_width'] <= MAX_WIDTH for row in plans))
    summary = {'baseline': 'v1.0.1', 'max_visible_width': MAX_WIDTH, 'max_lines': MAX_LINES, 'dynamic_name_budget': NAME_WIDTH, 'review_threshold_exclusive': 15, 'row_count': len(plans), 'rows_reviewed_at_16_to_25_units': review_16_25, 'status_counts': dict(status_counts), 'changed_count': sum((row['changed'] for row in plans)), 'cut_kind_counts': dict(Counter((kind for row in plans for kind in row['cut_kinds']))), 'max_planned_width': max((max(row['line_widths']) for row in plans if row['line_widths'])), 'exceptions': [{'file': row['file'], 'offset': row['offset'], 'semantic_width': row['semantic_width'], 'reason': row['status'], 'original': row['original']} for row in plans if row['status'] in ('over_three_line_capacity', 'no_legal_partition')], 'review_16_to_25': [{'file': row['file'], 'offset': row['offset'], 'semantic_width': row['semantic_width'], 'original': row['original'], 'wrapped': row['wrapped'], 'decision': row.get('review', {}).get('decision'), 'reason': row.get('review', {}).get('reason'), 'line_widths': row['line_widths'], 'cut_kinds': row['cut_kinds'], 'candidates': row.get('review', {}).get('candidates', [])} for row in plans if 15 < row['semantic_width'] <= MAX_WIDTH], 'special_punctuation_break_reviews': [{'file': row['file'], 'offset': row['offset'], 'semantic_width': row['semantic_width'], 'original': row['original'], 'wrapped': row['wrapped'], 'line_widths': row['line_widths'], 'cut_kinds': row['cut_kinds']} for row in plans if any((kind in ('ellipsis', 'dash') for kind in row['cut_kinds']))], 'plans': plans}
    PLAN_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in summary.items() if key != 'plans'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
