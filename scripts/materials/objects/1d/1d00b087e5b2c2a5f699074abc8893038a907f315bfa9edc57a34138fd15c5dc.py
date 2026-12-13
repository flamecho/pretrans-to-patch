from __future__ import annotations
import _ptp_source_config_e929e94767 as _ptp_config
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
AUX = AUDIT / 'aux_translation_proposals.json'
BACKUP = AUDIT / 'aux_translation_proposals_before_dictionary_finalize_20261204.json'
REPORT = AUDIT / 'dictionary_terms_and_readings_20261204.json'
PYPINYIN_DIR = AUDIT / 'local_pypinyin'
sys.path.insert(0, str(PYPINYIN_DIR))
from pypinyin import Style, lazy_pinyin
TERM_OVERRIDES = _ptp_config.value('term_overrides_dfe3018fdd')

def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def pinyin_for(text: str) -> str:
    syllables = lazy_pinyin(text, style=Style.TONE, strict=False)
    result = ''
    for syllable in syllables:
        if not syllable:
            continue
        if all((unicodedata.category(char).startswith('P') or char == '·' for char in syllable)):
            result = result.rstrip() + syllable
        elif result.endswith(('·', '・', '（', '(')):
            result += syllable
        elif syllable in {'）', ')'}:
            result = result.rstrip() + syllable
        else:
            if result and (not result.endswith((' ', '·', '・', '（', '('))):
                result += ' '
            result += syllable
    return result.strip()

def main() -> None:
    if not BACKUP.exists():
        shutil.copy2(AUX, BACKUP)
    document = read_json(AUX)
    items = document['items']
    term_items: dict[int, dict] = {}
    reading_items: dict[int, dict] = {}
    term_overrides = []
    for item in items:
        match = re.search('dic\\.data\\[(\\d+)\\]', item.get('location', ''))
        if not match:
            continue
        index = int(match.group(1))
        if item.get('surface') == 'dictionary_term':
            term_items[index] = item
            replacement = TERM_OVERRIDES.get(item.get('source'))
            if replacement and item.get('target') != replacement[0]:
                before = item.get('target')
                item['target'] = replacement[0]
                item['review_required'] = False
                item['notes'] = '人工复核修订：' + replacement[1]
                term_overrides.append({'location': item['location'], 'source': item['source'], 'before': before, 'after': replacement[0], 'reason': replacement[1]})
        elif item.get('surface') == 'dictionary_reading':
            reading_items[index] = item
    if len(term_items) != 329 or len(reading_items) != 319:
        raise ValueError(f'Expected 329 terms and 319 readings, found {len(term_items)} and {len(reading_items)}')
    readings = []
    for index, reading in sorted(reading_items.items()):
        term = term_items.get(index)
        if not term or not isinstance(term.get('target'), str) or (not term['target']):
            reading['review_required'] = True
            reading['notes'] = '词头缺少最终中文译名，读音暂不能生成。'
            continue
        pinyin = pinyin_for(term['target'])
        reading['target'] = pinyin
        reading['review_required'] = False
        reading['notes'] = '根据最终中文词头在本地生成普通话拼音（带声调）；使用 pypinyin 0.55.0，无翻译 API。'
        readings.append({'index': index, 'location': reading['location'], 'source_term': term['source'], 'target_term': term['target'], 'source_reading': reading['source'], 'target_reading': pinyin})
    document['generated_from'] = 'audit/visible_surface_inventory.json plus local term review'
    document['policy'] = 'No external translation API. Existing database translations are used for matched glossary definitions. Dictionary terms are manually reviewed where listed; Mandarin readings are generated locally from finalized Chinese terms.'
    document['summary']['dictionary_term']['review_required_count'] = sum((bool(item.get('review_required')) for item in term_items.values()))
    document['summary']['dictionary_reading'] = {'records': len(reading_items), 'unique_source_count': len({item['source'] for item in reading_items.values()}), 'proposed_count': len(readings), 'review_required_count': sum((bool(item.get('review_required')) for item in reading_items.values())), 'reading_format': 'tone-marked Hanyu Pinyin separated by spaces', 'generator': 'pypinyin 0.55.0, local only'}
    document['review_notes'] = list(document.get('review_notes', []))
    document['review_notes'].append(f'2026-12-04: manually reviewed and applied {len(term_overrides)} high-confidence term corrections; generated all dictionary readings from their final Chinese terms using local tone-marked Mandarin Pinyin.')
    AUX.write_text(json.dumps(document, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    REPORT.write_text(json.dumps({'title': 'Finalized dictionary terms and Mandarin readings', 'date': '2026-12-04', 'aux_before': str(BACKUP), 'aux_after': str(AUX), 'local_generator': 'pypinyin 0.55.0', 'translation_api_used': False, 'term_overrides': term_overrides, 'reading_count': len(readings), 'unresolved_readings': [item['location'] for item in reading_items.values() if item.get('review_required')], 'reading_format': 'tone-marked Hanyu Pinyin separated by spaces', 'readings': readings}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'term_corrections': len(term_overrides), 'readings_generated': len(readings), 'unresolved_readings': sum((bool(item.get('review_required')) for item in reading_items.values())), 'report': str(REPORT)}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
