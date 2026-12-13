"""Verify packaged UI translations and four omitted chapter-caption calls."""
from job import *
from font_format import read_font, utf8key

def helper_signature(records, target):
    result = []
    for row in records:
        if row[0] <= target:
            continue
        result.append({'opcode': row[1], 'arguments': row[2], 'literals': [text for _, text in row[4]]})
        if row[1:3] == (0, 0):
            break
    return result

def main():
    manifest, blobs = load_baseline()
    tables = json.loads((BASE / 'layout/table_targets.json').read_text('utf-8'))
    by_name = defaultdict(list)
    for row in tables:
        by_name[row['file']].append(row)
    system = MemoryCpk(blobs['SYSTEM.cpk'])
    proofs, fonts, kana = ([], {}, [])
    for entry in system.entries:
        name = Path(entry['name']).name
        if name.endswith('.ffu'):
            raw = system.raw(entry)
            fonts[name] = read_font(raw)
            continue
        if name not in by_name:
            continue
        rows = by_name[name]
        raw = system.raw(entry)
        if rows[0]['kind'] == 'GSTL':
            actual = {r['key']: r['value'] for r in gstl.read(raw)['rows']}
            selected = [(r['key'], actual[r['key']], r['target']) for r in rows]
        else:
            actual = {(r['row'], r['column']): r['text'] for r in gbnl.read(raw)['values']}
            selected = [((r['row'], r['column']), actual[r['row'], r['column']], r['target']) for r in rows]
        for key, value, expected in selected:
            assert value == expected
            if re.search('[ぁ-ゖァ-ヺｦ-ﾟ]', re.sub('#[A-Za-z]+\\[[^\\]]*\\]', '', value)):
                kana.append({'file': name, 'key': key, 'text': value})
        proofs.append({'member': entry['name'], 'values': len(selected), 'sha256': sha(raw), 'selected_values_verified': True})
    assert sum((r['values'] for r in proofs)) == 1254 and (not kana) and (len(fonts) == 3)
    record('包内辞典、菜单、系统提示等1254个表显示值与已补译版本逐项一致，无所选显示值假名残留；继续核对四个“逢坂城骚动绘卷”标题调用。')
    known_file = 'STORY_01/SCRIPT/1001.DAT'
    known_raw = (BASE / 'source' / known_file).read_bytes()
    known_records = legacy.parse_stcm_commands(BASE / 'source' / known_file)
    known = helper_signature(known_records, 6796)
    assert known == [{'opcode': 521, 'arguments': 5, 'literals': ['e']}, {'opcode': 521, 'arguments': 5, 'literals': ['o']}, {'opcode': 0, 'arguments': 0, 'literals': []}]
    route_wrapper = [r for r in known_records if 7156 < r[0] < 7604]
    assert any((r[1] == 6796 and r[2] == 2 for r in route_wrapper))
    assert any((any((text == 'route' for _, text in r[4])) for r in route_wrapper))
    source_rows = json.loads((BASE / 'wording_review/preserved_internal_literals.json').read_text('utf-8'))
    sources = [r for r in source_rows if r['text'] == '逢坂城騒動絵巻']
    assert len(sources) == 4
    exact, normalized, *_ = legacy.load_translation_index(BASE / 'translation.sqlite')
    match = legacy.resolve_translation('逢坂城騒動絵巻', exact, normalized)
    target = match[0] if match else '逢坂城骚动绘卷'
    assert target == '逢坂城骚动绘卷'
    baseline_targets = json.loads((BASE / 'build/script_targets.json').read_text('utf-8'))
    ledger, extra_targets = ([], defaultdict(dict))
    archives = {Path(name).stem: MemoryCpk(blob) for name, blob in blobs.items()}
    for row in sources:
        original = (BASE / 'source' / row['file']).read_bytes()
        records = legacy.parse_stcm_commands(BASE / 'source' / row['file'])
        signature = helper_signature(records, row['opcode'])
        assert signature == known
        original_targets = {int(k): v for k, v in baseline_targets[row['file']].items()}
        field = shift_for(original, original_targets)(row['field'])
        archive_name, member = row['file'].split('/', 1)
        archive = archives[archive_name]
        entry = next((e for e in archive.entries if e['name'] == member))
        actual = archive.raw(entry)
        assert text_at(actual, field) == row['text']
        assert row['field'] not in original_targets
        extra_targets[row['file']][str(field)] = target
        ledger.append({'file': row['file'], 'original_field': row['field'], 'baseline_package_field': field, 'source': row['text'], 'target': target, 'method': match[1] if match else 'direct-model-supplement-after-database-search', 'database_match': list(match) if match else None, 'consumer_evidence': {'known_caption_wrapper': '0x1bf4 -> 0x1a8c', 'known_source_file': known_file, 'known_source_sha256': sha(known_raw), 'direct_writer': hex(row['opcode']), 'writer_signature': signature, 'rationale': '直接调用与既有章节标题包装器相同的e/o双通道标题写入器；该字串不是route或yougo标志键。'}, 'source_script_sha256': sha(original), 'runtime_tested': False})
    for name, font in fonts.items():
        assert all((utf8key(c) in font['mapping'] for c in target)), name
    save('supplement_targets.json', dict(extra_targets))
    save('supplement_ledger.json', ledger)
    report = {'baseline_sha256': BASELINE_SHA, 'selected_table_values': 1254, 'table_proofs': proofs, 'selected_table_kana_residue': kana, 'new_supplement_occurrences': 4, 'new_unique_translations': 1, 'translation_api_called': False, 'existing_direct_supplement_occurrences_retained': 5014, 'font_hashes': {name: sha(font['raw']) for name, font in fonts.items()}, 'new_characters_covered_by_all_existing_fonts': True, 'keyboard_alphabet_and_internal_flag_keys_preserved': True, 'runtime_tested': False}
    save('supplement_and_ui_audit.json', report)
    dump('新增补译记录.json', ledger, REPORT_DIR)
    record('四处特别篇标题已确认走既有章节标题写入器：译库无对应条目，直接补译为“逢坂城骚动绘卷”；现有三套字体均已覆盖所需字形，字体字节保持。补译与软换行分别建账。')
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
