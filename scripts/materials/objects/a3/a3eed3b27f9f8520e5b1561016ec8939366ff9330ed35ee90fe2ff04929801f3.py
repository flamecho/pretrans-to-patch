"""Correct two original inline-＠ fields without renumbering prior audit IDs."""
import _ptp_source_config_c2377310ae as _ptp_config
from project import ROOT, save, log
import copy
import json

def main():
    records = [json.loads(line) for line in (ROOT / 'extract/translation_records.jsonl').read_text(encoding='utf-8').splitlines()]
    extra, proof = ([], [])
    for index, row in enumerate(records):
        row['stable_record'] = index
        if row['kind'] != 'body' or not row['source'].startswith('＠%name%'):
            continue
        assert index in (85438, 172211)
        start, end = row['spans'][0]
        assert end - start == len('＠%name%')
        name = {key: copy.deepcopy(value) for key, value in row.items() if key.startswith('asset_')}
        name.update(stable_record=len(records) + len(extra), native_order=index - 0.25, kind='nameplate', source='%name%', spans=[[start + 1, end]], native_nameplate_identity=True)
        extra.append(name)
        row['supplement_source'] = row['source']
        row['source'] = row['source'][len('＠%name%'):]
        row['spans'] = row['spans'][1:]
        row['inline_nameplate_removed_from_body'] = True
        proof.append({'body_record': index, 'new_nameplate_record': name['stable_record'], 'asset_id': row['asset_id'], 'native_evidence': 'ElementParser.Parse: ＠ consumes remainder of physical line even after a tag', 'original_name_marker_and_line_kept': True})
    assert len(proof) == 2
    records.extend(extra)
    (ROOT / 'extract/translation_records_native_fixed.jsonl').write_text(''.join((json.dumps(row, ensure_ascii=False) + '\n' for row in records)), encoding='utf-8')
    save(ROOT / 'extract/inline_nameplate_reader_correction.json', proof)
    log(_ptp_config.value('text_data_d8ba4944d5'))
if __name__ == '__main__':
    main()
