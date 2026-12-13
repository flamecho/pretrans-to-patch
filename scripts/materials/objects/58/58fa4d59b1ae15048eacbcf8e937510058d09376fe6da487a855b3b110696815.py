"""Freeze 319 definition donors and review only inserted soft line breaks.

The Consumer uses a native 272x128 Console. This report does not assume its
native automatic wrapping, tab, line-pitch or scrolling behavior is tested.
"""
from __future__ import annotations
import _ptp_source_config_764740c6c9 as _ptp_config
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
INVENTORY = AUDIT / 'visible_surface_inventory.json'
AUX = AUDIT / 'aux_translation_proposals.json'
OUTPUT = AUDIT / 'dictionary_definition_layout_review_20261204.json'
FONT_ROOT = WORK / 'production_fonts_20261204_r3'
PROHIBIT_START = set('，。！？；：、,.;:!?）】〕〉》」』”’')
TOKEN = re.compile('\\$[A-Za-z_][A-Za-z0-9_.]*;|%[A-Za-z]|\\{[^{}]+\\}|<[^<>]+>|\\\\[A-Za-z]+')
CUTS = _ptp_config.value('cuts_2782948555')
UNRESOLVED = _ptp_config.value('unresolved_1a0d0b7ab3')
SPECIFIC_REASONS = _ptp_config.value('specific_reasons_7cf26e026e')
WORDING_RISK_PROPOSALS = _ptp_config.value('wording_risk_proposals_5844ccc4bc')

def boundary_notes(lines):
    result = []
    for n, (left, right) in enumerate(zip(lines, lines[1:]), 1):
        final = left.rstrip('」』”’）》】〕〉')
        last = final[-1]
        if last in '。！？!?':
            kind, reason = ('sentence_punctuation', '完整释义句已结束，优先在句末标点后分行。')
        elif last in '，,；;':
            kind, reason = ('clause_punctuation', '在现有分句标点后分行，保留上下句的因果/并列/转折顺序。')
        elif last in '、・：:':
            kind, reason = ('other_punctuation', '句末与分句断点不足时，在其他现有标点处分行，不拆枚举单项。')
        elif last in '…―—':
            kind, reason = ('context_reviewed_pause', '读完整说明后按此处停顿或旁白转折分行，未按符号位置一律切分。')
        else:
            kind, reason = ('manually_reviewed_phrase', '为源行数及实测宽度选取已读过的自然短语边界；不使用行长平衡目标。')
        result.append({'break_after_content_row': n, 'left_full_line': left, 'right_full_line': right, 'kind': kind, 'reason': reason})
    return result

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
    inventory_sha = sha(INVENTORY)
    aux_sha = sha(AUX)
    entries = [x for x in read(INVENTORY)['items'] if x['surface'] == 'dictionary_entry']
    assert len(entries) == 319
    terms = {int(re.search('dic\\.data\\[(\\d+)\\]', x['location'])[1]): x for x in read(AUX)['items'] if x['surface'] == 'dictionary_term'}
    font_json_paths = [FONT_ROOT / f'textfont{i}_16_0/readback/textfont{i}_16_0.json' for i in range(6)]
    codes = [read(p)['code'] for p in font_json_paths]

    def widths(text):
        visible = TOKEN.sub('', text)
        return [sum((float(code[c]['width']) for c in visible)) for code in codes]
    items = []
    for entry in entries:
        index = int(re.search('dic\\.data\\[(\\d+)\\]', entry['location'])[1])
        candidates = entry['translation_candidates']
        assert len(candidates) == 1 and entry['candidate_translation_count'] == 1
        donor = candidates[0]
        target = donor['translation']
        header = re.match('^【[^】]+】', target)
        assert header, (index, 'Expected exactly one leading extraction header')
        stripped_header, body = (header.group(0), target[header.end():])
        assert stripped_header + body == target
        assert '\n' not in body and '\r' not in body and ('|' not in body)
        source_lines = entry['source'].split('\n')
        indents = [re.match('^[\\t ]*', line)[0] for line in source_lines]
        assert all((len(source_line) > len(indent) for source_line, indent in zip(source_lines, indents)))
        row_count = len(source_lines)
        flat_widths = widths(body)
        record = {'index': index, 'location': entry['location'], 'source_term': entry['context']['key'], 'current_target_term': terms[index]['target'], 'source': entry['source'], 'source_line_count': row_count, 'source_lines': source_lines, 'source_structural_indents': indents, 'source_indent_lengths': list(map(len, indents)), 'database_candidate_id': donor['id'], 'database_candidate_source': donor['source'], 'database_donor_full_translation': target, 'stripped_initial_extraction_header': stripped_header, 'database_donor_full_translation_sha256': hashlib.sha256(target.encode('utf-8')).hexdigest(), 'body_baseline': body, 'body_baseline_sha256': hashlib.sha256(body.encode('utf-8')).hexdigest(), 'body_char_count': len(body), 'unwrapped_advance_by_font_slot': flat_widths, 'unwrapped_max_advance': max(flat_widths), 'width_limit': 272, 'capacity_lower_bound_rows_without_indents': max(1, math.ceil(max(flat_widths) / 272)), 'body_frozen': True, 'native_console_wrap_and_pitch': 'UNKNOWN', 'height_status': 'UNRESOLVED_NATIVE_CONSOLE_LINE_PITCH_AND_TAB_SEMANTICS', 'runtime_acceptance': 'NOT_TESTED'}
        if index in WORDING_RISK_PROPOSALS:
            record['separate_wording_risk_proposal_not_applied'] = WORDING_RISK_PROPOSALS[index]
        if row_count == 1 and max(flat_widths) <= 272:
            lines = [body]
            status = 'SOURCE_SINGLE_LINE_RETAINED_STATIC_FIT'
            reason = '源释义无显式换行，当前译文按实际16px字宽可容纳；不添加换行。'
        elif index in CUTS:
            lines = CUTS[index].split('|')
            status = 'MANUALLY_REVIEWED_FIXED_ROW_CANDIDATE'
            reason = SPECIFIC_REASONS.get(index, '读完整释义后手定标点/自然短语边界；具体前后行及断点层级见break_notes。只因源行数及272px宽度约束增加必要断点，不以行长均衡为目标。')
        else:
            lines = None
            status = 'UNRESOLVED_SEMANTIC_OR_SOURCE_ROW_CONFLICT' if index in UNRESOLVED else 'BASELINE_FROZEN_NOT_YET_SEMANTICALLY_REVIEWED'
            reason = UNRESOLVED.get(index, '已建立完整冻结基线，尚未完成此条分行人工语义审阅。')
        if lines is not None:
            assert ''.join(lines) == body, (index, 'Frozen wording changed')
            assert len(lines) == row_count, (index, 'Japanese row count changed')
            assert all(lines) and all((not line.isspace() for line in lines))
            assert all((line[0] not in PROHIBIT_START for line in lines[1:])), (index, 'Leading punctuation')
            assert TOKEN.findall('\n'.join(lines)) == TOKEN.findall(body), (index, 'Control sequence changed')
            measured = [widths(line) for line in lines]
            maxima = [max(w) for w in measured]
            if max(maxima) > 272:
                record.update({'status': 'UNRESOLVED_REVIEWED_BREAKS_STILL_OVERWIDTH', 'reason': '语义断点已审，但至少一行实际advance超过272px，不作为可合入候选。', 'reviewed_lines_not_accepted': lines, 'line_advance_maxima': maxima})
            else:
                target_lines = [indent + line for indent, line in zip(indents, lines)]
                reconstructed = ''.join((line[len(indent):] for line, indent in zip(target_lines, indents)))
                assert reconstructed == body
                record.update({'status': status, 'reason': reason, 'content_lines': lines, 'break_notes': boundary_notes(lines), 'target_lines_with_source_indents': target_lines, 'target': '\n'.join(target_lines), 'line_advances_by_font_slot': measured, 'line_advance_maxima': maxima, 'accepted_scope': 'content advance only; original indentation reproduced; native tabs/vertical layout still unverified', 'body_changes_after_removing_inserted_newlines_and_exact_source_indents': 0, 'protected_control_sequence_changes': 0, 'source_row_count_and_structural_indent_changes': 0})
        else:
            record.update({'status': status, 'reason': reason})
        items.append(record)
    assert inventory_sha == sha(INVENTORY) and aux_sha == sha(AUX), 'An input changed during this read-only review'
    counts = Counter((x['status'] for x in items))
    report = {'date': '2026-12-04', 'scope': 'All 319 dictionary data-field definitions', 'status': 'FIXED_BASELINES_WITH_STATIC_LAYOUT_CANDIDATES_AND_NATIVE_UNKNOWNS', 'input_inventory_sha256': inventory_sha, 'aux_proposals_sha256': aux_sha, 'baseline_count': len(items), 'summary': dict(counts), 'font_readback_inputs': [{'path': str(p), 'sha256': sha(p)} for p in font_json_paths], 'static_candidate_count': sum((v for k, v in counts.items() if k in ('SOURCE_SINGLE_LINE_RETAINED_STATIC_FIT', 'MANUALLY_REVIEWED_FIXED_ROW_CANDIDATE'))), 'unresolved_count': sum((v for k, v in counts.items() if k not in ('SOURCE_SINGLE_LINE_RETAINED_STATIC_FIT', 'MANUALLY_REVIEWED_FIXED_ROW_CANDIDATE'))), 'unresolved_height_acceptance_count': 319, 'fully_native_geometry_verified_count': 0, 'all_baselines_read_for_this_review': True, 'frozen_donor_policy': 'Exactly the first leading 【…】 extraction header is removed; every remaining character is frozen as body_baseline. No stripping or term replacement in the body.', 'measurement': 'Maximum sum of final compiled/readback 16px variant-0 glyph width advances across six faces; limit 272. Source structural tabs are reproduced but are not assigned invented visual widths.', 'consumer': {'widget': 'native Console', 'width': 272, 'height': 128, 'font_px': 16, 'native_auto_wrap': 'UNKNOWN', 'native_line_pitch': 'UNKNOWN', 'native_tab_semantics': 'UNKNOWN'}, 'definition_height_acceptance': 'UNVERIFIED: source row count preserved, but static advance fit does not establish native line pitch/scroll behavior or tab expansion.', 'script_sha256': sha(__file__), 'proposals_modified': False, 'game_resources_written': False, 'runtime_tested': False, 'items': items}
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('baseline_count', 'summary', 'static_candidate_count', 'unresolved_count')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
