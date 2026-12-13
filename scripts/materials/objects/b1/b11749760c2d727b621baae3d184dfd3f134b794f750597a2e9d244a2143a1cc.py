"""Freeze current wording and enumerate matching/coverage leads without editing it."""
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import zipfile
W = Path(__file__).resolve().parent
S = Path(_ptp_config.value('input_c8fbe68fe0'))
sys.path[:0] = [str(W / 'deps'), str(S / 'cp313-win_amd64'), str(S / 'py3-none-any')]
from fontTools.ttLib import TTFont
PATCH = Path(_ptp_config.value('input_f9368425f5'))
PREFIX = 'atmosphere/contents/0100E68022BA8000/romfs/'
MACROS = re.compile('/[A-Za-z_]+/|<[^<>]*>')

def norm(s):
    for key, value in {'/last_name/': '関口', '/first_name/': 'マユ', '/pet_name/': 'ロビン'}.items():
        s = s.replace(key, value)
    return re.sub('\\s+', '', s)

def chars(s):
    s = MACROS.sub('', s)
    return {c for c in s if c.isprintable() and (not c.isspace())}

def main():
    conn = sqlite3.connect((W / 'db/translation.sqlite').as_uri() + '?mode=ro', uri=True)
    exact, normalized = (defaultdict(list), defaultdict(list))
    targets = []
    for id_, source, data in conn.execute('select id,source,machineTrans from artificialtrans order by id'):
        value = json.loads(data or '{}').get('rengong')
        if isinstance(value, str) and value:
            exact[source].append(id_)
            normalized[norm(source)].append(id_)
            targets.append(value)
    lines = (W / 'extracted_japanese.txt').read_text('utf-8-sig').splitlines()
    candidate_counts = Counter()
    unmatched = []
    for index, line in enumerate(lines, 1):
        if line in exact:
            candidate_counts['exact'] += 1
        elif norm(line) in normalized:
            candidate_counts['whitespace_or_default_name_normalized'] += 1
        else:
            candidate_counts['unmatched'] += 1
            unmatched.append(dict(line=index, source=line))
    baseline = []
    counts = Counter()
    current_chars = set()
    source_chars = set()
    macro_diffs = []
    with zipfile.ZipFile(PATCH) as z:
        paths = sorted((p for p in (W / 'source/romfs/Data/StreamingAssets/snr').glob('*.csv') if not p.stem.endswith('_ENG')))
        for p in paths:
            rel = p.relative_to(W / 'source/romfs').as_posix()
            original = [x.split(',') for x in p.read_text('utf-8-sig').splitlines()]
            current = [x.split(',') for x in z.read(PREFIX + rel).decode('utf-8-sig').splitlines()]
            assert len(original) == len(current), (p.name, 'row count')
            names = True
            name_ids = set()
            name_values = {}
            for row_index, (src, cur) in enumerate(zip(original, current), 1):
                assert len(src) == len(cur), (p.name, row_index, 'shape')
                if len(src) != 2 or (src[0] == '1' and name_ids):
                    names = False
                if names:
                    name_ids.add(src[0])
                    name_values[src[0]] = src[1]
                field = 13 if len(src) == 26 else 1 if len(src) == 4 or (names and len(src) == 2) else None
                if field is None or not src[field]:
                    continue
                text = src[field]
                if len(src) == 26 and (name_values.get(src[12]) == '/goto/' or text == '/blank/'):
                    continue
                kind = 'body_or_title_or_prompt' if len(src) == 26 else 'choice' if len(src) == 4 else 'nameplate'
                old = cur[field]
                row = dict(member=rel, row=row_index, field=field, kind=kind, source=text, target=old, frozen_sha256=hashlib.sha256(old.encode('utf-8')).hexdigest())
                source_controls = [x for x in MACROS.findall(text) if x != '/n/']
                target_controls = [x for x in MACROS.findall(old) if x != '/n/']
                if source_controls != target_controls:
                    macro_diffs.append(dict(member=rel, row=row_index, source=source_controls, target=target_controls))
                baseline.append(row)
                counts[kind] += 1
                current_chars.update(chars(old))
                source_chars.update(chars(text))
        localize = z.read(PREFIX + 'Data/StreamingAssets/localize.csv').decode('utf-8-sig')
        current_chars.update(chars(localize))
    inv = json.loads((W / 'original_font_and_ui_inventory.json').read_text('utf-8'))
    for row in inv['texts']:
        if isinstance(row['text'], str):
            source_chars.update(chars(row['text']))
    database_chars = set().union(*(chars(t) for t in targets))
    sets = {'current_patch_visible_fields': ''.join(sorted(current_chars)), 'database_translation': ''.join(sorted(database_chars)), 'original_visible_fields': ''.join(sorted(source_chars))}
    sets['provisional_union'] = ''.join(sorted(current_chars | database_chars | source_chars))
    dest = W / 'baseline_text.jsonl'
    with dest.open('w', encoding='utf-8', newline='\n') as f:
        for row in baseline:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    (W / 'required_character_sets.json').write_text(json.dumps(sets, ensure_ascii=False, indent=2), 'utf-8')
    (W / 'database_unmatched_candidates.json').write_text(json.dumps(unmatched, ensure_ascii=False, indent=2), 'utf-8')
    report = dict(current_patch=str(PATCH), baseline_fields=len(baseline), field_kinds=dict(counts), baseline_sha256=hashlib.sha256(dest.read_bytes()).hexdigest(), database_rows_with_preferred_translation=len(targets), extracted_lines=len(lines), candidate_matches=dict(candidate_counts), macro_difference_candidates=macro_diffs, required_character_counts={k: len(v) for k, v in sets.items()}, database_provenance=(W / 'db/说明.txt').read_text('utf-8-sig'), note='Matching is candidate discovery only; no translation or patch write. Existing wording frozen per physical field. UI/native supplement and final context review remain.', runtime_tested=False)
    (W / 'baseline_text_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'macro_difference_candidates'}, ensure_ascii=False, indent=2))
    print('MACRO DIFFERENCE CANDIDATES', len(macro_diffs))
if __name__ == '__main__':
    main()
