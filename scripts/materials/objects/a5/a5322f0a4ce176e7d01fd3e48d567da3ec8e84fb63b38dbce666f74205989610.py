"""Freeze donor wording against native message IDs without editing game data."""
import _ptp_source_config_2defc25e90 as _ptp_config
from collections import Counter
from pathlib import Path
import json
import re
import sys
WORK = Path(__file__).resolve().parent
REPORT = WORK.parent / '解析报告/GrimmDC_PC_汉化_20261206'
sys.path.insert(0, str(WORK))
from intake_grimmdc import progress, save

def strip_reader_presentation(text, speaker, default_name):
    """Remove only a reader-export nameplate/bracket when evidenced by prefix."""
    if not speaker or not text.startswith(speaker):
        return (text, False)
    tail = text[len(speaker):]
    if tail.startswith(('「', '『', '"', '“', '（', '(')):
        opener = tail[0]
        closer = {'「': '」', '『': '』', '"': '"', '“': '”', '（': '）', '(': ')'}[opener]
        tail = tail[1:]
        if tail.endswith(closer):
            tail = tail[:-1]
        return (tail, True)
    return (text, False)

def main():
    messages = [json.loads(line) for line in (WORK / 'native-message-records.jsonl').read_text('utf8').splitlines()]
    matches = [json.loads(line) for line in (REPORT / 'story-donor-candidates.jsonl').read_text('utf8').splitlines()]
    overrides = {row['donor_id']: row['translation'] for row in json.loads((WORK / 'direct_translation_overrides.json').read_text('utf8'))}
    speaker_audit = json.loads((REPORT / 'speaker-donor-prefix-audit.json').read_text('utf8'))
    speaker_zh = {}
    for row in speaker_audit:
        variants = []
        for prefix, count in row.get('target_prefixes', []):
            if 1 <= len(prefix) <= 8 and (not re.search('[「」『』（）()！？!?，。；：…—\\s]', prefix)) and (not re.search('[ぁ-ヿ]', prefix)):
                variants.append((prefix, count))
        speaker_zh[row['source']] = [name for name, _ in sorted(variants, key=lambda item: (-item[1], -len(item[0])))]
    speaker_zh['\x07\x0c1'] = _ptp_config.value('speaker_zh_1c8d6e01af')
    speaker_zh['？？？'] = ['？？？']
    assert len(messages) == 26086 and len(matches) == 25518
    match_by_index = {row['native_selector']['index']: row for row in matches if row['native_selector']['kind'] == 'message'}
    assert len(match_by_index) == 25317
    result = []
    stats = Counter()
    macro_shortfalls = []
    residual_japanese = []
    for row in messages:
        index = row['index']
        category = row['category']
        match = match_by_index.get(index)
        if category in ('deleted_placeholder', 'unused_placeholder') or not row['decoded_for_review']:
            result.append({'index': index, 'category': category, 'source_raw': row['raw'], 'translation': None, 'provenance': 'non-story placeholder/empty; retained'})
            stats[category] += 1
            continue
        if category != 'story':
            result.append({'index': index, 'category': category, 'source_raw': row['raw'], 'translation': None, 'provenance': 'auxiliary surface translated separately'})
            stats['auxiliary_deferred'] += 1
            continue
        if not match or not match['candidates']:
            raise AssertionError(('missing story candidate', index))
        candidate_translations = {candidate['translation'] for candidate in match['candidates']}
        corrected_donor_ids = [candidate['donor_id'] for candidate in match['candidates'] if candidate['donor_id'] in overrides]
        if corrected_donor_ids:
            if len(corrected_donor_ids) != 1:
                raise AssertionError(('multiple direct correction candidates', index, corrected_donor_ids))
            target = overrides[corrected_donor_ids[0]]
            origin = 'direct_context_correction_for_corrupt_donor_entry'
        elif len(candidate_translations) == 1:
            target = next(iter(candidate_translations))
            origin = 'supplied_database_rengong_unproofread_candidate'
        else:
            raise AssertionError(('ambiguous translation', index))
        selector = match['native_selector']
        native_speaker = selector.get('speaker_source')
        donor_source = match['candidates'][0]['source']
        source_has_nameplate = False
        source_speaker_prefix = 'ヘンリエッタ' if native_speaker == '\x07\x0c1' else native_speaker
        if source_speaker_prefix:
            source_has_nameplate = donor_source.startswith(source_speaker_prefix)
        if source_has_nameplate:
            opening = next((position for position, char in enumerate(target[:13]) if char in '「『（('), -1)
            inferred_name = target[:opening] if 0 < opening <= 12 else ''
            if inferred_name and re.search('[，。；：…\\s]', inferred_name):
                inferred_name = ''
            translated_name = inferred_name if inferred_name else next((name for name in speaker_zh.get(native_speaker, []) if target.startswith(name)), '')
            if translated_name:
                target, stripped = strip_reader_presentation(target, translated_name, '亨利艾塔')
                if not stripped:
                    target = target[len(translated_name):]
                    stripped = True
            else:
                stripped = False
            if stripped:
                stats['speaker_prefix_stripped'] += 1
            else:
                stats['speaker_prefix_review'] += 1
        else:
            stripped = False
        if re.search('[ぁ-ヿ]', target):
            residual_japanese.append({'index': index, 'target': target, 'donor_source': donor_source})
        raw_controls = row['controls']
        protagonist_macros = sum((control['subcode'] == 12 and control['literal'] == '\x07\x0c1\x00' for control in raw_controls))
        named_occurrences = target.count('亨利艾塔')
        if named_occurrences < protagonist_macros:
            macro_shortfalls.append({'index': index, 'macros': protagonist_macros, 'translated_name_occurrences': named_occurrences, 'target': target, 'native_raw': row['raw']})
        result.append({'index': index, 'category': 'story', 'native_selector': selector, 'source_raw': row['raw'], 'native_speaker_raw': native_speaker, 'translation_candidate_body': target, 'speaker_prefix_removed': stripped, 'donor_source': donor_source, 'donor_ids': [candidate['donor_id'] for candidate in match['candidates']], 'direct_correction_donor_ids': corrected_donor_ids, 'provenance': origin, 'review_status': 'candidate_not_human_proofread'})
        stats[match['status']] += 1
    out = WORK / 'story-translation-candidates.jsonl'
    out.write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in result)), encoding='utf8')
    save(REPORT / 'story-candidate-freeze-summary.json', {'source_executable_sha256': 'da3d8da3dc602ece81d86826a61b41cdcaa86f33b57fe6a48700f0868a3f6d25', 'full_script_sha256': 'b96088172d0903ba91a4011d3e559adf49e196a12cfc4ef6a99132af7f175a78', 'records': len(result), 'counts': dict(stats), 'direct_corrections': len(overrides), 'residual_japanese_count': len(residual_japanese), 'dynamic_name_macro_shortfall_count': len(macro_shortfalls), 'wording_frozen': False, 'game_resource_modified': False, 'patch_built': False, 'provenance': 'Supplied SQLite rengong field; archive labels translations unproofread machine translations.'})
    save(REPORT / 'story-candidate-residual-japanese.json', residual_japanese)
    save(REPORT / 'story-candidate-dynamic-name-macro-review.json', macro_shortfalls)
    progress(f'已把译库候选按原生消息编号对齐为{len(result)}条，仍保持“未校对候选”状态；姓名前缀、主人公动态名和残留日文另列复核清单，尚未改写游戏资源。')
    print(json.dumps({'records': len(result), 'counts': dict(stats), 'residual_japanese': len(residual_japanese), 'macro_shortfalls': len(macro_shortfalls), 'output': str(out)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
