"""Align the true BWS glossary with the supplied BWS human translations."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
from collections import Counter, defaultdict
import json
import re
from prepare_bws_dictionary import canonical
from prepare_bws_translation import translation_table, bws
from bws_glossary import read
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / _ptp_config.value('input_cfb23caf3a')

def main():
    databases = Path(_ptp_config.value('input_4a30e469c6'))
    normalized = defaultdict(dict)
    exact = defaultdict(dict)
    for platform in ('NS', 'PSV'):
        for path in (databases / platform).glob('*BLACK WOLVES SAGA*.zip'):
            a, _ = translation_table(path)
            for source, translations in a.items():
                for target in translations:
                    exact[source].setdefault(target, platform + ' ' + path.name)
                    normalized[canonical(source)].setdefault(target, platform + ' ' + path.name)
            print('DB', platform, len(a))
    output = []
    counts = Counter()
    for name in ('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT'):
        for row in read((OUT / 'nonstcm' / name).read_bytes()):
            fields = {}
            for field in ('term', 'reading', 'definition'):
                source = row[field]
                variants = [source, bws.subst(source)]
                options = {}
                for variant in variants:
                    options = exact.get(variant) or normalized.get(canonical(variant)) or {}
                    if options:
                        break
                good = {k: v for k, v in options.items() if not re.search('[ぁ-ゖァ-ヺー]', k)}
                target = next(iter(good)) if len(good) == 1 else None
                fields[field] = {'source': source, 'translation': target, 'origin': good.get(target) if target else None, 'candidates': good}
                counts[field, 'matched' if target is not None else 'missing'] += 1
            output.append({'file': name, **row, 'fields': fields})
    (OUT / 'glossary_alignment.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    print('COVERAGE', dict(counts))
    for row in output:
        if row['fields']['definition']['translation'] is None:
            print('MISSING', row['file'], row['index'], row['term'], row['definition'])
if __name__ == '__main__':
    main()
