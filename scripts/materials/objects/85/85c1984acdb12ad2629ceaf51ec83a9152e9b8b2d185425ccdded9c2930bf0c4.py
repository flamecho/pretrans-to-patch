"""Freeze reviewed wording before any soft-wrap edits; stable source selectors."""
import _ptp_source_config_4926b2fba5 as _ptp_config
from pathlib import Path
from collections import Counter
import sys, json, re, hashlib
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK), _ptp_config.value('input_1fc192880c')]
from ghp_menu_labels import menu_label
MACRO = re.compile('#[A-Za-z_0-9]+\\[[^\\]]*\\]')

def plain(t):
    return MACRO.sub('', t).replace('~GH~', '').replace('~GF~', '').replace('#n', '').replace('\\n', '').replace('\r', '').replace('\n', '')

def dump(name, obj):
    (WORK / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def main():
    manual = {int(a): b for a, b in (s.split('\t', 1) for s in (WORK / 'ui_manual.tsv').read_text('utf-8').splitlines())}
    missing = json.loads((WORK / 'gbnl_missing_index.json').read_text('utf-8'))
    assert set(manual) == set(range(len(missing)))
    translations = {jp: manual[i] for i, jp in enumerate(missing)}
    tables = json.loads((WORK / 'gbnl_display_candidates.json').read_text('utf-8'))
    for r in tables:
        if r['translation'] is None:
            r['translation'] = translations[r['text']]
            r['method'] = 'current_model_direct_translation'
        assert '�' not in r['translation'] and '\x00' not in r['translation']
    dump('reviewed_gbnl_translations.json', tables)
    edits = _ptp_config.value('edits_c5eb5097ca')
    overrides = []
    fields = []
    required = set('少女心物語夢愛希望恋')
    counts = Counter()
    with (WORK / 'reviewed_fields.jsonl').open('w', encoding='utf-8') as out:
        for line in (WORK / 'baseline_fields.jsonl').open(encoding='utf-8'):
            r = json.loads(line)
            key = (r['file'], r['command_index'], r['literal_index'])
            t = r['baseline']
            if key in edits:
                t = edits.pop(key)
            elif r['file'] == 'STORY_02/SCRIPT/252.DAT' and r['source_field'] == 351612:
                assert '氛��' in t
                t = t.replace('氛��', '氛围')
            elif '/init/0-init.DAT' in r['file'] and t.startswith('トライアングル\u3000'):
                t = menu_label(t)
            if t != r['baseline']:
                overrides.append({**r, 'translation': t, 'method': 'current_model_direct_translation_or_reviewed_repair'})
            if r['role'] in ('TEXT', 'NAME', 'CHOICE') or t != r['source']:
                r['reviewed'] = t
                out.write(json.dumps(r, ensure_ascii=False) + '\n')
                counts[r['role']] += 1
                required.update((c for c in plain(t) if ord(c) >= 32 and c != '\u200b'))
    assert not edits, edits
    for r in tables:
        required.update((c for c in plain(r['translation']) if ord(c) >= 32))
    for rows in json.loads((WORK / 'baseline_tables.json').read_text('utf-8')).values():
        for r in rows:
            required.update((c for c in plain(r['baseline']) if ord(c) >= 32))
    required = {c for c in required if c not in '\ufeff\u200b\u200c\u200d\u2028'}
    dump('reviewed_script_overrides.json', overrides)
    dump('required_characters.json', sorted(required))
    dump('wording_freeze.json', {'field_counts': dict(counts), 'overrides': len(overrides), 'gbnl_display_fields': len(tables), 'manual_unique': len(missing), 'required_characters': len(required), 'sha256': {name: hashlib.sha256((WORK / name).read_bytes()).hexdigest() for name in ('reviewed_fields.jsonl', 'reviewed_gbnl_translations.json', 'reviewed_script_overrides.json')}, 'runtime_tested': False})
    print('wording frozen', dict(counts), 'overrides', len(overrides), 'UI fields', len(tables), 'characters', len(required), flush=True)
if __name__ == '__main__':
    main()
