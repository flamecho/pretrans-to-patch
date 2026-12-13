"""Reflow replay synopses without changing their wording or explicit line count."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e929e94767 as _ptp_config
import json
import re
import sys
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
PROPOSAL = AUDIT / 'replay_translation_proposals.json'
INVENTORY = AUDIT / 'visible_surface_inventory.json'
REVIEW_REPORT = AUDIT / 'replay_translation_review.json'
JIEBA_DIR = Path.home() / _ptp_config.value('input_d3dddbd3f7') / 'skills' / 'pretrans-to-patch' / 'dependencies' / 'python' / 'py3-none-any'
sys.path.insert(0, str(JIEBA_DIR))
try:
    import jieba
except ImportError as exc:
    raise SystemExit('The bundled jieba tokenizer is unavailable; no proposal files were changed.') from exc
TERMS = _ptp_config.value('text_data_de4e0849d5')
FUNCTION_ENDINGS = set('的地得和与在把将从向对为被让给跟及而又还仍才却就便上过着了')
FUNCTION_STARTS = set('的地得了着上下来去和与被把将从向给及而且呢吗')
PUNCTUATION = '，。！？；：、,.;:!?'
ELLIPSIS = '…'
MAX_PREFERRED_LINE_LENGTH = 8

def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def token_boundaries(text: str) -> set[int]:
    points = {0, len(text)}
    cursor = 0
    for token in jieba.cut(text, cut_all=False):
        cursor += len(token)
        points.add(cursor)
    for point in tuple(points):
        if point <= 0 or point >= len(text):
            continue
        if text[point - 1] in '“‘（《「『' or text[point] in '”’）》」』':
            points.discard(point)
        if text[point - 1] in '…—' and text[point] in '…—':
            points.discard(point)
        if text[point] in PUNCTUATION:
            points.discard(point)
    return points

def protected_term_cuts(text: str) -> set[int]:
    cuts = set()
    for term in TERMS.split():
        start = 0
        while (found := text.find(term, start)) >= 0:
            cuts.update(range(found + 1, found + len(term)))
            start = found + 1
    return cuts

def reflow(text: str, line_count: int) -> list[str]:
    for term in TERMS.split():
        jieba.add_word(term, freq=1000000)
    word_boundaries = token_boundaries(text)
    protected_cuts = protected_term_cuts(text)
    points = list(range(len(text) + 1))
    average = len(text) / line_count
    states: dict[tuple[int, int], tuple[float, list[int]]] = {(0, 0): (0.0, [])}
    for line_number in range(1, line_count + 1):
        for end in points:
            if end == 0:
                continue
            best: tuple[float, list[int]] | None = None
            for start in points:
                if start >= end:
                    break
                previous = states.get((line_number - 1, start))
                if previous is None:
                    continue
                remaining_lines = line_count - line_number
                remaining_chars = len(text) - end
                if remaining_lines == 0 and end != len(text):
                    continue
                if remaining_lines and remaining_chars < remaining_lines:
                    continue
                width = end - start
                if width > 10:
                    continue
                cost = previous[0] + 0.2 * (width - average) ** 2
                if width > MAX_PREFERRED_LINE_LENGTH:
                    cost += 28 * (width - MAX_PREFERRED_LINE_LENGTH) ** 2
                if width < 3:
                    cost += 22 * (3 - width) ** 2
                if end < len(text):
                    previous_char = text[end - 1]
                    next_char = text[end]
                    if previous_char in PUNCTUATION or previous_char in ELLIPSIS:
                        cost -= 32
                    if previous_char in FUNCTION_ENDINGS:
                        cost += 28
                    if next_char in FUNCTION_STARTS:
                        cost += 28
                    if previous_char in '，。！？；：':
                        cost -= 2
                    if end not in word_boundaries:
                        cost += 20
                    if end in protected_cuts:
                        cost += 100
                candidate = (cost, previous[1] + [end])
                if best is None or candidate[0] < best[0]:
                    best = candidate
            if best is not None:
                states[line_number, end] = best
    result = states.get((line_count, len(text)))
    if result is None:
        raise ValueError(f'Unable to preserve {line_count} lines for text of length {len(text)}')
    cuts = result[1]
    return [text[start:end] for start, end in zip([0] + cuts[:-1], cuts)]

def main() -> int:
    proposal = read_json(PROPOSAL)
    inventory = read_json(INVENTORY)
    inventory_by_location = {item['location']: item for item in inventory['items'] if item['surface'] == 'replay_summary'}
    edits = []
    unresolved = []
    original_punctuation_breaks = 0
    reviewed_punctuation_breaks = 0
    all_breaks = 0
    max_line_length = 0
    for item in proposal['items']:
        if item['surface'] != 'replay_summary_synopsis':
            continue
        source_item = inventory_by_location[item['location']]
        source_lines = source_item['source'].splitlines()
        old_lines = item['target'].splitlines()
        count = item['source_line_count']
        if len(old_lines) != count or len(source_lines) != count:
            raise ValueError(f"Original line count mismatch at {item['location']}")
        new_content = reflow(item['target_unwrapped'], count)
        new_lines = []
        for index, content in enumerate(new_content):
            indent_match = re.match('^\\s*', source_lines[index])
            indent = indent_match.group(0) if indent_match else ''
            new_lines.append(indent + content)
        old_content = [line.strip() for line in old_lines]
        for content in old_content[:-1]:
            if content and content[-1] in PUNCTUATION + ELLIPSIS + '—～':
                original_punctuation_breaks += 1
        for content in new_content[:-1]:
            if content and content[-1] in PUNCTUATION + ELLIPSIS + '—～':
                reviewed_punctuation_breaks += 1
        all_breaks += count - 1
        max_line_length = max(max_line_length, *(len(line) for line in new_content))
        if old_content != new_content:
            edits.append({'location': item['location'], 'source_line_count': count, 'before': old_content, 'after': new_content, 'wording_changed': False})
            item['target'] = '\n'.join(new_lines)
            item['target_line_count'] = len(new_lines)
    report = _ptp_config.value('text_mapping_efecd2698f')
    PROPOSAL.write_text(json.dumps(proposal, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    REVIEW_REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report['metrics'], ensure_ascii=False, indent=2))
    return 0
if __name__ == '__main__':
    raise SystemExit(main())
