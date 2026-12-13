"""Collect nameplate translations from the supplied human database."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
from prepare_bws_translation import translation_table
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_e84b8456b2')

def main():
    db = next(Path(_ptp_config.value('input_cb53e3286a')).glob('*BLACK WOLVES SAGA*.zip'))
    exact, normalized = translation_table(db)
    names = json.loads((WORK / 'nameplate_inventory.json').read_text('utf-8'))
    report = {}
    for name in names:
        if '#' in name or '＆' in name or '・' in name:
            continue
        hits = [(jp, next(iter(zh))) for jp, zh in exact.items() if name in jp and len(zh) == 1]
        counts = Counter()
        for jp, zh in hits:
            for span in re.findall('[\\u3400-\\u9fff·]+', zh):
                for n in (2, 3, 4, 5, 6):
                    counts.update((span[i:i + n] for i in range(len(span) - n + 1)))
        best = counts.most_common(10)
        report[name] = {'exact': sorted(exact.get(name, set())), 'matches': len(hits), 'ngrams': best, 'examples': hits[:2]}
        print(name, report[name])
    (WORK / 'name_translation_candidates.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()
