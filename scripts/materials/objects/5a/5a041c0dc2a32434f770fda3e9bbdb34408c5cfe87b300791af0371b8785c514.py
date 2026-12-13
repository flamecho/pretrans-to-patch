"""Build visible-native candidates with source refs and conservative DB reuse."""
import _ptp_source_config_06afedc74d as _ptp_config
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import struct
import sys
import unicodedata
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'adapters'), _ptp_config.value('input_4de15096b4')]
from prepare_bws_translation import translation_table, norm

def canonical_title(text):
    return norm(text.strip('【】').replace('@皐月', '皐月'))

def main():
    native = (WORK / 'main.flat').read_bytes()
    xrefs = json.loads((WORK / 'native_references.json').read_text('utf-8'))['references']
    rows = [json.loads(line) for line in (WORK / 'aligned_rows.jsonl').open(encoding='utf-8')]
    titles = defaultdict(list)
    for row in rows:
        if row['op'] == 240:
            titles[row['script'].upper()].append(row)
    exact, normal = translation_table(Path(_ptp_config.value('input_f6d88537c8')))

    def string_at(offset):
        if not 614400 <= offset < 678675:
            return None
        try:
            value = native[offset:native.index(0, offset)].decode('utf-8')
        except (ValueError, UnicodeError):
            return None
        return value if value and all((c.isprintable() or c == '\n' for c in value)) else None
    records = json.loads((WORK / 'native_ui_xrefs.json').read_text('utf-8'))
    known = {r['offset'] for r in records}
    for ref in xrefs:
        if ref['kind'] != 'relr_pointer' or ref['source'] in known:
            continue
        field = ref['field']
        if field < 761864:
            continue
        prev = string_at(struct.unpack_from('<Q', native, field - 8)[0])
        value = string_at(ref['source'])
        if value and re.search('[ぁ-ヿ一-鿿]', value) and prev and prev.upper().endswith('.SCR'):
            records.append({'offset': ref['source'], 'encoding': 'utf-8', 'source': value, 'references': [r for r in xrefs if r['source'] == ref['source']], 'interior_references': []})
            known.add(ref['source'])
    for value in ('YES', 'NO'):
        offset = native.index(value.encode() + b'\x00', 614400)
        records.append({'offset': offset, 'encoding': 'utf-8', 'source': value, 'references': [r for r in xrefs if r['source'] == offset], 'interior_references': []})
    for field in range(794400, 794624, 8):
        offset = struct.unpack_from('<Q', native, field)[0]
        if offset in known:
            continue
        value = string_at(offset)
        assert value is not None
        records.append({'offset': offset, 'encoding': 'utf-8', 'source': value, 'references': [r for r in xrefs if r['source'] == offset], 'interior_references': [], 'bgm_table_field': field})
        known.add(offset)
    counts = Counter()
    for record in records:
        if record['source'].startswith('$D'):
            record['offset'] += 2
            record['source'] = record['source'][2:]
            record['references'] = record.pop('interior_references')
            record['interior_references'] = []
            record['source_extent_correction'] = 'two preceding scalar bytes are not part of the referenced UI string'
        source = record['source']
        if source in ('YES', 'NO'):
            record['classification'] = 'internal_command_key_preserved'
            record['reason'] = '0xbc008 function/name registry; consumed by command lookup at 0x20660, not a visible yes/no caption'
            counts['internal_command_key_preserved'] += 1
            continue
        if source.startswith('texture :'):
            record['classification'] = 'diagnostic_log_excluded'
            counts['diagnostic_log_excluded'] += 1
            continue
        if source.startswith('、。，．・？！'):
            record['classification'] = 'kinsoku_character_set_preserved'
            counts['kinsoku_preserved'] += 1
            continue
        record['classification'] = 'native_display_candidate'
        script_names = []
        for ref in record['references']:
            if ref['kind'] != 'relr_pointer' or ref['field'] < 761864:
                continue
            previous = string_at(struct.unpack_from('<Q', native, ref['field'] - 8)[0])
            if previous and previous.upper().endswith('.SCR'):
                script_names.append(previous.upper().removesuffix('.SCR'))
        if script_names:
            record['classification'] = 'native_replay_title'
            record['script_table_keys'] = script_names
            candidates = [r for script in script_names for r in titles[script] if canonical_title(r['source']) == canonical_title(source)]
            values = {r['translation'].strip('【】') for r in candidates}
            if len(values) == 1:
                record['translation'] = next(iter(values))
                record['provenance'] = 'user_database_aligned_same_script_title'
                record['donor_selectors'] = [{k: r[k] for k in ('script', 'offset', 'id')} for r in candidates]
        if 'translation' not in record:
            for key in [source, '【' + source + '】', '「' + source + '」']:
                given = exact.get(key, set()) or normal.get(norm(key), set())
                if len(given) != 1:
                    continue
                value = next(iter(given))
                if key.startswith('【'):
                    assert value.startswith('【') and value.endswith('】')
                    value = value[1:-1]
                if key.startswith('「'):
                    assert value.startswith('「') and value.endswith('」')
                    value = value[1:-1]
                record['translation'] = value
                record['provenance'] = 'user_database_exact_or_conservative_normalized'
                break
        counts['matched' if 'translation' in record else 'pending'] += 1
    records.sort(key=lambda r: r['offset'])
    (WORK / 'native_translation_ledger.json').write_text(json.dumps(records, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    pending = [r for r in records if 'translation' not in r and (not r['classification'].endswith(('excluded', 'preserved')))]
    (WORK / 'native_pending_translations.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('COUNTS', dict(counts), 'TOTAL', len(records))
    for r in pending:
        print(f"{r['offset']:x}\t{r['source']!r}\t{r['classification']}")
if __name__ == '__main__':
    main()
