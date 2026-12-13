"""Build the reviewed wording ledger; source assets remain read-only."""
from __future__ import annotations
import _ptp_source_config_dd3699d310 as _ptp_config
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from scan_candidates import db, norm
SOFT = re.compile('\\\\r\\\\n|\\\\n|\\r\\n|\\n')
MACRO = re.compile('<param=[^<>]+>')
TAG = re.compile('<(?!param=)[^<>]+>')
RUBY = re.compile('<ruby=([^<>]+)>(.*?)</ruby>', re.S)
SOURCE_KEYS = ('file', 'pid', 'book', 'sheet', 'row', 'index', 'cmd', 'speaker', 'window', 'page', 'source')
NAME_FIXES = _ptp_config.value('name_fixes_acca52784b')
NEAR = _ptp_config.value('text_mapping_43996a1f68')
DB_FIXES = _ptp_config.value('db_fixes_5eff180276')
SPAN_ROWS = _ptp_config.value('text_data_61f75c58f5')
SPANS = {a: (b, c) for a, b, c in (line.split('|') for line in SPAN_ROWS.strip().splitlines())}

def counts(text):
    return collections.Counter(MACRO.findall(text))

def restore_names(source, target):
    wanted = counts(source)
    for macro, default in (('<param=familyName>', '亚麻乃'), ('<param=name>', '雏')):
        if wanted[macro]:
            assert target.count(default) == wanted[macro], (source, target, macro)
            target = target.replace(default, macro)
    assert counts(target) == wanted, (source, target)
    return target

def annotate(text, span, reading, *, last=False):
    assert span in text, (span, text)
    assert text.count(span) == 1 or last, (span, text)
    at = text.rfind(span) if last else text.index(span)
    return text[:at] + f'<ruby={reading}>{span}</ruby>' + text[at + len(span):]

def restore_rich(row, target):
    source = row['source']
    used = []
    pairs = RUBY.findall(source)
    merged = False
    if ('きさき', '姫崎') in pairs and ('とうご', '藤吾') in pairs:
        target = annotate(target, '姬崎藤吾', 'jīqíténgwú')
        used.append(_ptp_config.value('text_mapping_e2d4cf4d28'))
        merged = True
    for source_reading, base in pairs:
        if merged and base in ('姫崎', '藤吾'):
            continue
        span, reading = SPANS[base]
        target = annotate(target, span, reading, last=base == '汚')
        used.append({'source_reading': source_reading, 'source_span': base, 'target_span': span, 'target_reading': reading})
    if '<em=・>' in source:
        assert target.count('我自己') == 1
        target = target.replace(_ptp_config.value('original_text_6457089682'), _ptp_config.value('replacement_text_28b71ad218'))
    sizes = re.findall('<size=([^<>]+)>', source)
    if sizes:
        assert len(sizes) == 1
        size_source = source.removeprefix('<color="red">').removesuffix('</color>')
        if re.match('^<size=[^<>]+>.*</size>$', size_source, re.S):
            whole_size = sizes[0]
        else:
            whole_size = None
            spans = {(2960, 953): '蠢货！', (2996, 965): '诶诶！？'}
            span = spans[row['pid'], row['row']]
            assert target.count(span) == 1
            target = target.replace(span, f'<size={sizes[0]}>{span}</size>')
    else:
        whole_size = None
    if '<align="center">' in source:
        assert source.count('<align="center">') == source.count('</align>') == 1
        target = '<align="center">' + target + '</align>'
    if whole_size:
        target = '<size=' + whole_size + '>' + target + '</size>'
    if '<color="red">' in source:
        assert re.match('^<color="red"><size=\\+40>.*</size></color>$', source, re.S)
        target = '<color="red">' + target + '</color>'
    assert counts(source) == counts(target)
    assert not SOFT.search(target)
    assert not re.search('[ぁ-ゖァ-ヺ]', target)
    return (target, used)

def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def jsonl(path, rows):
    path.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in rows)), encoding='utf8')

def outer_kind(text):
    text = TAG.sub('', text).strip()
    if text.startswith('「'):
        return 'dialogue'
    if text.startswith(('（', '(')):
        return 'thought'
    return 'prose'

def main():
    raw_path = HERE / 'matching_candidates.jsonl'
    source_hash = hashlib.sha256(raw_path.read_bytes()).hexdigest()
    rows = [json.loads(line) for line in raw_path.read_text(encoding='utf8').splitlines()]
    database, provenance = db()
    by_id = {rid: {'id': rid, 'source': source, 'target': target, 'origin': origin} for rid, source, target, origin in database}
    ledger = []
    manual = []
    rich = []
    glyphs = set()
    methods = collections.Counter()
    applied_db_fixes = collections.Counter()
    applied_name_fixes = set()
    shifted = []
    male_titles = []
    for row in rows:
        key = (row['pid'], row['row'])
        matches = list(row['candidates'])
        method = {'whitespace_style_candidate': 'source_whitespace_style_normalized', 'default_name_candidate': 'source_default_name_normalized'}.get(row['method'], row['method'])
        note = []
        changes = []
        if key in NEAR:
            rid, reason = NEAR[key]
            assert not matches
            matches = [by_id[rid]]
            method = 'context_verified_source_variant'
            note.append(reason)
        assert matches
        targets = {candidate['target'] for candidate in matches}
        assert len(targets) == 1, key
        original_matches = list(matches)
        if row['pid'] == 2928 and 205 <= row['row'] <= 448:
            rid = matches[0]['id']
            if 25357 <= rid <= 25397:
                shifted.append(key)
                if rid == 25397:
                    target = '「真、真是的～」'
                    matches = []
                    method = 'direct_translation_missing_after_database_realignment'
                    note.append('41条连续错位末尾译文遗漏；原文も、もう～按害羞抗议语气直接补译')
                else:
                    matches = [by_id[rid + 1]]
                    target = matches[0]['target']
                    method = 'context_verified_database_realignment'
                    note.append(f'逐条确认DB{rid}目标属于上一条，当前源正确译文由DB{rid + 1}提供；不挪动脚本row')
                changes.append('database_shift')
            else:
                target = next(iter(targets))
                note.append('位于错位区间的通用短句，原DB对齐正确，保留原对应')
        else:
            target = next(iter(targets))
        donor_ids = [candidate['id'] for candidate in matches]
        for rid in donor_ids:
            if rid in DB_FIXES:
                target, reason = DB_FIXES[rid]
                note.append(reason)
                applied_db_fixes[rid] += 1
                changes.append('reviewed_database_wording_or_punctuation')
                break
        target = SOFT.sub('', target)
        for bad, good, source_name in (('千羽小姐', '千羽先生', '千羽'), ('椎叶小姐', '椎叶先生', '椎葉')):
            if bad in target:
                assert source_name in row['source'], (key, source_name, row['source'])
                before = target
                target = target.replace(bad, good)
                male_titles.append({**{k: row[k] for k in SOURCE_KEYS}, 'before': before, 'after': target, 'note': '按本作角色介绍及同一人物上下文确认男性，さん不是小姐'})
                note.append('按人物介绍纠正男性称谓' + bad + '→' + good)
                changes.append('male_character_honorific')
        if key in NAME_FIXES:
            target = NAME_FIXES[key]
            applied_name_fixes.add(key)
            note.append('逐条按源文恢复动态姓名，处理代称/重复/呼唤；不固定默认名')
            changes.append('manual_name_macro_restoration')
        else:
            target = restore_names(row['source'], target)
        assert counts(row['source']) == counts(target), key
        assert not SOFT.search(target), key
        assert not re.search('[ぁ-ゖァ-ヺ]', target), (key, target)
        target_flat = TAG.sub('', target)
        assert '雏' not in target_flat
        assert '亚麻乃' not in target_flat
        formatted, mapped_spans = restore_rich(row, target)
        assert TAG.sub('', formatted) == target_flat, (key, formatted, target_flat)
        glyphs.update(MACRO.sub('', TAG.sub('', formatted)))
        glyphs.update(''.join((a for a, _ in RUBY.findall(formatted))))
        record = {k: row[k] for k in SOURCE_KEYS}
        record.update({'target': formatted, 'target_flat': target_flat, 'status': 'wording_final_pending_native_layout', 'method': method, 'provenance': {'type': 'current_model_direct_translation' if not matches else 'supplied_sqlite_rengong', 'database': provenance['path'], 'database_sqlite_sha256': provenance['sqlite_sha256'], 'field': 'artificialtrans.machineTrans.rengong' if matches else None, 'target_review_changes': changes, 'dynamic_name_restoration': 'source_exact_case_and_count' if counts(row['source']) else None, 'human_provenance_verified': False}, 'db_ids': donor_ids, 'db_sources': [candidate['source'] for candidate in matches], 'db_targets': [candidate['target'] for candidate in matches], 'original_match_db_ids': [candidate['id'] for candidate in original_matches], 'note': '；'.join(note)})
        ledger.append(record)
        methods[method] += 1
        if note:
            manual.append(record)
        if TAG.search(row['source']):
            source_tags = re.findall('<[^<>]+>', MACRO.sub('', row['source']))
            target_tags = re.findall('<[^<>]+>', MACRO.sub('', formatted))
            source_controls = collections.Counter((t for t in source_tags if not t.startswith('<ruby=') and t != '</ruby>'))
            target_controls = collections.Counter((t for t in target_tags if not t.startswith('<ruby=') and t != '</ruby>'))
            assert source_controls == target_controls, (key, source_controls, target_controls)
            rich.append({**{k: row[k] for k in SOURCE_KEYS}, 'target': formatted, 'target_flat': target_flat, 'source_ruby': RUBY.findall(row['source']), 'target_ruby': RUBY.findall(formatted), 'mapped_spans': mapped_spans, 'source_controls': source_controls, 'target_controls': target_controls, 'note': '对应中文语义逐项保留原富文本效果；人名注中文拼音，英文术语加中文释义'})
    assert len(ledger) == 35268
    assert len(shifted) == 41
    assert applied_name_fixes == set(NAME_FIXES)
    assert set(applied_db_fixes) == set(DB_FIXES), set(DB_FIXES) - set(applied_db_fixes)
    assert len(rich) == 64
    original_selector_keys = [(r['file'], r['pid'], r['sheet'], r['row']) for r in rows]
    assert len(set(original_selector_keys)) == len(rows)
    assert original_selector_keys == [(r['file'], r['pid'], r['sheet'], r['row']) for r in ledger]
    for original, final in zip(rows, ledger):
        assert all((original[key] == final[key] for key in SOURCE_KEYS))
    final_by_key = {(r['pid'], r['row']): r for r in ledger}
    proper_flags = [json.loads(line) for line in (HERE / 'proper_name_candidates.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(proper_flags) == 57
    proper_review = []
    for flag in proper_flags:
        final = final_by_key[flag['pid'], flag['row']]
        if final['target_flat'] != SOFT.sub('', flag['target']):
            disposition = 'resolved_by_recorded_final_wording'
        elif flag['missing_names'] == [['円', '圆']] and ('円札' in flag['source'] or re.search('[０-９]円', flag['source']) or '円陣' in flag['source']):
            disposition = 'false_positive_currency_or_circle_not_person'
        elif flag['missing_names'] == [['藤吾', '藤吾']] and '姬崎' in final['target_flat']:
            disposition = 'same_character_surname_instead_of_given_name'
        else:
            disposition = 'context_reviewed_same_referent_using_chinese_pronoun_or_omission'
        proper_review.append({**flag, 'final_target': final['target'], 'disposition': disposition})
    adjacent_duplicates = [{'first_id': first[0], 'second_id': second[0], 'first_source': first[1], 'second_source': second[1], 'target': first[2], 'disposition': 'known_shift_boundary_resolved_per_selector'} for first, second in zip(database, database[1:]) if first[2] == second[2] and first[1] != second[1] and (len(first[2]) >= 9)]
    assert [(x['first_id'], x['second_id']) for x in adjacent_duplicates] == [(25356, 25357)]
    length_flags = []
    fixed_name_flags = []
    for original in rows:
        if not original['candidates']:
            continue
        before = original['candidates'][0]['target']
        source_visible = norm(TAG.sub('', original['source']))
        target_visible = norm(before)
        final = final_by_key[original['pid'], original['row']]
        if len(source_visible) >= 25 and len(target_visible) < len(source_visible) * 0.23 or (len(source_visible) >= 8 and len(target_visible) > len(source_visible) * 3):
            length_flags.append({'pid': original['pid'], 'row': original['row'], 'source': original['source'], 'before': before, 'after': final['target'], 'disposition': 'known_shift_source_target_alignment_corrected'})
        if '雏' in before and '<param=name>' not in original['source']:
            fixed_name_flags.append({'pid': original['pid'], 'row': original['row'], 'source': original['source'], 'before': before, 'after': final['target'], 'disposition': 'fixed_name_removed_or_wrong_person_restored_or_shift_corrected'})
    assert len(length_flags) == 1
    assert len(fixed_name_flags) == 7
    dump(HERE / 'additional_screening_review.json', {'proper_name_flags_reviewed': proper_review, 'adjacent_long_duplicate_targets_reviewed': adjacent_duplicates, 'extreme_length_ratio_flags_reviewed': length_flags, 'unrequested_fixed_heroine_names_reviewed': fixed_name_flags, 'scope_note': 'All fields screened; flagged source/target/context reviewed. This does not claim independent manual proofreading of every unflagged database target.'})
    final_diagnostics = []
    legitimate_outer_quote_ids = {27445, 6010, 9057, 9557, 16422, 17435}
    for row in ledger:
        target = row['target_flat']
        assert not SOFT.search(target)
        assert not re.search('[ぁ-ゖァ-ヺ]', row['target'])
        assert not (target.count('「') != target.count('」') or target.count('『') != target.count('』') or target.count('（') != target.count('）')), row
        if outer_kind(row['source']) != outer_kind(target):
            assert any((rid in legitimate_outer_quote_ids for rid in row['db_ids'])), row
            final_diagnostics.append({'pid': row['pid'], 'row': row['row'], 'source': row['source'], 'target': target, 'disposition': 'reviewed_legitimate_quoted_phrase_in_narration_not_a_dialogue_misalignment'})
    out = HERE / 'story_ledger.jsonl'
    jsonl(out, ledger)
    jsonl(HERE / 'reviewed_adjustments.jsonl', manual)
    jsonl(HERE / 'rich_overrides.jsonl', rich)
    jsonl(HERE / 'male_honorific_reviews.jsonl', male_titles)
    dump(HERE / 'final_structure_review.json', final_diagnostics)
    (HERE / 'glyphs.txt').write_text(''.join(sorted(glyphs)), encoding='utf8')
    ruby_glyphs = set(''.join((reading for row in rich for reading, _ in row['target_ruby'])))
    (HERE / 'ruby_glyphs.txt').write_text(''.join(sorted(ruby_glyphs)), encoding='utf8')
    assert hashlib.sha256(raw_path.read_bytes()).hexdigest() == source_hash
    final_status = {'status': 'all_story_wording_final_native_layout_pending', 'entries': len(ledger), 'source_books': 372, 'method_counts': methods, 'ledger_sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'ledger_bytes': out.stat().st_size, 'candidate_input_sha256': source_hash, 'source_inputs_unchanged': True, 'semantic_realign_rows': len(shifted), 'realignment_terminal_direct_translation': {'pid': 2928, 'sheet': 0, 'row': 448}, 'interleaved_common_rows_reviewed_and_unchanged': [249, 266, 406, 414], 'verified_source_variants': [{'pid': p, 'row': r, 'db_id': v[0]} for (p, r), v in NEAR.items()], 'initial_name_anomalies_resolved': 11, 'manual_name_macro_rows': [{'pid': p, 'row': r} for p, r in sorted(applied_name_fixes)], 'macro_counts': sum((counts(r['target']) for r in ledger), collections.Counter()), 'additional_database_wording_fixes': applied_db_fixes, 'male_honorific_records_corrected': len(male_titles), 'rich_rows': len(rich), 'source_ruby_groups': sum((len(r['source_ruby']) for r in rich)), 'target_ruby_groups': sum((len(r['target_ruby']) for r in rich)), 'ruby_semantic_name_merges': 1, 'glyph_count': len(glyphs), 'glyphs_sha256': hashlib.sha256((HERE / 'glyphs.txt').read_bytes()).hexdigest(), 'ruby_glyph_count': len(ruby_glyphs), 'screening': {'all_fields_scanned_for_residual_kana': True, 'all_fields_scanned_for_unbalanced_quotes_and_parentheses': True, 'all_fields_scanned_for_fixed_heroine_default_name': True, 'all_database_rows_scanned_for_adjacent_long_duplicate_target': True, 'all_fields_scanned_for_extreme_length_ratio': True, 'proper_name_missing_flags_context_reviewed': 57, 'source_outer_quote_kind_flags_context_reviewed': 26, 'remaining_legitimate_outer_quote_differences': len(final_diagnostics), 'unresolved_structural_flags': 0, 'full_manual_line_by_line_proofreading_claimed': False}, 'soft_breaks_inserted': False, 'english_mirror_changes': False, 'runtime_tested': False, 'patch_built_by_this_script': False, 'outputs': ['story_ledger.jsonl', 'reviewed_adjustments.jsonl', 'rich_overrides.jsonl', 'male_honorific_reviews.jsonl', 'final_structure_review.json', 'additional_screening_review.json', 'glyphs.txt', 'ruby_glyphs.txt']}
    dump(HERE / 'story_ledger_status.json', final_status)
    print(json.dumps(final_status, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
