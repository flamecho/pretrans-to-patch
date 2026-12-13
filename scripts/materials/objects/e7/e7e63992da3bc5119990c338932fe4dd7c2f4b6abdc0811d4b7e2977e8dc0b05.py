from __future__ import annotations
import _ptp_source_config_1756fec972 as _ptp_config
import collections
import hashlib
import json
import re
import sqlite3
from pathlib import Path
WORK = Path(__file__).resolve().parent
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
TEXT = Path(f"{_ptp_config.value('input_6f1afb86cc')}{GAME}.txt")
MAP = Path(f"{_ptp_config.value('input_27da5b650a')}{GAME}_来源映射.json")
DB = Path(f"{_ptp_config.value('input_5282028371')}{GAME}.sqlite")
OUT = WORK / 'translation_draft.jsonl'
REPORT = WORK / 'translation_match_report.json'
RUBY = re.compile('#([^#]*?)#\\[([^\\]]*)\\]')
DICT_MARK = re.compile('\\$([^$]*)\\$')
SOFT = re.compile('\\\\\u3000?')
NATIVE_KINDS = {'dialogue', 'choice', 'choice_prompt', 'novel_segment', 'dictionary'}
OVERRIDES = _ptp_config.value('overrides_93deb981ff')

def projected_source_body(record: dict) -> str:
    text = SOFT.sub('', record.get('source_text', ''))
    text = RUBY.sub('\\1', text)
    text = DICT_MARK.sub('\\1', text)
    return text.replace('&', 'サラ')

def project_dialogue(record: dict, translated: str) -> tuple[str, str | None, list[str]]:
    source_speaker = record.get('display_speaker') or record.get('speaker') or ''
    q = translated.find('「')
    if source_speaker:
        if q < 0:
            return (translated, None, ['translated-dialogue-has-no-source-quote-boundary'])
        translated_speaker = translated[:q]
        body = translated[q:]
    else:
        translated_speaker = None
        body = translated
    original_body = projected_source_body(record)
    original_had_quotes = original_body.startswith('「') and original_body.endswith('」')
    if not original_had_quotes and body.startswith('「') and body.endswith('」'):
        body = body[1:-1]
    macros = []
    if '&' in record.get('source_text', ''):
        count = record['source_text'].count('&')
        for _ in range(count):
            if body.count('&') >= count:
                break
            if '莎拉' not in body:
                macros.append('dynamic-name-occurrence-not-found-in-translation')
                break
            body = body.replace('莎拉', '&', 1)
    if record.get('speaker') == '&':
        translated_speaker = '&'
    return (body, translated_speaker, macros)

def normalized(s: str) -> str:
    return re.sub('\\s+', '', s)

def main() -> None:
    lines = TEXT.read_text(encoding='utf-8-sig').splitlines()
    mapping = json.loads(MAP.read_text(encoding='utf-8'))
    con = sqlite3.connect(f'file:{DB.as_posix()}?mode=ro', uri=True)
    db = {}
    for row_id, source, machine in con.execute('SELECT id,source,machineTrans FROM artificialtrans'):
        translation = json.loads(machine).get('rengong', '')
        db[source] = {'id': row_id, 'source': source, 'translation': translation}
    con.close()
    norm_index: dict[str, list[dict]] = collections.defaultdict(list)
    for item in db.values():
        norm_index[normalized(item['source'])].append(item)
    counts = collections.Counter()
    kinds = collections.Counter()
    unresolved = []
    markup_counts = collections.Counter()
    macro_counts = collections.Counter()
    out_rows = []
    for record in mapping['records']:
        kind = record.get('kind')
        counts['reading_records'] += 1
        if kind == 'novel_page_merged':
            counts['derived_merged_pages_skipped'] += 1
            continue
        if kind not in NATIVE_KINDS:
            counts['non_native_unknown_kind'] += 1
            continue
        text = lines[record['output_line'] - 1]
        source = db.get(text)
        method = 'exact'
        if source is None:
            candidates = norm_index.get(normalized(text), [])
            if len(candidates) == 1:
                source = candidates[0]
                method = 'normalized-whitespace'
            elif len(candidates) > 1:
                unresolved.append({'line': record['output_line'], 'kind': kind, 'reason': 'ambiguous-normalized-match', 'candidates': [x['id'] for x in candidates]})
                continue
            else:
                unresolved.append({'line': record['output_line'], 'kind': kind, 'reason': 'no-database-match'})
                continue
        source_selector = (record.get('script'), record.get('source_line'), record.get('command'))
        override = OVERRIDES.get(source_selector)
        translation = override['translation'] if override else source['translation']
        row = {'kind': kind, 'match_method': method, 'database_id': source['id'], 'database_source': source['source'], 'reading_source': text, 'database_translation': source['translation'], 'reviewed_override': override, 'record_selector': {'script': record.get('script'), 'source_line': record.get('source_line'), 'command': record.get('command'), 'csv_row': record.get('csv_row'), 'choice_id': record.get('choice_id'), 'choice_index': record.get('choice_index'), 'setting': record.get('setting'), 'field': record.get('field'), 'output_line': record.get('output_line')}, 'source_speaker': record.get('speaker'), 'source_display_speaker': record.get('display_speaker'), 'source_text': record.get('source_text'), 'source_literal': record.get('source_literal')}
        if kind in {'dialogue', 'novel_segment'}:
            body, speaker, issues = project_dialogue(record, translation)
            row['projected_body'] = body
            row['projected_speaker'] = speaker
            row['projection_issues'] = issues
            if issues:
                unresolved.extend(({'line': record['output_line'], 'kind': kind, 'reason': issue} for issue in issues))
        elif kind == 'choice_prompt':
            q = translation.find('「')
            row['projected_prompt_speaker'] = translation[:q] if q >= 0 else None
            row['projected_prompt'] = translation[q:] if q >= 0 else translation
            speaker = record.get('speaker', '')
            if speaker == '&':
                row['projected_prompt_speaker'] = '&'
        elif kind == 'dictionary':
            m = re.match('【([^】]*)】(.*)', translation)
            if m:
                row['projected_glossary_headword'] = m.group(1)
                row['projected_glossary_body'] = m.group(2)
            else:
                row['projection_issues'] = ['translation-glossary-wrapper-missing']
                unresolved.append({'line': record['output_line'], 'kind': kind, 'reason': 'translation-glossary-wrapper-missing'})
        else:
            row['projected_text'] = translation
        raw = record.get('source_literal') or record.get('source_text') or ''
        markup_counts['ruby'] += len(RUBY.findall(raw))
        markup_counts['dictionary_style'] += len(DICT_MARK.findall(raw))
        macro_counts['ampersand'] += raw.count('&')
        macro_counts['percent'] += raw.count('%')
        macro_counts['control_hash'] += raw.count('#')
        counts[method] += 1
        kinds[kind] += 1
        out_rows.append(row)
    with OUT.open('w', encoding='utf-8', newline='\n') as stream:
        for row in out_rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(',', ':')) + '\n')
    report = {'schema': 'pretrans-native-translation-draft-v1', 'source_text_sha256': hashlib.sha256(TEXT.read_bytes()).hexdigest(), 'source_mapping_sha256': hashlib.sha256(MAP.read_bytes()).hexdigest(), 'database_sha256': hashlib.sha256(DB.read_bytes()).hexdigest(), 'database_rows': len(db), 'mapped_native_records': len(out_rows), 'counts': dict(counts), 'by_kind': dict(kinds), 'excluded_derived_rows': counts['derived_merged_pages_skipped'], 'unresolved': unresolved, 'unresolved_count': len(unresolved), 'source_markup_inventory': dict(markup_counts), 'dynamic_and_control_inventory': dict(macro_counts), 'reviewed_override_count': len(OVERRIDES), 'supplement_translation_rows_required': sum((1 for row in unresolved if row.get('reason') in {'no-database-match', 'ambiguous-normalized-match'})), 'draft_path': str(OUT), 'quality_note': 'The SQLite `rengong` values are selected as the available donor baseline. No claim of human proofreading is made; linguistic review remains required before final release.'}
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in {'source_text_sha256', 'source_mapping_sha256', 'database_sha256'}}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
