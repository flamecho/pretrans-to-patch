"""Match original dictionary strings against existing human translations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import defaultdict, Counter
from pathlib import Path
import json
import re
import unicodedata
from bws_gbnl import read
from prepare_bws_translation import translation_table
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_e5371a153d')
OUT = WORK / 'dictionary_v0.2.1'

def canonical(text):
    return re.sub('\\s+', '', unicodedata.normalize('NFKC', text.replace('#n', '')))

def main():
    OUT.mkdir(exist_ok=True)
    exact = defaultdict(dict)
    normalized = defaultdict(dict)
    databases = Path(_ptp_config.value('input_e26cb1a178'))
    patterns = ['*BLACK WOLVES SAGA*.zip', '*薄桜鬼 真改 風華伝*.zip', '*薄桜鬼 真改 月影ノ抄*.zip', '*薄桜鬼 真改 銀星ノ抄*.zip', '*薄桜鬼 真改 天雲ノ抄*.zip', '*薄桜鬼 真改 万葉ノ抄*.zip', '*薄桜鬼 真改 黎明録*.zip']
    for pattern in patterns:
        for path in databases.glob(pattern):
            a, _ = translation_table(path)
            for source, translations in a.items():
                for translation in translations:
                    exact[source].setdefault(translation, path.name)
                    normalized[canonical(source)].setdefault(translation, path.name)
            print('DB', path.name, len(a), flush=True)
    source = read((WORK / 'display_source/DATA.cpk/DATABASE/dbDictionary.gbin').read_bytes())
    rows = defaultdict(dict)
    for item in source['values']:
        rows[item['row']][item['column']] = item['text']
    result = []
    totals = Counter()
    for index, values in rows.items():
        translated = {}
        for column in (16, 24, 32):
            jp = values[column]
            candidates = exact.get(jp) or normalized.get(canonical(jp)) or {}
            usable = {k: v for k, v in candidates.items() if not re.search('[ぁ-ゖァ-ヺー]', k)}
            translation = next(iter(usable)) if len(usable) == 1 else None
            translated[column] = {'source': jp, 'translation': translation, 'candidates': usable, 'origin': usable.get(translation) if translation else None}
            totals[column, 'matched' if translation else 'missing'] += 1
        result.append({'index': index, 'fields': translated})
    (OUT / 'alignment.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print('COVERAGE', dict(totals), flush=True)
    for row in result:
        if row['fields'][32]['translation'] is None:
            print('MISSING', row['index'], row['fields'][16]['source'], row['fields'][32]['source'], flush=True)
if __name__ == '__main__':
    main()
