from __future__ import annotations
import _ptp_source_config_0ffdd27a63 as _ptp_config
import collections
import json
import re
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_7264ac99b2'))
sys.path.insert(0, str(WORK))
import build_release as b
BASE = b.OUTPUT / '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.4_霞鹜晰黑_标点换行优化_20261204.zip'
EXPECTED_SHA = '5ed1b788647a4961329e4459bc646712e8f8323d69cc6dc4ffe7a3b4f78eed41'
OUT = b.DURABLE / '标点优先换行差异审计_v5_20261204.json'
MAX_WIDTH = 850.0
MAX_LINES = 3
CLOSERS = '”’」』）》】〕〗'
SENTENCE = '。！？!?'
COMMAS = '，、,'
OTHER = '；：;:'
SPECIAL = '…—―'
INLINE_TOKEN = re.compile('\\{\\{.*?\\}\\}|</?[^>]+>')

def flat_visible(text: str) -> str:
    text = re.sub('\\{\\{.*?\\}\\}', '名', text)
    text = re.sub('</?[^>]+>', '', text)
    return text

def cut_tier(flat: str, position: int) -> tuple[int, str] | None:
    left = flat[:position].rstrip()
    right = flat[position:].lstrip()
    if not left or not right:
        return None
    prior = left
    while prior and prior[-1] in CLOSERS:
        prior = prior[:-1]
    if prior and prior[-1] in SENTENCE:
        return (0, 'sentence')
    if prior and prior[-1] in COMMAS:
        return (1, 'comma')
    if prior and prior[-1] in OTHER:
        return (2, 'other_punctuation')
    if left[-1] in SPECIAL or right[0] in SPECIAL:
        return (0, 'existing_special_pause')
    penalty = b.chinese_boundary_cost(left, right)
    if penalty is None or penalty[0] >= 100:
        return None
    return (3, 'phrase')

def source_line_budget(source: str) -> tuple[int, bool]:
    src_lines = b.source_lines(source)
    visible = [flat_visible(line) for line in src_lines]
    has_source_break = '\x01' in source
    return (len(src_lines), has_source_break)

def current_cut_positions(text: str) -> tuple[int, ...]:
    parts = b.source_lines(text)
    offsets = []
    total = 0
    for index, part in enumerate(parts[:-1]):
        total += len(part)
        offsets.append(total)
    return tuple(offsets)

def raw_width_prefix(text: str, advances: dict[str, float]) -> list[float]:
    """Measure raw offsets while treating name macros as one visible glyph."""
    prefix = [0.0] * (len(text) + 1)
    total = 0.0
    cursor = 0
    for match in INLINE_TOKEN.finditer(text):
        for index in range(cursor, match.start()):
            total += advances[text[index]]
            prefix[index + 1] = total
        token = match.group(0)
        token_width = advances['名'] if token.startswith('{{') else 0.0
        for index in range(match.start(), match.end() - 1):
            prefix[index + 1] = total
        total += token_width
        prefix[match.end()] = total
        cursor = match.end()
    for index in range(cursor, len(text)):
        total += advances[text[index]]
        prefix[index + 1] = total
    return prefix

def visible_len(text: str) -> int:
    return len(flat_visible(text).strip())

def punctuation_first_plan(flat: str, atoms: list[str], line_count: int, current_cuts: tuple[int, ...], advances: dict[str, float], indent_width: float) -> tuple[list[str], list[float], list[str]] | None:
    if line_count < 1 or line_count > MAX_LINES or len(atoms) < line_count:
        return None
    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    if positions[-1] != len(flat):
        return None
    positions = sorted(set(positions) | set(current_cuts))
    protected = [m.span() for m in b.PROTECTED_RE.finditer(flat)]
    positions = [p for p in positions if not any((left < p < right for left, right in protected))]
    atom_count = len(positions) - 1
    frozen = {p for p in current_cuts if (cut_tier(flat, p) or (None, ''))[1] == 'existing_special_pause'}
    width_prefix = raw_width_prefix(flat, advances)
    states: dict[int, tuple[tuple, tuple[int, ...], tuple[str, ...]]] = {0: ((0, 0, 0, 0, 0), (), ())}
    for row in range(line_count):
        remaining = line_count - row - 1
        next_states = {}
        for start, (score, cuts, tiers) in states.items():
            max_end = atom_count - remaining
            for end in range(start + 1, max_end + 1):
                start_pos, end_pos = (positions[start], positions[end])
                if any((start_pos < p < end_pos for p in frozen)):
                    continue
                line = flat[start_pos:end_pos]
                if not b.span_valid(line):
                    continue
                if visible_len(line) < 4 and (not (start_pos in (0,) + current_cuts and end_pos in current_cuts + (len(flat),))):
                    continue
                width = width_prefix[end_pos] - width_prefix[start_pos] + (indent_width if row else 0.0)
                if width > MAX_WIDTH + 0.01:
                    continue
                if remaining:
                    boundary = cut_tier(flat, end_pos)
                    if boundary is None:
                        continue
                    tier_value, tier_name = boundary
                    right = flat[end_pos:].lstrip()
                    if right and right[0] in b.CLOSE_PUNCTUATION and (end_pos not in current_cuts):
                        continue
                    if tier_name in {'phrase', 'existing_special_pause'} and end_pos not in current_cuts:
                        continue
                else:
                    tier_value, tier_name = (0, '')
                shifted = int(remaining and end_pos not in current_cuts)
                distance = min((abs(old - end_pos) for old in current_cuts), default=0) if remaining else 0
                candidate_score = (score[0] + (tier_name == 'phrase'), score[1] + (tier_name == 'other_punctuation'), score[2] + (tier_name == 'comma'), score[3] + shifted, score[4] + distance)
                new_cuts = cuts + ((end_pos,) if remaining else ())
                new_tiers = tiers + ((tier_name,) if remaining else ())
                existing = next_states.get(end)
                if existing is None or candidate_score < existing[0]:
                    next_states[end] = (candidate_score, new_cuts, new_tiers)
        states = next_states
        if not states:
            return None
    selected = states.get(atom_count)
    if selected is None:
        return None
    _, cuts, tiers = selected
    spans = list(zip((0,) + cuts, cuts + (len(flat),)))
    lines = [flat[left:right] for left, right in spans]
    widths = [width_prefix[right] - width_prefix[left] + (indent_width if row else 0.0) for row, (left, right) in enumerate(spans)]
    return (lines, widths, list(tiers))

def render_soft_lines(lines: list[str], indent: str) -> str:
    return ('\x01' + indent).join(lines)

def main() -> None:
    if not BASE.is_file():
        raise FileNotFoundError(BASE)
    if b.sha(BASE) != EXPECTED_SHA:
        raise AssertionError('v1.4 baseline hash mismatch')
    source_by_file = {}
    target_by_file = {}
    all_text = []
    with zipfile.ZipFile(BASE, 'r') as archive:
        for source_path in b.japanese_csr_files():
            filename = source_path.name
            src_records, src_labels = b.parse_csr(source_path.read_bytes())
            dst_records, dst_labels = b.parse_csr(archive.read(b.CSR_PREFIX + filename))
            if len(src_records) != len(dst_records):
                raise AssertionError(f'source/target record count mismatch: {filename}')
            if list(src_labels) != list(dst_labels):
                raise AssertionError(f'source/target label mismatch: {filename}')
            source_by_file[filename] = src_records
            target_by_file[filename] = dst_records
            all_text.extend((r['text'] for r in dst_records if 'text' in r))
    advances = b.make_width_table(b.SOURCE_FONT, ''.join((flat_visible(b.clean_text(text)) for text in all_text)))
    jieba = b.load_jieba()
    rows = []
    skipped_single_row = 0
    failed = []
    tier_changes = collections.Counter()
    changed = 0
    special_cut_rows = []
    evaluated = 0
    for filename, target_records in target_by_file.items():
        source_records = source_by_file[filename]
        for ordinal, (src, dst) in enumerate(zip(source_records, target_records)):
            if 'text' not in dst or '\x01' not in src.get('text', ''):
                continue
            src_count, _ = source_line_budget(src.get('text', ''))
            if src_count <= 1 or src_count > MAX_LINES:
                continue
            current = dst['text']
            flat = b.clean_text(current)
            visible = flat_visible(flat)
            if len(visible) <= 15:
                skipped_single_row += 1
                continue
            evaluated += 1
            atoms = b.tokenize(flat, jieba)
            indent = '\u3000' if '\x01\u3000' in src['text'] else ''
            indent_width = advances.get('\u3000', 32.0) if indent else 0.0
            old_cuts = current_cut_positions(current)
            plan = None
            for wanted in range(len(old_cuts) + 1, 0, -1):
                attempt = punctuation_first_plan(flat, atoms, wanted, old_cuts, advances, indent_width)
                if attempt is not None:
                    if plan is None or attempt[2].count('phrase') < plan[2].count('phrase'):
                        plan = attempt
                    if 'phrase' not in attempt[2]:
                        break
            if plan is None:
                failed.append({'file': filename, 'ordinal': ordinal, 'reason': 'no_candidate_fits_verified_limits', 'current': current})
                continue
            lines, widths, tiers = plan
            candidate = render_soft_lines(lines, indent)
            if b.clean_text(candidate) != b.clean_text(current):
                raise AssertionError(f'flattened body changed: {filename}:{ordinal}')
            if candidate != current:
                old_tiers = []
                offset = 0
                for line in b.source_lines(current)[:-1]:
                    offset += len(line)
                    info = cut_tier(flat, offset)
                    old_tiers.append(info[1] if info else 'invalid')
                    if info and info[1] == 'existing_special_pause':
                        special_cut_rows.append({'file': filename, 'ordinal': ordinal, 'source': src.get('text', ''), 'before': current, 'cut_offset': offset, 'left': flat[:offset], 'right': flat[offset:], 'candidate': candidate})
                old_vector = tuple((old_tiers.count(t) for t in ('phrase', 'other_punctuation')))
                new_vector = tuple((tiers.count(t) for t in ('phrase', 'other_punctuation')))
                tier_values = {'sentence': 0, 'comma': 1, 'other_punctuation': 2, 'phrase': 3, 'invalid': 4, 'existing_special_pause': 0}

                def semantic_rank(items):
                    return (items.count('invalid') + items.count('phrase'), items.count('other_punctuation'), items.count('comma'))
                old_rank = semantic_rank(old_tiers)
                new_rank = semantic_rank(tiers)
                if new_rank < old_rank:
                    changed += 1
                    tier_changes[f"{','.join(old_tiers)} -> {','.join(tiers)}"] += 1
                    rows.append({'file': filename, 'ordinal': ordinal, 'source': src.get('text', ''), 'before': current, 'after': candidate, 'before_lines': b.source_lines(current), 'after_lines': lines, 'before_cut_tiers': old_tiers, 'after_cut_tiers': tiers, 'widths_px': [round(width, 2) for width in widths], 'flat_body_unchanged': True})
    report = {'title': 'Vinculum punctuation-first line-break audit', 'date': '2026-12-04', 'baseline': str(BASE), 'baseline_sha256': EXPECTED_SHA, 'rules': {'line_count': 'retain baseline rows when punctuation allows; merge unnecessary phrase rows rather than force balancing cuts', 'limits': {'max_lines': MAX_LINES, 'max_text_width_px': MAX_WIDTH}, 'boundary_priority': ['sentence', 'comma', 'other_punctuation', 'phrase_boundary'], 'line_balance': 'not optimized; punctuation/phrase quality first, then preserve or minimally move prior cuts', 'short_orphan_floor': 'each proposed row must retain at least four visible characters; existing short lines are left untouched unless manually reviewed', 'ellipsis_and_dash': 'existing special pauses frozen in automatic proposals; contextual manual review may override', 'body': 'only change soft-wrap markers; flattened translation must remain identical'}, 'summary': {'candidate_changes': changed, 'evaluated_pages': evaluated, 'skipped_short_or_unneeded': skipped_single_row, 'existing_special_adjacent_cuts': len(special_cut_rows), 'unresolved': len(failed), 'tier_changes': dict(tier_changes)}, 'candidate_changes': rows, 'special_adjacent_current_cuts': special_cut_rows, 'unresolved': failed}
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'summary': report['summary'], 'report': str(OUT), 'examples': rows[:30]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
