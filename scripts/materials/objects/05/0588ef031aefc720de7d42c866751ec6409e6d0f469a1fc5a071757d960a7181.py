raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_0ffdd27a63 as _ptp_config
import importlib.util
import json
import sys
import zipfile
from pathlib import Path
WORK = Path(_ptp_config.value('input_da176ffdab'))
APPROVED_PHRASE_BOUNDARY = ('adv102.CSR', 148, 1)
APPROVED_PHRASE_BOUNDARY_TEXT = '我有本想找的'
sys.path.insert(0, str(WORK))
spec = importlib.util.spec_from_file_location('reflow', WORK / 'plan_semantic_reflow.py')
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
b = r.b
proposal = json.loads(r.PROPOSAL.read_text(encoding='utf-8'))
changed = {(item['file'], item['ordinal']): item for item in proposal['changed_records']}
font = r.ImageFont.truetype(str(b.WORK / 'font_preview/FOT-NewRodinPro-M.otf'), r.FONT_SIZE)
all_flat = []
pairs = []
with zipfile.ZipFile(r.BASE) as archive:
    for source_path in b.japanese_csr_files():
        source_records, _ = b.parse_csr(source_path.read_bytes())
        target_records, _ = b.parse_csr(archive.read(b.CSR_PREFIX + source_path.name))
        if len(source_records) != len(target_records):
            raise AssertionError(f'record count mismatch: {source_path.name}')
        for ordinal, (source, target) in enumerate(zip(source_records, target_records)):
            if 'text' not in source or 'text' not in target or '\x01' not in source['text']:
                continue
            entry = changed.get((source_path.name, ordinal))
            proposed_text = entry['after'] if entry else target['text']
            all_flat.append(r.clean_text(proposed_text))
            pairs.append((source_path.name, ordinal, source, target, proposed_text))
advances = b.make_width_table(b.SOURCE_FONT, ''.join(all_flat))
counts = {'records': 0, 'changed_records': len(changed), 'over23_lines': 0, 'over850_lines': 0, 'bad_boundary_records': 0, 'line_start_punctuation': 0, 'dependent_cut_records': 0, 'short_orphan_lines': 0, 'severe_imbalance_records': 0, 'flat_mismatch': 0, 'row_count_mismatch': 0, 'marker_count_mismatch': 0, 'byte_length_mismatch': 0, 'unresolved': len(proposal['unresolved_records'])}
flags = []
for name, ordinal, source, original, proposed_text in pairs:
    source_lines = b.source_lines(source['text'])
    lines = r.extract_current_lines(proposed_text)
    flat = r.clean_text(proposed_text)
    counts['records'] += 1
    if flat != r.clean_text(original['text']):
        counts['flat_mismatch'] += 1
    if len(lines) != len(source_lines):
        counts['row_count_mismatch'] += 1
    if proposed_text.count('\x01') != source['text'].count('\x01'):
        counts['marker_count_mismatch'] += 1
    if len(proposed_text.encode('utf-8')) != len(original['text'].encode('utf-8')):
        counts['byte_length_mismatch'] += 1
    source_widths = [max(1.0, font.getlength(line)) for line in source_lines]
    cuts = r.current_cut_positions(lines)
    indent = '\u3000' if '\x01\u3000' in proposed_text else ''
    score = r.score_partition(flat, lines, cuts, source_lines, source_widths, advances, indent, cuts)
    unapproved_hard_boundaries = score[2]
    if (name, ordinal, 1) == APPROVED_PHRASE_BOUNDARY:
        if lines[1] != APPROVED_PHRASE_BOUNDARY_TEXT:
            raise AssertionError('approved manual phrase boundary changed')
        unapproved_hard_boundaries = max(0, unapproved_hard_boundaries - 1)
    counts['over23_lines'] += sum((r.visible_count(line) > r.MAX_VISIBLE_CHARS for line in lines))
    counts['bad_boundary_records'] += int(unapproved_hard_boundaries > 0)
    counts['short_orphan_lines'] += score[3]
    counts['severe_imbalance_records'] += int(score[4] > 0)
    bad_widths = []
    indent_width = advances.get(indent, 0.0) if indent else 0.0
    for row, line in enumerate(lines):
        width = sum((advances[ch] for ch in line)) + (indent_width if row else 0.0)
        if width > r.MAX_WIDTH + 0.01:
            bad_widths.append((row + 1, round(width, 2)))
    counts['over850_lines'] += len(bad_widths)
    leading_punctuation = []
    dependent_ends = []
    for row in range(1, len(lines)):
        first = lines[row].lstrip('\u3000')[:1]
        if first in b.CLOSE_PUNCTUATION and (not r.source_starts_punctuation(source_lines[row])):
            leading_punctuation.append((row + 1, first))
        if lines[row - 1] and lines[row - 1][-1] in b.BAD_LINE_END and (not ((name, ordinal, row - 1) == APPROVED_PHRASE_BOUNDARY and lines[row - 1] == APPROVED_PHRASE_BOUNDARY_TEXT)):
            dependent_ends.append((row, lines[row - 1][-1]))
    counts['line_start_punctuation'] += len(leading_punctuation)
    counts['dependent_cut_records'] += int(bool(dependent_ends))
    reasons = []
    if unapproved_hard_boundaries:
        reasons.append(f'hard-boundary count={unapproved_hard_boundaries}')
    if score[3]:
        reasons.append(f'short-orphan count={score[3]}')
    if score[4]:
        reasons.append('severe line-length imbalance')
    if bad_widths:
        reasons.append(f'width over limit={bad_widths}')
    if leading_punctuation:
        reasons.append(f'line-start punctuation={leading_punctuation}')
    if dependent_ends:
        reasons.append(f'dependent ending={dependent_ends}')
    if reasons:
        flags.append({'file': name, 'ordinal': ordinal, 'source_lines': source_lines, 'before': r.extract_current_lines(original['text']), 'after': lines, 'reasons': reasons})
report = WORK / 'build_v4/reflow_final_audit.json'
report.write_text(json.dumps({'counts': counts, 'flags': flags}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(counts, ensure_ascii=False, indent=2))
print(f'manual review flags: {len(flags)}')
print(f'report: {report}')
