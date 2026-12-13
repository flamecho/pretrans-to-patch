"""Persist intake evidence only; do not approve or rewrite any translation."""
from __future__ import annotations
import _ptp_source_config_dd3699d310 as _ptp_config
import hashlib
import json
from pathlib import Path
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from scan_candidates import db

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def dump_lines(path, values):
    path.write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in values)), encoding='utf8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def selector(row):
    return {key: row[key] for key in ('file', 'pid', 'book', 'sheet', 'row')}

def brief(row):
    return {**selector(row), 'source': row['source'], 'match_method': row['method'], 'database_candidates': row['candidates'], 'status': 'unapproved_intake_evidence'}

def main():
    input_files = ('story_raw.jsonl', 'matching_candidates.jsonl')
    input_hashes = {name: sha(HERE / name) for name in input_files}
    rows = [json.loads(line) for line in (HERE / 'matching_candidates.jsonl').read_text(encoding='utf8').splitlines()]
    database_rows, database_info = db()
    database_info['rengong_rows'] = database_info.pop('human_rows')
    database_info['human_translation_provenance_verified'] = False
    database_info['provenance_note'] = 'rengong is the supplied SQLite field name, not independent proof of human translation or proofreading.'
    database_by_id = {rid: {'id': rid, 'source': source, 'target': target, 'origin': origin} for rid, source, target, origin in database_rows}
    shifted_ids = set(range(25357, 25398))
    affected = [row for row in rows if any((c['id'] in shifted_ids for c in row['candidates']))]
    assert len(affected) == 41
    assert all((row['pid'] == 2928 and 205 <= row['row'] <= 448 for row in affected))
    source_by_db = {}
    for row in affected:
        matching_ids = [c['id'] for c in row['candidates'] if c['id'] in shifted_ids]
        assert len(matching_ids) == 1
        source_by_db[matching_ids[0]] = row
    assert set(source_by_db) == shifted_ids
    shift_evidence = []
    for rid in sorted(shifted_ids):
        source_row = source_by_db[rid]
        previous_id = rid - 1
        target_donor = rid + 1 if rid < 25397 else None
        shift_evidence.append({**brief(source_row), 'problem': 'database_target_semantically_belongs_to_previous_unique_database_source', 'matching_database_id': rid, 'target_corresponds_to_database_source_id': previous_id, 'previous_database_source': database_by_id[previous_id]['source'], 'possible_realign_target_database_id': target_donor, 'possible_realign_target': database_by_id[target_donor]['target'] if target_donor else None, 'possible_realign_status': 'context_supported_candidate_not_applied' if target_donor else 'no_alternative_target_in_the_exact_source_row_direct_translation_needed', 'review_note': 'Re-align by verified source/target meaning. Do not shift every script row: common strings inside this interval resolve to unrelated database IDs.'})
    dump_lines(HERE / 'db_shift_evidence.jsonl', shift_evidence)
    affected_database_order = [database_by_id[rid] for rid in range(25356, 25400)]
    dump(HERE / 'db_shift_source_order.json', affected_database_order)
    origin_book = [row for row in rows if row['pid'] == 2928]
    context = [brief(row) for row in origin_book if 150 <= row['row'] <= 490]
    dump_lines(HERE / 'db_shift_context.jsonl', context)
    unaffected_common = [brief(row) for row in origin_book if 205 <= row['row'] <= 448 and (not any((c['id'] in shifted_ids for c in row['candidates'])))]
    differences = [{**selector(row), 'command': row['cmd'], 'source': row['source'], 'language_cells': row['language_cells'], 'status': 'source_field_difference_requires_consumer_evidence'} for row in rows if row['language_cells'].get('English') and row['language_cells']['English'] != row['source']]
    assert len(differences) == 27
    assert {row['language_cells']['English'] for row in differences} == {'Input'}
    dump_lines(HERE / 'mirror_differences.jsonl', differences)
    english_nonempty = sum((bool(r['language_cells'].get('English')) for r in rows))
    english_equal = sum((bool(r['language_cells'].get('English')) and r['language_cells']['English'] == r['source'] for r in rows))
    simplified_nonempty = sum((bool(r['language_cells'].get('Simplified characters')) for r in rows))
    assert (english_nonempty, english_equal, simplified_nonempty) == (19339, 19312, 0)
    source_and_db_name_difference = []
    for row in affected:
        for candidate in row['candidates']:
            if '<param=' in row['source']:
                source_and_db_name_difference.append({**selector(row), 'source': row['source'], 'database_id': candidate['id'], 'database_source': candidate['source'], 'database_target': candidate['target']})
    risk_report = _ptp_config.value('text_mapping_546dcf7c78')
    dump(HERE / 'quality_risks.json', risk_report)
    report_path = HERE / 'intake_report.json'
    report = json.loads(report_path.read_text(encoding='utf8'))
    report['translation_database'] = database_info
    report['mirrors'].update({'English_nonempty': english_nonempty, 'English_equals_Text_nonempty': english_equal, 'English_differs_Text_nonempty': len(differences), 'English_different_values': {'Input': len(differences)}, 'Simplified_characters_nonempty': simplified_nonempty})
    report['quality_status'] = 'candidates_unapproved_known_database_semantic_misalignment'
    report['known_shifted_database_rows'] = len(shifted_ids)
    report['known_shifted_source_occurrences'] = len(affected)
    report['full_manual_semantic_review_done'] = False
    report['quality_evidence'] = ['quality_risks.json', 'quality_review.md', 'db_shift_evidence.jsonl', 'db_shift_source_order.json', 'db_shift_context.jsonl', 'mirror_differences.jsonl']
    report['candidate_adoption_blocked_until'] = risk_report['adoption_gates']
    dump(report_path, report)
    text = ['# 剧情候选质量风险交接', '', '状态：只读盘点；尚未批准候选、修订正式译文或构建补丁。未启动游戏，runtime_tested: false。', '', '35,268条Text字段的匹配是候选覆盖，不能当作全文语义验收。本次已人工核实一处连续错位，并完整列出27条英语栏差异；未进行全文逐条人工校对。', '', '## 连续错位', '', 'sharedassets1.assets / PID2928 / BAmad_07c.book / sheet0：row205–448，对应DB25357–25397，共41条。库中当前译文的语义属于前一个唯一DB源条目。', '', '前锚点row187 / DB25356：稽古場へと向かう車の中で。 → 在前往排练场的车里。（对齐正确）', '', _ptp_config.value('text_data_319598ee10'), '', f'库ID顺移不等于脚本row顺移。区间内有{len(unaffected_common)}个通用短句使用早期DB条目，当前并无这处错位；必须保留原始选择器。41条问题库条目在本次35,268条中恰好各出现一次，未发现区间外复用。', '', 'row448 / DB25397的“「も、もう～」”当前译文仍属于上一句。同一精确DB源只有这一条，不能拿DB25398的译文继续顺移；后续需在上下文直接补译。', '', '完整日文、当前译文、库序和未批准的重新对应建议见db_shift_evidence.jsonl；完整相邻剧情见db_shift_context.jsonl，原始DB25356–25399见db_shift_source_order.json。', '', '| 源row | DB条目 | 当前译文语义对应的前一DB源 | 候选目标取自DB |', '|---:|---:|---:|---:|']
    for row in shift_evidence:
        donor = row['possible_realign_target_database_id']
        text.append(f"| {row['row']} | {row['matching_database_id']} | {row['target_corresponds_to_database_source_id']} | {(donor if donor is not None else '须补译')} |")
    text += ['', '## 多语言字段', '', 'Text与Japanese全部35,268条相等。English非空19,339条，其中19,312条等于Text；其余27条均为字面量“Input”。Simplified characters均为空。', '', _ptp_config.value('text_data_99448f61ba'), '', '| PID | 书名 | row | 日文全文（原显式换行显示为`\\n`） | English |', '|---:|---|---:|---|---|']
    for row in differences:
        source = row['source'].replace('|', '\\|').replace('\n', '\\n')
        text.append(f"| {row['pid']} | {row['book']} | {row['row']} | {source} | Input |")
    text += ['', '## 候选进入正式台账前的门槛', '', '1. 逐条复核上述41条语义对应及恢复锚点；保留通用短句的原DB对应，禁止按脚本行号整体平移。', '2. 确认3条押さえる／抑える近似候选；这些候选尚未自动采纳。', '3. 复核11条姓名宏风险（其中2条属于上述错位）；不能只靠名字出现次数恢复宏。', '4. 查明27条Input的消费者与本作实际多语言读取逻辑，再决定镜像写入。', _ptp_config.value('text_data_98e666b621'), '6. exact、空白归一、默认名归一的匹配率均不等于全文语义质量；当前仍有已知质量阻塞，不能称为可直接构建的最终译文。', '', '本报告仅新增盘点证据并更新intake_report.json，没有改动原游戏、译库或任何成品。', '']
    (HERE / 'quality_review.md').write_text('\n'.join(text), encoding='utf8')
    assert input_hashes == {name: sha(HERE / name) for name in input_files}
    print(json.dumps({'status': 'intake_quality_evidence_saved', 'shifted_database_rows': len(shifted_ids), 'shifted_source_occurrences': len(affected), 'interleaved_common_fields': len(unaffected_common), 'english_differences': len(differences), 'raw_and_candidate_inputs_unchanged': True, 'patch_built': False}, ensure_ascii=False))
if __name__ == '__main__':
    main()
