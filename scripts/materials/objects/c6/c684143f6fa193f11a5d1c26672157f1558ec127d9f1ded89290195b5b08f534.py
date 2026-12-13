"""Reflow translated body text while preserving its flattened characters."""
from __future__ import annotations
import _ptp_source_config_71baaf8fed as _ptp_config
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import jieba
ROOT = Path(__file__).resolve().parent
SOURCE_ROWS = ROOT / 'translations_prepared.json'
GLOSSARY = ROOT / 'speaker_translation_candidates.json'
AUDIT_DIR = ROOT / 'audit_wrap_20261202'
MACRO_RE = re.compile('\\$[fna]')
LATIN_RE = re.compile("[A-Za-z0-9]+(?:[.'’_-][A-Za-z0-9]+)*")
SPACE_RE = re.compile('\\s+')
CJK_RE = re.compile('[\\u3400-\\u9fff\\uf900-\\ufaff々〆ヶー]+')
CLOSE_PUNCTUATION = set('，。！？、；：,.!?;:…—～')
OPEN_QUOTES = set('“‘「『（([{〈《【〔〖〘〚')
CLOSE_QUOTES = set('”’」』）)]〉》】〕〗〙〛')
FUNCTION_WORDS = {'的', '地', '得', '了', '着', '过', '吗', '呢', '吧', '啊', '呀', '啦', '和', '与', '及', '或', '而', '但', '并', '将', '把', '被', '让', '对', '从', '在', '向', '为', '跟', '是', '到', '由', '以', '就', '因', '不', '没'}
END_PARTICLES = set('的地得了着过吗呢吧啊呀啦')
PERSONAL_PRONOUNS = set('我你他她它您咱俺谁')
CONTINUATIVE_ADVERBS = set('只就也都才还又仍')
CORE_TERMS = _ptp_config.value('core_terms_5dd809fbde')

def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def load_protected_terms() -> list[str]:
    terms = set(CORE_TERMS)
    glossary = json.loads(GLOSSARY.read_text(encoding='utf-8'))
    for source, candidates in glossary.items():
        if source in {'$f', '$n', '$a'}:
            continue
        ranked = sorted(candidates.items(), key=lambda item: item[1], reverse=True)
        if ranked and ranked[0][1] >= 100 and (len(ranked[0][0]) >= 2):
            terms.add(ranked[0][0])
    for term in sorted(terms, key=len, reverse=True):
        jieba.add_word(term, freq=2000000, tag='nr')
    return sorted(terms, key=len, reverse=True)

def token_spans(text: str, protected_terms: list[str]) -> list[tuple[int, int, str, str]]:
    """Return indivisible, exact character spans with conservative word cuts."""
    spans: list[tuple[int, int, str, str]] = []
    position = 0
    while position < len(text):
        remainder = text[position:]
        macro = MACRO_RE.match(remainder)
        if macro:
            end = position + macro.end()
            spans.append((position, end, macro.group(), 'macro'))
            position = end
            continue
        latin = LATIN_RE.match(remainder)
        if latin:
            end = position + latin.end()
            spans.append((position, end, latin.group(), 'latin'))
            position = end
            continue
        whitespace = SPACE_RE.match(remainder)
        if whitespace:
            end = position + whitespace.end()
            spans.append((position, end, whitespace.group(), 'space'))
            position = end
            continue
        cjk = CJK_RE.match(remainder)
        if cjk:
            run = cjk.group()
            for word, start, end in jieba.tokenize(run, mode='default'):
                left, right = (position + start, position + end)
                spans.append((left, right, word, 'word'))
            position += len(run)
            continue
        char = text[position]
        spans.append((position, position + 1, char, 'punct' if not char.isalnum() else 'word'))
        position += 1
    for term in protected_terms:
        search_from = 0
        while True:
            found = text.find(term, search_from)
            if found < 0:
                break
            end = found + len(term)
            search_from = found + 1
            overlapping = [item for item in spans if item[0] < end and found < item[1]]
            if overlapping and (overlapping[0][0] != found or overlapping[-1][1] != end):
                continue
            spans = [item for item in spans if item not in overlapping]
            spans.append((found, end, term, 'protected'))
            spans.sort(key=lambda item: item[0])
    if ''.join((item[2] for item in spans)) != text:
        raise AssertionError('Tokenizer changed text')
    for left, right in zip(spans, spans[1:]):
        if left[1] != right[0]:
            raise AssertionError(('Tokenizer spans are not contiguous', left, right))
    return spans

def is_forbidden_boundary(text: str, position: int) -> bool:
    left = text[position - 1]
    right = text[position]
    if left in OPEN_QUOTES or right in CLOSE_QUOTES:
        return True
    if right in CLOSE_PUNCTUATION:
        return True
    if left in {'“', '‘', '「', '『', '（', '(', '[', '{'}:
        return True
    if re.fullmatch('[“‘「『]?…+', text[:position]) and re.match('\\d', text[position:]):
        return True
    if left == right and left in '……——':
        return True
    return False

def punctuation_rank(text: str, position: int) -> int:
    prefix = text[:position].rstrip().rstrip(''.join(CLOSE_QUOTES))
    if prefix.endswith(('。', '！', '？', '!', '?', '.')):
        return 0
    if prefix.endswith(('，', '、', '；', '：', ',', ';', ':')):
        return 1
    if prefix.endswith(('……', '——', '—', '…', '～', '—')):
        return 2
    return 3

def boundary_hazard(text: str, position: int, left_token: tuple[int, int, str, str], right_token: tuple[int, int, str, str]) -> int:
    left_text, left_kind = (left_token[2], left_token[3])
    right_text, right_kind = (right_token[2], right_token[3])
    if left_text in PERSONAL_PRONOUNS:
        return 1000
    if left_text and left_text[-1] in END_PARTICLES:
        return 1000
    if left_text and left_text[-1] in FUNCTION_WORDS:
        return 1000
    if right_text and right_text[0] in END_PARTICLES:
        return 1000
    if position >= 2 and text[position - 1] in '，,、；;：:' and (text[position - 2] in PERSONAL_PRONOUNS):
        if right_text[:1] in CONTINUATIVE_ADVERBS:
            return 1000
    if right_text in CORE_TERMS and text[position + len(right_text):position + len(right_text) + 1] in '，,。！？!?、…':
        return 1000
    if left_kind == 'space':
        return 12
    if right_kind == 'space':
        return 80
    if left_kind == 'latin' or right_kind == 'latin':
        return 8
    if left_text in FUNCTION_WORDS:
        return 45
    if right_text in FUNCTION_WORDS:
        return 35
    if left_kind == 'macro' or right_kind == 'macro':
        return 80
    return 0

def token_width(token: tuple[int, int, str, str]) -> int:
    if token[3] == 'macro':
        return 5
    return len(token[2])

def plan_record(text: str, requested_lines: int, width_limit: int, protected_terms: list[str]) -> tuple[str, dict]:
    spans = token_spans(text, protected_terms)
    if len(spans) < 2:
        return (text, {'source_line_count': requested_lines, 'output_line_count': 1, 'cut_ranks': [], 'cut_positions': [], 'line_widths': [token_width(spans[0])] if spans else [], 'width_limit': width_limit, 'punctuation_breaks': 0, 'phrase_breaks': 0, 'flattened_preserved': True, **({'layout_exception': 'Cannot create the requested number of nonempty lines'} if requested_lines > 1 else {})})
    boundaries = [0]
    eligible = {}
    for index in range(len(spans) - 1):
        position = spans[index][1]
        if position <= 0 or position >= len(text) or is_forbidden_boundary(text, position):
            continue
        boundaries.append(position)
        rank = punctuation_rank(text, position)
        hazard = boundary_hazard(text, position, spans[index], spans[index + 1])
        eligible[position] = (rank, hazard)
    boundaries.append(len(text))
    width_prefix = [0]
    span_index = 0
    for position in range(len(text)):
        while span_index < len(spans) and position >= spans[span_index][1]:
            span_index += 1
        if span_index < len(spans) and spans[span_index][3] == 'macro':
            width = 5 / len(spans[span_index][2])
        else:
            width = 1
        width_prefix.append(width_prefix[-1] + width)
    total_width = width_prefix[-1]
    exact_token_spans = {(item[0], item[1]) for item in spans}
    minimum_lines = max(requested_lines, int((total_width + width_limit - 1) // width_limit))
    maximum_lines = max(minimum_lines, requested_lines + 6)
    for line_count in range(minimum_lines, maximum_lines + 1):
        states: dict[int, tuple[tuple[float, float, float, float], tuple[int, ...]]] = {0: ((0.0, 0.0, 0.0, 0.0), ())}
        for row in range(line_count):
            remaining = line_count - row - 1
            next_states = {}
            starts = sorted(states)
            for start in starts:
                prior_score, prior_cuts = states[start]
                for end in boundaries:
                    if end <= start:
                        continue
                    if len(text) - end < remaining:
                        continue
                    if end != len(text) and end not in eligible:
                        continue
                    line_width = width_prefix[end] - width_prefix[start]
                    if end < len(text):
                        line_width -= len(text[start:end]) - len(text[start:end].rstrip())
                    if line_width > width_limit:
                        single_oversize_token = (start, end) in exact_token_spans
                        if not single_oversize_token:
                            continue
                    if end == len(text) and remaining:
                        continue
                    if end != len(text) and remaining == 0:
                        continue
                    cut_cost = (0.0, 0.0, 0.0)
                    if end != len(text):
                        rank, hazard = eligible[end]
                        cut_cost = (float(hazard >= 1000), float(rank), float(hazard if hazard < 1000 else 0))
                    target_width = total_width / line_count
                    balance_cost = ((line_width - target_width) / width_limit) ** 2
                    candidate = (prior_score[0] + cut_cost[0], prior_score[1] + cut_cost[1], prior_score[2] + cut_cost[2], prior_score[3] + balance_cost)
                    if end not in next_states or candidate < next_states[end][0]:
                        cuts = prior_cuts + ((end,) if end != len(text) else ())
                        next_states[end] = (candidate, cuts)
            states = next_states
            if not states:
                break
        if len(text) not in states:
            continue
        cut_positions = list(states[len(text)][1])
        chunks = []
        cursor = 0
        for position in cut_positions:
            chunks.append(text[cursor:position])
            cursor = position
        chunks.append(text[cursor:])
        if any((not chunk for chunk in chunks)):
            continue
        line_widths = []
        for start, end in zip([0] + cut_positions, cut_positions + [len(text)]):
            line_width = width_prefix[end] - width_prefix[start]
            if end < len(text):
                line_width -= len(text[start:end]) - len(text[start:end].rstrip())
            line_widths.append(line_width)
        cut_ranks = [punctuation_rank(text, position) for position in cut_positions]
        result = '\n'.join(chunks)
        if result.replace('\n', '') != text:
            raise AssertionError('Reflow changed flattened target')
        return (result, {'source_line_count': requested_lines, 'output_line_count': line_count, 'cut_ranks': cut_ranks, 'cut_positions': cut_positions, 'line_widths': line_widths, 'width_limit': width_limit, 'punctuation_breaks': sum((rank < 3 for rank in cut_ranks)), 'phrase_breaks': sum((rank == 3 for rank in cut_ranks)), 'flattened_preserved': True})
    return (text, {'source_line_count': requested_lines, 'output_line_count': 1, 'cut_ranks': [], 'cut_positions': [], 'line_widths': [total_width], 'width_limit': width_limit, 'punctuation_breaks': 0, 'phrase_breaks': 0, 'flattened_preserved': True, 'layout_exception': 'No nonempty semantic partition fit the source line count'})

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--input', type=Path, default=SOURCE_ROWS)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--audit', type=Path, required=True)
    parser.add_argument('--width', type=int, default=21, help='maximum body glyph cells per line')
    parser.add_argument('--extra-texts', type=Path)
    args = parser.parse_args()
    if args.width <= 0:
        parser.error('--width must be a positive glyph-cell count')
    rows = json.loads(args.input.read_text(encoding='utf-8'))
    protected_terms = load_protected_terms()
    if args.extra_texts:
        protected_terms.extend(json.loads(args.extra_texts.read_text(encoding='utf-8')))
    changed_records = []
    cut_rank_counts = Counter()
    output_line_counts = Counter()
    over_width = []
    layout_exceptions = []
    extra_line_records = []
    explicit_body_rows = 0
    overflow_singleline_rows = 0
    body_records = 0
    non_body_unchanged = 0
    source_physical_lines = 0
    source_empty_lines = 0
    flat_hash = hashlib.sha256()
    cut_rank_labels = {0: 'sentence', 1: 'clause', 2: 'pause', 3: 'phrase'}
    for row in rows:
        if row['opcode'] != 79:
            non_body_unchanged += 1
            continue
        body_records += 1
        original_target = row['target']
        if original_target is None:
            raise ValueError((row['file'], row['offset'], 'missing translation'))
        source_has_breaks = '\n' in row['text']
        target_has_breaks = '\n' in original_target
        source_parts = row['text'].split('\n')
        flattened = original_target.replace('\n', '')
        if source_has_breaks:
            explicit_body_rows += 1
            source_physical_lines += len(source_parts)
            source_empty_lines += sum((not part.strip() for part in source_parts))
            requested_lines = max(1, sum((bool(part.strip()) for part in source_parts)))
            reflow_reason = 'source_explicit_breaks'
        elif target_has_breaks:
            output_line_counts[original_target.count('\n') + 1] += 1
            flat_hash.update(flattened.encode('utf-8'))
            non_body_unchanged += 1
            continue
        else:
            spans_for_measure = token_spans(flattened, protected_terms)
            estimated_width = sum((token_width(item) for item in spans_for_measure))
            if estimated_width <= args.width:
                output_line_counts[1] += 1
                flat_hash.update(flattened.encode('utf-8'))
                non_body_unchanged += 1
                continue
            overflow_singleline_rows += 1
            requested_lines = 1
            reflow_reason = 'translated_line_exceeds_width_limit'
        original_flat_hash = sha256(flattened.encode('utf-8'))
        wrapped, decision = plan_record(flattened, requested_lines, args.width, protected_terms)
        decision['source_physical_line_count'] = len(source_parts)
        decision['source_nonempty_line_count'] = requested_lines
        decision['reflow_reason'] = reflow_reason
        if wrapped.replace('\n', '') != flattened:
            raise AssertionError((row['file'], row['offset'], 'flattened target changed'))
        row['target'] = wrapped
        flat_hash.update(flattened.encode('utf-8'))
        output_line_counts[decision['output_line_count']] += 1
        for rank in decision['cut_ranks']:
            cut_rank_counts[cut_rank_labels[rank]] += 1
        if 'layout_exception' in decision:
            layout_exceptions.append({'file': row['file'], 'offset': row['offset'], 'source': row['text'], 'target': flattened, **decision})
        if decision['output_line_count'] > requested_lines:
            extra_line_records.append({'file': row['file'], 'offset': row['offset'], 'source': row['text'], 'target': flattened, **decision})
        if any((width > args.width for width in decision['line_widths'])):
            over_width.append({'file': row['file'], 'offset': row['offset'], 'target': flattened, **decision})
        if wrapped != original_target:
            changed_records.append({'file': row['file'], 'offset': row['offset'], 'source': row['text'], 'target_before': original_target, 'target_after': wrapped, 'flattened_sha256': original_flat_hash, **decision})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    args.audit.parent.mkdir(parents=True, exist_ok=True)
    audit = {'date': '2026-12-02', 'scope': 'Opcode 0x4F: restore source hard breaks; wrap source-single-line targets only when the configured width limit is exceeded', 'input': str(args.input.resolve()), 'output': str(args.output.resolve()), 'configured_width_limit_glyph_cells': args.width, 'source_explicit_newline_body_records': explicit_body_rows, 'source_single_line_overflow_records': overflow_singleline_rows, 'body_records_total': body_records, 'source_physical_lines': source_physical_lines, 'source_empty_lines_ignored_for_target_line_count': source_empty_lines, 'unchanged_out_of_scope_records': non_body_unchanged, 'changed_records': len(changed_records), 'output_line_count_distribution': dict(sorted(output_line_counts.items())), 'breaks_by_boundary_type': dict(cut_rank_counts), 'width_exception_count': len(over_width), 'layout_exception_count': len(layout_exceptions), 'layout_exceptions': layout_exceptions, 'extra_line_record_count': len(extra_line_records), 'extra_line_records': extra_line_records, 'flattened_targets_preserved': True, 'flattened_targets_sha256_stream': flat_hash.hexdigest(), 'protected_terms': protected_terms, 'method': 'Only source-explicit records and source-single-line targets exceeding the configured fixed glyph-cell limit are reflowed. The minimum nonempty line count that fits the limit is selected. Avoid strong syntactic risks first, then prioritize sentence punctuation, clause punctuation, pause punctuation and tokenizer boundaries. Whitespace-only source lines do not force blank translation lines. Preserve flattened text, quoted punctuation and dynamic macros.', 'runtime_tested': False, 'changed_records_ledger': changed_records, 'width_exceptions': over_width}
    args.audit.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'input_rows': len(rows), 'body_records_total': body_records, 'source_explicit_newline_body_records': explicit_body_rows, 'source_single_line_overflow_records': overflow_singleline_rows, 'changed_records': len(changed_records), 'output_line_count_distribution': audit['output_line_count_distribution'], 'breaks_by_boundary_type': audit['breaks_by_boundary_type'], 'width_exception_count': len(over_width), 'output': str(args.output.resolve()), 'audit': str(args.audit.resolve())}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
