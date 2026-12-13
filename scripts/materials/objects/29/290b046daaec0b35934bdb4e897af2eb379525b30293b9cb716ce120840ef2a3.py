"""Individually authored phrase/pause decisions; no balanced-length objective."""
import _ptp_source_config_2fa65da9ae as _ptp_config
import json
from pathlib import Path
WORK = Path(__file__).resolve().parents[1]
DECISIONS = _ptp_config.value('decisions_93387bfc66')

def main():
    rows = json.loads((WORK / 'reports/late_layout_review.json').read_text(encoding='utf-8'))
    for row in rows:
        key, text = (row['key'], row['text'])
        if key in ('resources.assets:112:24:text:26', 'resources.assets:112:24:text:32'):
            assert set(text) == {'…'} and len(text) % 2 == 0
            DECISIONS[key] = '\n'.join((text[i:i + 24] for i in range(0, len(text), 24)))
        if key == 'resources.assets:112:82:text:7':
            assert text == '『喜』『欢』' * 8
            DECISIONS[key] = '『喜』『欢』' * 4 + '\n' + '『喜』『欢』' * 4
        assert key in DECISIONS, key
        assert DECISIONS[key].replace('\n', '') == text, key
    assert set(DECISIONS) == {r['key'] for r in rows}
    (WORK / 'reports/late_phrase_overrides.json').write_text(json.dumps(DECISIONS, ensure_ascii=False, indent=2), encoding='utf-8')
if __name__ == '__main__':
    main()
