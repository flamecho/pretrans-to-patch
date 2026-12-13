"""Propose punctuation-first PSP story wraps without balancing line lengths.

Only high-confidence punctuation partitions are accepted here. Any partition
that needs an in-sentence fallback is kept in a separate review queue.
"""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import hashlib
import json
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path
AUDIT = Path(__file__).resolve().parent
WORK = AUDIT.parent
MATCHES = AUDIT / 'story_translation_match_audit_20261204.json'
OUTPUT = AUDIT / 'story_soft_wrap_plan_20261204_r1.json'
QUEUE = AUDIT / 'story_soft_wrap_review_queue_20261204_r1.json'
sys.path.insert(0, str(AUDIT))
import build_user_selected_font_resource as font_builder
TOKEN = re.compile('\\$[A-Za-z_][A-Za-z0-9_.]*;|%[A-Za-z]|\\{[^{}]+\\}|<[^<>]+>|\\\\[A-Za-z]+')
LOCATION = re.compile('^(?P<file>[^:]+):(?P<label>[^:]+):texts\\[(?P<index>\\d+)\\]$')
SENTENCE = set('。！？!?')
CLAUSE = set('，,；;')
OTHER = set('：:、')
CLOSE = set('”’」』）》】〕〉"\'')
PROHIBIT_START = set('，。！？；：、,.;:!?）】〕〉》」』”’')

def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

@lru_cache(maxsize=8)
def scene_document(filename):
    path = WORK / 'plain/scenario_psb' / f'{filename}.json'
    return read_json(path)

def find_row(location):
    match = LOCATION.fullmatch(location)
    if not match:
        return None
    doc = scene_document(match['file'])
    scenes = [s for s in doc['scenes'] if s.get('label') == match['label']]
    if len(scenes) != 1:
        raise ValueError(f'Ambiguous source scene at {location}')
    return scenes[0]['texts'][int(match['index'])]

def controls(text):
    return [m.group(0) for m in TOKEN.finditer(text)]

def punctuation_points(text):
    forbidden = set()
    token_positions = set()
    for match in TOKEN.finditer(text):
        forbidden.update(range(match.start() + 1, match.end()))
        token_positions.update(range(match.start(), match.end()))
    points = {}
    for i, char in enumerate(text):
        if char not in SENTENCE | CLAUSE | OTHER or i in token_positions:
            continue
        end = i + 1
        while end < len(text) and text[end] in SENTENCE | CLAUSE | OTHER | CLOSE:
            end += 1
        if end == len(text) or end in forbidden:
            continue
        if text[end] in PROHIBIT_START:
            continue
        if end and text[end - 1].isspace():
            continue
        tier = 0 if char in SENTENCE else 1 if char in CLAUSE else 2
        points[end] = min(tier, points.get(end, tier))
    return points

class Metrics:

    def __init__(self, font_root=None):
        self.actual_compiled_metrics = font_root is not None
        self.references = [read_json(Path(font_root) / f'textfont{slot}_16_0/readback/textfont{slot}_16_0.json' if font_root is not None else WORK / f'plain/font_psb/textfont{slot}_16_0.json')['code'] for slot in range(6)]

    @lru_cache(maxsize=65536)
    def advance(self, char, slot):
        native = self.references[slot]
        if self.actual_compiled_metrics:
            return float(native[char]['width'])
        if char.isspace() and char in native:
            return float(native[char]['width'])
        return font_builder.assigned_advance(char, 16, native)

    def width(self, text):
        text = text.replace('$cf.playerName;', '彩雪')
        visible = TOKEN.sub('', text)
        return max((sum((self.advance(ch, slot) for ch in visible)) for slot in range(6)))

def partition(text, row_count, limit, metrics):
    tiers = punctuation_points(text)
    points = [0, *sorted(tiers), len(text)]
    state = {(0, 0): ((0, 0), [])}
    for row in range(1, row_count + 1):
        for end in points[1:]:
            if row == row_count and end != len(text):
                continue
            if row != row_count and end == len(text):
                continue
            best = None
            for start in points:
                if start >= end:
                    break
                previous = state.get((row - 1, start))
                if previous is None:
                    continue
                content = text[start:end]
                if not content or content.isspace() or content[0].isspace():
                    continue
                if content[0] in PROHIBIT_START or metrics.width(content) > limit + 1e-06:
                    continue
                cost = previous[0]
                if end != len(text):
                    tier = tiers[end]
                    cost = (cost[0] + (tier == 2), cost[1] + (tier == 1))
                candidate = (cost, previous[1] + [end])
                if best is None or candidate < best:
                    best = candidate
            if best is not None:
                state[row, end] = best
    result = state.get((row_count, len(text)))
    if result is None:
        return None
    cuts = result[1]
    return [text[a:b] for a, b in zip([0] + cuts[:-1], cuts)]

def main():
    document = read_json(MATCHES)
    metrics = Metrics()
    output = []
    review = []
    counts = Counter()
    modes = Counter()
    for item in document['proposals']:
        text = item['target_candidate']
        source_lines = item['source_line_count']
        record = {'location': item['location'], 'source': item['source'], 'target_baseline': text, 'target': text, 'source_line_count': source_lines, 'target_line_count': 1}
        row = find_row(item['location'])
        if row is None:
            record['status'] = 'choice_retained_no_layout_change'
            counts[record['status']] += 1
            output.append(record)
            continue
        if row[2] != item['source']:
            raise ValueError(f"Source text drift: {item['location']}")
        state = row[5] if len(row) > 5 and isinstance(row[5], dict) else {}
        mode = state.get('msgwin')
        modes[mode] += 1
        if mode not in (0, 1):
            record['status'] = 'display_mode_needs_review'
            counts[record['status']] += 1
            output.append(record)
            review.append(record)
            continue
        width, height, max_rows = (400, 72, 3) if mode == 0 else (336, 240, 10)
        record.update({'display_mode': mode, 'width_limit': width, 'height': height, 'font_size': 16, 'line_height': 24, 'width_unwrapped': metrics.width(text), 'name_expansion': 'default 彩雪' if '$cf.playerName;' in text else None})
        visible_count = len(TOKEN.sub('', text))
        record['over_15_character_evaluation'] = visible_count > 15
        if source_lines == 1 and record['width_unwrapped'] <= width:
            record['status'] = 'source_single_line_retained_fits'
        elif visible_count <= 15 and record['width_unwrapped'] <= width:
            record['status'] = 'short_target_source_row_count_needs_review' if source_lines > 1 else 'short_target_retained'
        else:
            lines = partition(text, source_lines, width, metrics)
            if lines:
                record['status'] = 'punctuation_partition_proposed'
                record['target'] = '\n'.join(lines)
                record['target_line_count'] = len(lines)
                record['line_widths'] = [metrics.width(line) for line in lines]
            elif record['width_unwrapped'] > width:
                if record['width_unwrapped'] > width * source_lines:
                    for n in range(source_lines + 1, max_rows + 1):
                        lines = partition(text, n, width, metrics)
                        if lines:
                            break
                    if lines:
                        record['status'] = 'width_driven_extra_rows_proposed'
                        record['target'] = '\n'.join(lines)
                        record['target_line_count'] = len(lines)
                        record['line_widths'] = [metrics.width(line) for line in lines]
                    else:
                        record['status'] = 'width_requires_phrase_or_pause_review'
                else:
                    record['status'] = 'width_requires_phrase_or_pause_review'
            else:
                record['status'] = 'source_row_count_requires_phrase_review'
        if record['target'].replace('\n', '') != text:
            raise ValueError(f"Body altered: {item['location']}")
        if controls(record['target']) != controls(text):
            raise ValueError(f"Control sequence altered: {item['location']}")
        if 'needs_review' in record['status'] or 'requires_phrase' in record['status']:
            review.append(record)
        counts[record['status']] += 1
        output.append(record)
    report = {'title': '雅恋 PSP 正文软换行首轮提案', 'generated': '2026-12-04', 'source_match_report_sha256': sha(MATCHES), 'status': 'PROPOSAL_WITH_REVIEW_QUEUE', 'rule': '标点优先；无行长平衡目标；不为凑行数在句中分行；短语/省略号/破折号断点单独复核。', 'metrics_basis': {'msgwin_initializer': 'plain/script_psb/override.psb main instruction range 38–102', 'normal': {'width': 400, 'height': 72, 'font_size': 16, 'line_height': 24}, 'alternate': {'width': 336, 'height': 240, 'font_size': 16, 'line_height': 24}, 'glyph_advances': 'Final builder assigned_advance, with native spacing mappings preserved; maximum across all 6 font slots.', 'runtime_limitations': 'Static window/advance model; native wrapping, alternate mode and custom-name extremes still need runtime verification.'}, 'summary': dict(counts), 'display_modes': {str(k): v for k, v in modes.items()}, 'total': len(output), 'review_queue_count': len(review), 'body_changes': 0, 'protected_control_sequence_changes': 0, 'branch_page_record_or_speaker_changes': 0, 'game_resources_written': False, 'runtime_tested': False, 'items': output}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    QUEUE.write_text(json.dumps({'source_plan_sha256': sha(OUTPUT), 'count': len(review), 'items': review}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in ('items', 'metrics_basis')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
