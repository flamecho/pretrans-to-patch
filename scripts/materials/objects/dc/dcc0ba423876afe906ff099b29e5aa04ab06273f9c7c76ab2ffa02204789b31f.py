from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import collections, hashlib, json, re, sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_release as b
BASE = b.OUTPUT / '[NS-JP]Vinculum Hearts ～アイリス魔法学園～_v1.4.0_简体中文补丁_v1.3_霞鹜晰黑_20261204.zip'
EXPECTED_BASE_SHA256 = 'c4f18991d80d0a5f0f380d08623b68abe051334e74454f153bdf7338a1fda52f'
REPORT = b.DURABLE / '标点与超15字排版复核_v4_20261204.json'
MAX_LINES = 3
MAX_VISIBLE_CHARS = 23
MAX_WIDTH_PX = 850.0
MANUAL_LINES = _ptp_config.value('manual_lines_8582c36485')
MANUAL_REVIEW = _ptp_config.value('manual_review_88b7c5b73c')

def visible_text(text):
    text = re.sub('\\{\\{.*?\\}\\}', '名', text)
    text = re.sub('</?[^>]+>', '', text)
    return text

def line_width(line, advances):
    visible = re.sub('\\{\\{.*?\\}\\}', '名', line)
    visible = re.sub('</?[^>]+>', '', visible)
    return sum((advances[ch] for ch in visible if ch in advances))

def cut_class(left):
    text = left.rstrip()
    while text and text[-1] in '”’」』）》】〕〗':
        text = text[:-1]
    if text.endswith(('……', '…')):
        return 'ellipsis'
    if text.endswith(('——', '――', '—', '―')):
        return 'dash'
    if text.endswith(('。', '！', '？', '!', '?')):
        return 'sentence'
    if text.endswith(('，', '、', ',')):
        return 'comma'
    if text.endswith(('；', '：', ';', ':')):
        return 'other_punctuation'
    return 'phrase'

def main():
    if not BASE.is_file():
        raise FileNotFoundError(BASE)
    actual_sha = b.sha(BASE)
    if actual_sha != EXPECTED_BASE_SHA256:
        raise AssertionError(f'v1.3 baseline hash mismatch: {actual_sha}')
    all_targets = []
    source_cache = {}
    target_cache = {}
    with zipfile.ZipFile(BASE, 'r') as archive:
        for source_path in b.japanese_csr_files():
            name = source_path.name
            source_records, source_labels = b.parse_csr(source_path.read_bytes())
            target_records, target_labels = b.parse_csr(archive.read(b.CSR_PREFIX + name))
            if len(source_records) != len(target_records) or list(source_labels) != list(target_labels):
                raise AssertionError(f'record/label mismatch: {name}')
            source_cache[name] = source_records
            target_cache[name] = target_records
            for ordinal, (src, dst) in enumerate(zip(source_records, target_records)):
                if 'text' in dst:
                    all_targets.append(b.clean_text(dst['text']))
    advances = b.make_width_table(b.SOURCE_FONT, ''.join(all_targets))
    candidate_map = {}
    candidate_rows = []
    for key, lines in MANUAL_LINES.items():
        name, ordinal = key
        src = source_cache[name][ordinal]
        dst = target_cache[name][ordinal]
        if 'text' not in src or 'text' not in dst:
            raise AssertionError(f'manual target is not a text record: {key}')
        original = dst['text']
        indent = '\u3000' if '\x01\u3000' in original else ''
        proposed = ('\x01' + indent).join(lines)
        if b.clean_text(proposed) != b.clean_text(original):
            raise AssertionError(f'flattened body changed: {key}')
        if any((len(visible_text(line)) > MAX_VISIBLE_CHARS for line in lines)):
            raise AssertionError(f'candidate exceeds {MAX_VISIBLE_CHARS} visible chars: {key}')
        widths = [line_width(line, advances) for line in lines]
        if any((width > MAX_WIDTH_PX + 0.01 for width in widths)):
            raise AssertionError(f'candidate exceeds text width: {key} {widths}')
        if len(lines) > MAX_LINES:
            raise AssertionError(f'candidate exceeds line limit: {key}')
        if any((line and re.match('[，、。！？!?；：:…）\\]】」』〉》〕〗”’]', line) for line in lines[1:])):
            raise AssertionError(f'candidate has wrapped line starting with punctuation: {key}')
        candidate_map[key] = proposed
        candidate_rows.append({'file': name, 'ordinal': ordinal, 'before': original, 'after': proposed, 'before_lines': b.source_lines(original), 'after_lines': lines, 'before_marker_count': original.count('\x01'), 'after_marker_count': proposed.count('\x01'), 'before_utf8_bytes': len(original.encode('utf-8')), 'after_utf8_bytes': len(proposed.encode('utf-8')), 'visible_chars': [len(visible_text(line)) for line in lines], 'widths_px': [round(width, 2) for width in widths], 'flat_body_unchanged': True})
    page_audit = []
    totals = collections.Counter()
    break_classes = collections.Counter()
    ellipsis_breaks = []
    dash_breaks = []
    long_lines = []
    potential_overflow_pages = []
    for name, records in target_cache.items():
        source_records = source_cache[name]
        for ordinal, (src, dst) in enumerate(zip(source_records, records)):
            if 'text' not in dst:
                continue
            totals['text_records'] += 1
            text = candidate_map.get((name, ordinal), dst['text'])
            flat = b.clean_text(text)
            lines = b.source_lines(text)
            visible = visible_text(flat)
            widths = [line_width(line, advances) for line in lines]
            counts = [len(visible_text(line)) for line in lines]
            source_has_explicit_breaks = '\x01' in src.get('text', '')
            char_limit_applies = source_has_explicit_breaks
            if len(visible) > 15:
                totals['pages_over_15_evaluated'] += 1
                fits = max(widths, default=0) <= MAX_WIDTH_PX + 0.01 and (not char_limit_applies or max(counts, default=0) <= MAX_VISIBLE_CHARS)
                page_audit.append({'file': name, 'ordinal': ordinal, 'visible_chars': len(visible), 'source_has_explicit_breaks': source_has_explicit_breaks, 'soft_breaks': text.count('\x01'), 'rows': len(lines), 'max_row_chars': max(counts, default=0), 'max_row_width_px': round(max(widths, default=0), 2), 'decision': 'current_layout_fits_verified_width_and_source_row_limit' if fits else 'requires_layout_review'})
            else:
                totals['pages_15_or_fewer'] += 1
            if '\x01' not in src.get('text', '') and len(visible) > 15:
                totals['over15_source_single_row_evaluated'] += 1
                if max(widths, default=0) <= MAX_WIDTH_PX + 0.01:
                    totals['over15_single_row_fits_width'] += 1
            for row, (line, width, count) in enumerate(zip(lines, widths, counts), 1):
                if count > MAX_VISIBLE_CHARS or width > MAX_WIDTH_PX + 0.01:
                    long_lines.append({'file': name, 'ordinal': ordinal, 'row': row, 'chars': count, 'width_px': round(width, 2), 'text': line})
            if source_has_explicit_breaks:
                totals['explicit_source_pages_evaluated_for_23_char_rows'] += int(len(visible) > 15)
                totals['rows_over_23'] += sum((count > MAX_VISIBLE_CHARS for count in counts))
            totals['rows_over_850px'] += sum((width > MAX_WIDTH_PX + 0.01 for width in widths))
            if len(visible) > 15 and (source_has_explicit_breaks and max(counts, default=0) > MAX_VISIBLE_CHARS or max(widths, default=0) > MAX_WIDTH_PX + 0.01):
                potential_overflow_pages.append({'file': name, 'ordinal': ordinal, 'visible_chars': len(visible), 'source_has_explicit_breaks': source_has_explicit_breaks, 'lines': lines, 'widths_px': [round(x, 2) for x in widths]})
            cut = 0
            for row, line in enumerate(lines[:-1], 1):
                cut += len(line)
                kind = cut_class(flat[:cut])
                break_classes[kind] += 1
                entry = {'file': name, 'ordinal': ordinal, 'row': row, 'left': line, 'right': lines[row], 'class': kind, 'source_row_after': b.source_lines(src.get('text', ''))[row] if row < len(b.source_lines(src.get('text', ''))) else ''}
                if kind == 'ellipsis':
                    ellipsis_breaks.append(entry)
                elif kind == 'dash':
                    dash_breaks.append(entry)
    report = {'title': 'Vinculum Hearts full-script punctuation and >15-character page wrap review', 'date': '2026-12-04', 'baseline': str(BASE), 'baseline_sha256': actual_sha, 'rules': {'page_review_trigger_visible_chars_gt': 15, 'priority': ['sentence_period_and_comma', 'other_suitable_punctuation', 'semantic_phrase_boundary'], 'ellipsis_and_dash': 'review each boundary using its surrounding phrase; do not split a token or continuation mechanically', 'line_start_punctuation': 'avoid', 'body': 'soft-wrap markers only; flattening must reproduce the baseline translation exactly', 'max_rows': MAX_LINES, 'max_visible_chars_per_row': MAX_VISIBLE_CHARS, 'max_text_width_px': MAX_WIDTH_PX, 'preserved': ['dynamic names', 'control codes', 'branches', 'page boundaries']}, 'summary': {**dict(totals), 'changed_records': len(candidate_rows), 'ellipsis_boundaries_for_context_review': len(ellipsis_breaks), 'dash_boundaries_for_context_review': len(dash_breaks), 'punctuation_break_class_counts': dict(break_classes), 'candidate_rows_over_limits': sum((1 for x in long_lines if (x['file'], x['ordinal']) in candidate_map))}, 'manual_review': MANUAL_REVIEW, 'candidate_changes': candidate_rows, 'pages_over_15': page_audit, 'remaining_over_limit_rows': long_lines, 'remaining_over_limit_pages_over_15': potential_overflow_pages, 'ellipsis_boundaries': ellipsis_breaks, 'dash_boundaries': dash_breaks, 'measurement_note': "Widths use the accepted font's advances; punctuation candidate preserves all advances, so vertical glyph movement has no impact on wrap width. Dynamic tokens were measured as one representative fullwidth character.", 'release_status': 'proposal only; no new patch ZIP produced before font-preview confirmation'}
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'baseline_sha256': actual_sha, 'summary': report['summary'], 'candidate_changes': len(candidate_rows), 'report': str(REPORT), 'examples': [{'file': x['file'], 'ordinal': x['ordinal'], 'after': x['after_lines']} for x in candidate_rows]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
