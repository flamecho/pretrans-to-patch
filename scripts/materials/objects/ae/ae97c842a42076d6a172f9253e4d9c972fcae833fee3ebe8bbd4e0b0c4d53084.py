"""Inventory GHP display fields omitted by the original story-only extraction."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
from prepare_ghp_translation import ghp
from ghp_repair_probe import literals, raw_commands
from prepare_bws_translation import translation_table, norm
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_1b695448b4')
OUT = WORK / 'repair_v0.2.0'

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    original = set()
    for line in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8'):
        row = json.loads(line)
        for field, *_ in row['records']:
            original.add((row['archive'] + '/' + row['file'], field))
    inputs = {}
    for path in (WORK / 'scripts').rglob('*.DAT'):
        key = path.relative_to(WORK / 'scripts').as_posix()
        if '/init/' not in key:
            blob = path.read_bytes()
            inputs[key] = (blob, ghp.scan_nodes(blob))
    kinds = ghp.classify_global([nodes for blob, nodes in inputs.values()])
    exact, normalized = translation_table(next(Path(_ptp_config.value('input_0d9ae17302')).glob('*Glass Heart Princess*.zip')))
    rows = []
    names = Counter()
    for key, (blob, nodes) in inputs.items():
        for start, span, k, ref, text in nodes:
            role = kinds[k, ref]
            if role not in ('NAME', 'TEXT', 'CHOICE'):
                continue
            field = start + (36 if k == 3 else 32 + 12 * k) - 16
            if (key, field) in original:
                continue
            if role == 'NAME':
                names[text] += 1
            else:
                candidates = exact.get(ghp.transform(text), set()) or normalized.get(norm(ghp.transform(text)), set())
                target = next(iter(candidates)) if len(candidates) == 1 else None
                rows.append(dict(file=key, field=field, source=text, role=role, translation=target))
    (OUT / 'ui_inventory.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (OUT / 'name_inventory.json').write_text(json.dumps(names, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('NAMES', len(names), sum(names.values()))
    print(json.dumps(names, ensure_ascii=False, indent=2))
    print('UI', len(rows), Counter((r['role'] for r in rows)))
    distinct = {}
    for row in rows:
        distinct.setdefault(row['source'], row)
    for text, row in distinct.items():
        print(row['file'], hex(row['field']), row['role'], repr(text), '->', repr(row['translation']))
if __name__ == '__main__':
    main()
