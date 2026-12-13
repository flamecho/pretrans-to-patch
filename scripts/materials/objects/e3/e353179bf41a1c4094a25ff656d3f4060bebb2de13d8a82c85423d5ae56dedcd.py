"""Combine reviewed donor matching and direct supplements; freeze wording before layout."""
import _ptp_source_config_b9a5c4ec44 as _ptp_config
from pathlib import Path
import collections
import hashlib
import json
import re
WORK = Path(__file__).resolve().parent
TOKEN = re.compile('@(?:Vs\\d{2}|Y\\d{4}|[LIPSK])')
HARD = re.compile('@(?:Vs\\d{2}|Y\\d{4}|[IPSK])')

def read_tsv(name):
    rows = {}
    for line in (WORK / name).read_text('utf-8').splitlines():
        key, value = line.split('\t', 1)
        assert int(key) not in rows
        rows[int(key)] = value.replace('\\n', '\n')
    return rows

def main():
    candidates = json.loads((WORK / 'donor_candidates.json').read_text('utf-8'))
    parsed = json.loads((WORK / 'yox_parsed.json').read_text('utf-8'))
    refs = collections.defaultdict(list)
    for script in parsed:
        for item in script['string_refs']:
            refs[script['path'], item['value']].append(item)
    sources = json.loads((WORK / 'supplement_sources.json').read_text('utf-8'))
    assert hashlib.sha256((WORK / 'supplement_sources.json').read_bytes()).hexdigest() == '481f3cd6cc2b8e9b5a9bf390fdd79ce97dc3b6410bf36c9ab603e2faca349927'
    supplements = read_tsv('supplement_targets.tsv')
    assert set(supplements) == set(range(len(sources)))
    supplement_lookup = dict(zip(sources, (supplements[i] for i in range(len(sources)))))
    choices = json.loads((WORK / 'choices_review.json').read_text('utf-8'))
    choice_targets = read_tsv('choice_targets.tsv')
    choice_lookup = {}
    for item in choices:
        target = choice_targets.get(item['id'], item['target'])
        assert len(target.split('|')) == len(item['options']), item
        choice_lookup[item['source']] = target.split('|')
    ledger = []
    corrections = []
    for row in candidates['records']:
        key = (row['file'], row['pool_offset'])
        assert key in refs
        assert all((x['text'] == row['raw'] for x in refs[key]))
        is_donor = row['status'] == 'donor_candidate'
        target = row['target'] if is_donor else supplement_lookup[row['source']]
        provenance = {'kind': 'supplied_database_candidate_review' if is_donor else 'direct_model_supplement', 'donor_ids': row.get('donor_ids', []), 'matching': row.get('match')}
        original_target = target
        if '@S' in row['raw']:
            options = choice_lookup[row['source']]
            source_parts = re.split('(@S@Y\\d{4}(?:@L)?|@I@P)', row['raw'])
            visible = [i for i in range(0, len(source_parts), 2) if source_parts[i]]
            assert len(visible) == len(options), row
            for i, option in zip(visible, options):
                source_parts[i] = option
            target = ''.join(source_parts)
            provenance['choice_boundary_review'] = True
        else:
            if row['source'] == '先程から同位置で停止。移動はしていないようです。':
                target = '从刚才起就停在同一位置。没有移动。'
            name_count = row['raw'].count('@Vs01')
            surname_count = row['raw'].count('@Vs00')
            if name_count and is_donor:
                if row['source'] == '……次の曲は、@Vs01に捧げる。聴いてくれ、僕たちの奏でる旋律を。':
                    target = '……下一首歌，献给@Vs01。听吧，我们所奏响的旋律。'
                else:
                    assert target.count('晶') == name_count, row
                    target = target.replace('晶', '@Vs01')
            if surname_count and is_donor:
                assert target.count('麻黄') == surname_count, row
                target = target.replace('麻黄', '@Vs00')
            suffix = re.search('((?:@K)?@I@P)$', row['raw'].replace('@L', ''))
            if suffix:
                target += suffix.group(1)
            assert '|' not in target, row
        assert HARD.findall(target) == HARD.findall(row['raw']), (row, target)
        assert '�' not in target
        visible_text = TOKEN.sub('', target)
        assert visible_text.strip(), row
        if original_target != TOKEN.sub('', target).replace('@L', ''):
            corrections.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'before': original_target, 'after_with_controls': target})
        ledger.append({'file': row['file'], 'pool_offset': row['pool_offset'], 'source_raw': row['raw'], 'target_frozen': target, 'references': [{'command_offset': x['command_offset'], 'opcode': x['opcode'], 'operand_offset': x['value_code_offset'], 'role': x['role']} for x in refs[key]], 'provenance': provenance})
    counts = collections.Counter((r['provenance']['kind'] for r in ledger))
    result = {'status': 'WORDING_PREPARED_LAYOUT_PENDING', 'runtime_tested': False, 'provenance_notice': candidates['database_provenance'], 'license': candidates['license'], 'counts': dict(counts), 'records': ledger}
    out = WORK / 'translation_ledger.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf-8')
    (WORK / 'translation_corrections.json').write_text(json.dumps(corrections, ensure_ascii=False, indent=2), 'utf-8')
    native_sources = json.loads((WORK / 'elf_text_candidates.json').read_text('utf-8'))
    native = []
    for index, target in read_tsv('native_targets.tsv').items():
        source = native_sources[index]
        native.append({'candidate_id': index, **source, 'target': target, 'status': 'direct_translation_consumer_and_slot_audit_pending'})
    elf = (WORK / 'source/EBOOT.ELF').read_bytes()
    names = _ptp_config.value('names_81b2b40f39')
    labels = _ptp_config.value('labels_f24dbdf7eb')
    for start, count in ((1841132, 4), (1842808, 66)):
        for i in range(count):
            offset = start + i * 48
            raw = elf[offset:offset + 40].split(b'\x00', 1)[0]
            source = raw.decode('cp932')
            target = source
            for before, after in {**names, **labels}.items():
                target = target.replace(before, after)
            native.append({'candidate_id': None, 'section': '.data', 'va': offset - 256, 'file_offset': offset, 'byte_length': len(raw), 'slot_capacity': 39, 'encoding': 'cp932', 'text': source, 'target': target, 'table_row': i, 'table_start': start, 'status': 'fixed40_label_followed_by_two_u32_ids_consumer_audit_pending'})
    (WORK / 'native_translation_ledger.json').write_text(json.dumps(native, ensure_ascii=False, indent=2), 'utf-8')
    print('Script wording', len(ledger), dict(counts), 'Native draft', len(native), 'SHA256', hashlib.sha256(out.read_bytes()).hexdigest())
if __name__ == '__main__':
    main()
