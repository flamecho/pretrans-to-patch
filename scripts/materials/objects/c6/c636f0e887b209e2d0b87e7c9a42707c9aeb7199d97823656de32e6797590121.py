import _ptp_source_config_b7539fcd08 as _ptp_config
import sys
sys.path.insert(0, _ptp_config.value('input_f5915cf54d'))
from revision_common import *
from core_text_codec import choices, build_choices, storyflow
import copy, sqlite3, zipfile, unicodedata
TRANSLATIONS = _ptp_config.value('translations_b452a02426')

def norm(s):
    return ''.join((c for c in unicodedata.normalize('NFKC', s) if not c.isspace()))

def main():
    path = WORK / 'original_CHOICE.BIN'
    data = path.read_bytes()
    records = choices(data)
    assert build_choices(records) == data
    intake = json.loads((REPORT / 'source-baseline-intake.json').read_text('utf8'))
    donor = {}
    with zipfile.ZipFile(intake['donor']['path']) as archive:
        db = sqlite3.connect(':memory:')
        db.deserialize(archive.read(next((n for n in archive.namelist() if n.endswith('.sqlite'))), pwd=__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None))
        for jp, zh in db.execute("select source,json_extract(machineTrans,'$.rengong') from artificialtrans"):
            if isinstance(zh, str) and zh:
                donor.setdefault(norm(jp), set()).add(zh)
    changes = []
    new = copy.deepcopy(records)
    for r in new:
        for s in r['strings']:
            jp = s['text']
            target = TRANSLATIONS[jp]
            candidate = donor.get(norm(jp), set())
            if len(candidate) == 1 and norm(next(iter(candidate))) == norm(target):
                target = next(iter(candidate))
                provenance = 'sqlite_confirmed_equal_reviewed_choice'
            else:
                provenance = 'current_model_contextual_choice_translation'
            changes.append({'record_id': r['id'], 'choice_index': s['index'], 'japanese': jp, 'chinese': target, 'database_candidates': sorted(candidate), 'provenance': provenance})
            s['text'] = target
    out = WORK / 'core_text_assets'
    out.mkdir(exist_ok=True)
    encoded = build_choices(new)
    (out / 'CHOICE.BIN').write_bytes(encoded)
    check = choices(encoded)
    for r, orig in zip(check, records, strict=True):
        assert r['header_hex'] == orig['header_hex']
        for s, o in zip(r['strings'], orig['strings'], strict=True):
            s['text'] = o['text']
    assert build_choices(check) == data
    sf = (WORK / 'original_STORYFLOW.BIN').read_bytes()
    patched = bytearray(sf)
    story_edits = []
    for row in storyflow(sf):
        target = _ptp_config.value('text_mapping_d4bbe5673a').get(row['text'])
        if target is None:
            continue
        raw = target.encode('utf8')
        assert len(raw) < 16
        patched[row['offset']:row['offset'] + 16] = raw + b'\x00' * (16 - len(raw))
        story_edits.append({**row, 'chinese': target})
    (out / 'STORYFLOW.BIN').write_bytes(patched)
    (WORK / 'core_choice_required_characters.txt').write_text(''.join(sorted(set(''.join((e['chinese'] for e in changes + story_edits))))) + '\n', encoding='utf8')
    save(REPORT / 'core-text-translation-ledger.json', {'choices': changes, 'choice_groups': len(new), 'choice_strings': len(changes), 'storyflow_labels': story_edits, 'choice_inverse_original_exact': True, 'source_choice_sha256': sha(data), 'translated_choice_sha256': sha(encoded), 'runtime_tested': False, 'note': 'CORE包含39组选项的真实UTF-8字符串；与图片式CHAPTERCHOICE资源不同，旧版不能据图片选项报告排除这批文字。'})
    progress(f'发现并补译CORE中的39组真实文字选项（{len(changes)}个标签）及{len(story_edits)}个流程图标签；已先查询译库、逐项记录补译，分支ID和字段结构保持，文字逆变换可精确重建原表。此前“选项均为图片”结论不适用于这张表。')
    print('choice_groups', len(new), 'choice_strings', len(changes), 'storyflow_labels', len(story_edits))
if __name__ == '__main__':
    main()
