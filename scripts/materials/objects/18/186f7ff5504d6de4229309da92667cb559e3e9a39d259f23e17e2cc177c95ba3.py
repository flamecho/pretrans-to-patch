"""Independent readback of the v1.1.1 ZIP against the delivered v1.1.0.

Reads actual ZIP members, never the release staging folder. No game execution.
"""
import _ptp_source_config_2acd589aad as _ptp_config
from job import *
from verify_release_current import TITLE, BUILD, IPS
from font_format import read_font, utf8key
import zipfile
FONT_HASHES = {'advfont.ffu': '440210cb0d6a5f55224a3ab9cf6dc620dd99c5496909d603600ef5be5162f8ed', 'font_Normal.ffu': '253ab7cd4755c889fb36da3a27c1c90cee240a6fa7d45a83b1570c4c68c5469e', 'sysfont.ffu': 'a0991e4451bc4057c2992d02d413aad2d845aaa5d2697170be4d4fd3d8600cc1'}
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
ATOM = re.compile('#[A-Za-z]+\\[[^\\]]*\\]|.', re.S)
FORBID_START = set('，。！？!?、,；：;:）)]}」』》〉】〗〕”’…‥—―ー～〜')
FORBID_END = set('（([{「『《〈【〖〔“‘')

def read_json(name, root=TASK):
    return json.loads((root / name).read_text('utf-8'))

def relocation(raw, values):
    """Calculate literal-size relocations without invoking the builder."""
    moves = []
    for field, text in sorted(values.items()):
        old_size = struct.unpack_from('<I', raw, field + 12)[0]
        encoded = len(text.encode('utf-8')) + 1
        new_size = (encoded + 3) // 4 * 4
        moves.append((field + 16 + old_size, new_size - old_size))

    def locate(position):
        return position + sum((delta for end, delta in moves if end <= position))
    return locate

def expand(text, stress=False):
    return text.replace('#Name[1]', '某' * 5 if stress else '片桐').replace('#Name[2]', '某' * 5 if stress else '枫')

def shown(text):
    return MACRO.sub('', expand(text)).replace('\t', '')

def line_width(text, font, stress=False):
    position = right = 0.0
    for atom in ATOM.findall(text):
        value = expand(atom, stress)
        if atom.startswith('#') and value == atom:
            value = ''
        for char in value.replace('\t', ''):
            glyph = font['glyphs'][font['mapping'][utf8key(char)]]
            right = max(right, position + glyph['width'] * 35 / glyph['height'])
            position += (glyph['width'] - 10) * 35 / glyph['height']
    return right

def append_message(values):
    message = ''
    for value in values:
        message = message + '#n' + value if message else value
    return message

def cuts(lines):
    offsets = set()
    position = 0
    for line in lines[:-1]:
        position += len(line)
        offsets.add(position)
    return offsets

def main():
    record('开始独立回读v1.1.1最终ZIP：以v1.1.0实际包内资源为基线，核对全部DAT、字体、软换行及补译白名单。')
    baseline_manifest, baseline_blobs = load_baseline()
    inputs = read_json('build_input_hashes.json')
    assert all((sha((TASK / name).read_bytes()) == digest for name, digest in inputs.items()))
    generic = load_file('shinobi_v111_zip_check', Path(_ptp_config.value('input_5a12d173c1')))
    zip_proof = generic.verify(OUT, 'SHA256SUMS.txt', ['atmosphere/'])
    targets = {name: {int(k): v for k, v in values.items()} for name, values in read_json('combined_targets.json').items()}
    layout_targets = {name: {int(k): v for k, v in values.items()} for name, values in read_json('script_targets.json').items()}
    supplements = {name: {int(k): v for k, v in values.items()} for name, values in read_json('supplement_targets.json').items()}
    original_targets = {name: {int(k): v for k, v in values.items()} for name, values in read_json('build/script_targets.json', BASE).items()}
    field_maps = read_json('field_maps.json')
    selected_originals = read_json('selected_members.json', BASE)
    assert all((sha((BASE / row['path']).read_bytes()) == row['sha256'] for row in selected_originals))
    table_rows = read_json('layout/table_targets.json', BASE)
    tables = defaultdict(list)
    for row in table_rows:
        tables[row['file']].append(row)
    expected_payloads = {PREFIX + n for n in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk')} | {IPS}
    old_scripts, new_scripts, old_to_new = ({}, {}, {})
    source_to_old, fonts, table_proofs, script_proofs, cpk_proofs = ({}, {}, [], [], [])
    changed_files = set()
    with zipfile.ZipFile(BASELINE) as old_zip, zipfile.ZipFile(OUT) as new_zip:
        all_names = set(new_zip.namelist())
        assert all_names == set(old_zip.namelist()) | {'本次修订记录.json'}
        assert {info.filename for info in new_zip.infolist() if info.filename.startswith('atmosphere/') and (not info.is_dir())} == expected_payloads
        assert not any((name.lower().endswith(('.xci', '.nsp', '.nca', '.nso', '.sqlite', '.keys', '.exe', '.bat', '.ps1')) for name in all_names))
        manifest = json.loads(new_zip.read('PATCH_MANIFEST.json'))
        assert manifest['version'] == '1.1.1' and manifest['runtime_tested'] is False
        assert manifest['title_id'] == TITLE and manifest['build_id'] == BUILD
        assert manifest['fonts'] == baseline_manifest['fonts']
        assert manifest['source_identity'] == baseline_manifest['source_identity']
        for key in ('font_index', 'font_size', 'native_spacing', 'native_row_pitch', 'reference_canvas', 'ordinary_frame_height', 'text_origin', 'candidate_content_rect', 'reference_max_rows', 'retail_hard_clip_width_proven', 'custom_name_stress_characters_per_part', 'native_glyph_origin_step'):
            assert manifest['layout'][key] == baseline_manifest['layout'][key]
        assert manifest['layout']['layout_sha256'] == sha((TASK / 'planned_pages.jsonl').read_bytes())
        assert {row['path'] for row in manifest['payloads']} == expected_payloads
        assert len(manifest['payloads']) == len(expected_payloads)
        for row in manifest['payloads']:
            data = new_zip.read(row['path'])
            assert len(data) == row['bytes'] and sha(data) == row['sha256']
        copied_docs = []
        allowed_changed_docs = {'使用说明.md', 'PATCH_MANIFEST.json', 'SHA256SUMS.txt'}
        for name in set(old_zip.namelist()) - expected_payloads - allowed_changed_docs:
            assert new_zip.read(name) == old_zip.read(name)
            copied_docs.append(name)
        assert new_zip.read('RUNTIME_FILES.txt').decode('utf-8').splitlines() == sorted(expected_payloads)
        assert new_zip.read(IPS) == old_zip.read(IPS)
        patch = new_zip.read(IPS)
        assert patch[:5] == b'PATCH' and patch[-3:] == b'EOF'
        assert int.from_bytes(patch[5:8], 'big') == 2408408
        patch_length = int.from_bytes(patch[8:10], 'big')
        assert len(patch) == patch_length + 13
        assert patch[10:-3] == ('新建存档数据'.encode() + b'\x00').ljust(patch_length, b'\x00')
        assert new_zip.read(PREFIX + 'SYSTEM.cpk') == baseline_blobs['SYSTEM.cpk']
        for carrier, old_blob in baseline_blobs.items():
            new_blob = new_zip.read(PREFIX + carrier)
            old, new = (MemoryCpk(old_blob), MemoryCpk(new_blob))
            assert old.hdr['CpkMode'] == new.hdr['CpkMode'] == 2
            assert old.hdr['Align'] == new.hdr['Align'] == 2048
            assert [e['name'] for e in old.entries] == [e['name'] for e in new.entries]
            allowed_header = {'ContentSize', 'EtocOffset', 'EnabledPackedSize', 'EnabledDataSize'}
            assert {k: v for k, v in old.hdr.items() if k not in allowed_header} == {k: v for k, v in new.hdr.items() if k not in allowed_header}
            assert old.toc.columns == new.toc.columns and old.itoc.rows == new.itoc.rows
            at, size = (old.hdr['ItocOffset'], old.hdr['ItocSize'])
            assert old_blob[at:at + size] == new_blob[at:at + size]
            assert old_blob[old.hdr['EtocOffset']:] == new_blob[new.hdr['EtocOffset']:]
            changed, untouched = ([], 0)
            for a, b, ta, tb in zip(old.entries, new.entries, old.toc.rows, new.toc.rows, strict=True):
                member = a['name']
                relative = Path(carrier).stem + '/' + member
                assert b['offset'] % 2048 == 0
                assert b['offset'] + b['FileSize'] <= new.hdr['EtocOffset']
                assert {k: v for k, v in ta.items() if k not in ('FileSize', 'ExtractSize', 'FileOffset', 'CRC')} == {k: v for k, v in tb.items() if k not in ('FileSize', 'ExtractSize', 'FileOffset', 'CRC')}
                packed_before = old_blob[a['offset']:a['offset'] + a['FileSize']]
                packed_after = new_blob[b['offset']:b['offset'] + b['FileSize']]
                if relative in targets:
                    assert packed_before != packed_after
                    changed.append(member)
                    changed_files.add(relative)
                else:
                    assert packed_before == packed_after, ('unexpected compressed-member edit', relative)
                    assert a['ExtractSize'] == b['ExtractSize']
                    assert {k: v for k, v in ta.items() if k != 'FileOffset'} == {k: v for k, v in tb.items() if k != 'FileOffset'}
                    untouched += 1
                if member.endswith('.DAT'):
                    before, after = (old.raw(a), new.raw(b))
                    actual, proof = typed.verify(before, after, targets.get(relative, {}))
                    assert actual == targets.get(relative, {})
                    source = (BASE / 'source' / relative).read_bytes()
                    base_actual, _ = typed.verify(source, before, original_targets.get(relative, {}))
                    assert base_actual == original_targets.get(relative, {})
                    old_scripts[relative], new_scripts[relative] = (before, after)
                    old_to_new[relative] = relocation(before, targets.get(relative, {}))
                    source_to_old[relative] = relocation(source, original_targets.get(relative, {}))
                    for source_field, baseline_field in field_maps.get(relative, {}).items():
                        assert source_to_old[relative](int(source_field)) == baseline_field
                    script_proofs.append({'file': relative, **proof, 'baseline_sha256': sha(before), 'packaged_sha256': sha(after), 'original_to_baseline_and_baseline_to_new_inverse_verified': True})
                    if len(script_proofs) % 65 == 0:
                        record(f'最终ZIP已回读{len(script_proofs)}/442个DAT：所选文本与目标一致，其他字节和脚本引用结构保持。')
                elif member.endswith('.ffu'):
                    fonts[Path(member).name] = read_font(new.raw(b))
                    assert sha(fonts[Path(member).name]['raw']) == FONT_HASHES[Path(member).name]
                elif Path(member).name in tables:
                    rows = tables[Path(member).name]
                    raw = new.raw(b)
                    if rows[0]['kind'] == 'GSTL':
                        values = {r['key']: r['value'] for r in gstl.read(raw)['rows']}
                        pairs = [(values[r['key']], r['target']) for r in rows]
                    else:
                        values = {(r['row'], r['column']): r['text'] for r in gbnl.read(raw)['values']}
                        pairs = [(values[r['row'], r['column']], r['target']) for r in rows]
                    assert all((actual == expected for actual, expected in pairs))
                    assert not any((re.search('[ぁ-ゖァ-ヺｦ-ﾟ]', MACRO.sub('', actual)) for actual, _ in pairs))
                    table_proofs.append({'file': relative, 'values': len(pairs), 'sha256': sha(raw)})
            cpk_proofs.append({'file': carrier, 'members': len(new.entries), 'changed': changed, 'untouched_compressed_members': untouched, 'member_order_itoc_tail_unchanged': True, 'baseline_sha256': sha(old_blob), 'packaged_sha256': sha(new_blob)})
            record(f'最终ZIP中{carrier}成员与压缩数据核对完成：改动{len(changed)}项，其他{untouched}项保持原字节。')
        assert changed_files == set(targets)
        assert len(old_scripts) == len(new_scripts) == 442
        assert set(fonts) == set(FONT_HASHES)
        assert sum((row['values'] for row in table_proofs)) == 1254
        note = json.loads(new_zip.read('本次修订记录.json'))
        assert note == manifest['incremental_revision'] == read_json('release_change_note.json')
    stats = Counter()
    maxima = Counter()
    required_chars = set('新建存档数据逢坂城骚动绘卷')
    required_chars.update(expand('#Name[1]#Name[2]'))
    changes = []
    new_boundary_issues, new_short, kana, reviewed_pauses = ([], [], [], [])
    frozen = (BASE / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    old_plan = (BASE / 'layout/pages.jsonl').open(encoding='utf-8')
    final_plan = (TASK / 'planned_pages.jsonl').open(encoding='utf-8')
    for a, b, c in zip(frozen, old_plan, final_plan, strict=True):
        a, b, c = (json.loads(a), json.loads(b), json.loads(c))
        assert (a['file'], a['group_index'], a['kind']) == (b['file'], b['group_index'], b['kind']) == (c['file'], c['group_index'], c['kind'])
        relative = a['file']
        stats['groups'] += 1
        assert len(a['variants']) == len(b['variants']) == len(c['variants'])
        for vi, (av, bv, cv) in enumerate(zip(a['variants'], b['variants'], c['variants'], strict=True)):
            selector = f"{relative}:{a['group_index']}:{vi}"
            actual, baseline_values = ([], [])
            for source in av['source_fields']:
                field = source_to_old[relative](source['field'])
                assert field_maps[relative][str(source['field'])] == field
                baseline_values.append(text_at(old_scripts[relative], field))
                actual.append(text_at(new_scripts[relative], old_to_new[relative](field)))
            assert baseline_values == bv['field_values'] and actual == cv['field_values']
            flat = ''.join((value.replace('#n', '') for value in actual))
            assert flat == av['text'] == ''.join(cv['lines'])
            assert MACRO.findall(flat) == MACRO.findall(av['text'])
            assert len(cv['lines']) <= 3
            offset = 0
            actual_lines = []
            assert len(bv['display_segments']) == len(cv['display_segments'])
            for before_part, part in zip(bv['display_segments'], cv['display_segments'], strict=True):
                count = part['source_field_count']
                assert (part['text'], count) == (before_part['text'], before_part['source_field_count'])
                part_values = actual[offset:offset + count]
                assert part_values == part['field_values']
                assert ''.join((value.replace('#n', '') for value in part_values)) == part['text']
                message = append_message(part_values)
                assert message.split('#n') == part['lines'], (selector, 'native append lines', message, part['lines'])
                actual_lines.extend(part['lines'])
                offset += count
                stats['segments'] += 1
            assert offset == len(actual) and actual_lines == cv['lines']
            required_chars.update(MACRO.sub('', flat).replace('\t', ''))
            if re.search('[ぁ-ゖァ-ヺｦ-ﾟ]', MACRO.sub('', flat)):
                kana.append(selector)
            widths = [max(line_width(line, fonts['advfont.ffu']), line_width(line, fonts['advfont.ffu'], True)) for line in actual_lines]
            assert all((width <= 872.001 for width in widths)), (selector, widths)
            assert all((abs(x - y) < 0.001 for x, y in zip(widths, cv['widths'], strict=True)))
            maxima['line_width'] = max(maxima['line_width'], *widths)
            maxima['rows'] = max(maxima['rows'], len(actual_lines))
            for stress in (False, True):
                expanded_values = [expand(value, stress) for value in actual]
                maxima['field_bytes'] = max(maxima['field_bytes'], *(len(value.encode()) for value in expanded_values))
                maxima['message_bytes'] = max(maxima['message_bytes'], len(append_message(expanded_values).encode()))
            stats['variants'] += 1
            stats['multiline'] += len(actual_lines) > 1
            stats['review_trigger_over15'] += len(shown(flat)) > 15
            old_cuts, new_cuts = (cuts(bv['lines']), cuts(actual_lines))
            stats['new_breaks'] += len(new_cuts - old_cuts)
            stats['removed_breaks'] += len(old_cuts - new_cuts)
            position = 0
            for left, right in zip(actual_lines, actual_lines[1:]):
                position += len(left)
                l, r = (shown(left), shown(right))
                tail = l.rstrip('」』）”’》】')
                tier = 'sentence/comma' if tail.endswith(tuple('，。！？!?、,')) else 'other-punctuation' if tail.endswith(tuple('；：;:')) else 'ellipsis/dash' if tail.endswith(('…', '‥', '—', '―')) else 'phrase'
                stats[tier] += 1
                if position not in old_cuts:
                    if not l or not r or r[0] in FORBID_START or (l[-1] in FORBID_END):
                        new_boundary_issues.append({'selector': selector, 'left': left, 'right': right})
                    assert not (left.endswith('#Name[1]') and right.startswith('#Name[2]'))
                    assert not (l and r and (l[-1] == r[0]) and (l[-1] in '…‥—―ー～〜'))
                    if tier == 'ellipsis/dash':
                        reviewed_pauses.append({'selector': selector, 'left': left, 'right': right})
            if actual_lines != bv['lines']:
                lengths = [len(shown(line).strip('「」『』（）“”‘’ \t\u3000')) for line in actual_lines]
                if min(lengths) < 6 or max(lengths) > min(lengths) * 3.5:
                    new_short.append({'selector': selector, 'lines': actual_lines, 'lengths': lengths})
                changes.append({'selector': selector, 'before': bv['lines'], 'after': actual_lines, 'exact_flattened_text': flat, 'widths': widths})
            if stats['groups'] % 25000 == 0 and vi == len(c['variants']) - 1:
                record(f"最终ZIP显示重建已核对{stats['groups']}组；软换行之外的正文、姓名宏和显示段落边界一致。")
    assert stats['groups'] == 75072 and stats['variants'] == 75538
    if 'counts_source' in manifest['layout']:
        assert manifest['layout']['counts'] == dict(stats)
    assert not kana and (not new_boundary_issues) and (not new_short)
    assert maxima['field_bytes'] <= 319 and maxima['message_bytes'] <= 383
    expected_changes = {r['selector']: r for r in read_json('layout_changes.json')}
    assert len(changes) == len(expected_changes) == 300
    for change in changes:
        assert change == expected_changes[change['selector']]
    summary = read_json('planner_summary.json')
    assert sum(map(len, layout_targets.values())) == summary['changed_fields'] == 612
    assert len(layout_targets) == summary['changed_files'] == 155
    assert len(changed_files) == 158
    assert sum(map(len, targets.values())) == 616
    supplement_readback = []
    for relative, values in supplements.items():
        for field, target in values.items():
            assert text_at(old_scripts[relative], field) == '逢坂城騒動絵巻'
            assert target == '逢坂城骚动绘卷'
            assert text_at(new_scripts[relative], old_to_new[relative](field)) == target
            supplement_readback.append({'file': relative, 'baseline_field': field, 'source': '逢坂城騒動絵巻', 'target': target})
    assert len(supplement_readback) == 4
    for row in table_rows:
        required_chars.update(MACRO.sub('', row['target']).replace('#n', ''))
    required_chars.difference_update('\r\n\t')
    font_proofs = []
    for name, font in fonts.items():
        missing = [char for char in sorted(required_chars) if utf8key(char) not in font['mapping']]
        assert not missing, (name, ''.join(missing))
        font_proofs.append({'file': name, 'sha256': sha(font['raw']), 'unchanged_from_v1_1_0': True, 'actual_used_characters_checked': len(required_chars), 'missing': missing})
    assert all((sha((TASK / name).read_bytes()) == digest for name, digest in inputs.items()))
    assert sha(BASELINE.read_bytes()) == BASELINE_SHA
    report = {'status': 'PASS', 'archive': str(OUT), 'archive_bytes': OUT.stat().st_size, 'archive_sha256': sha(OUT.read_bytes()), 'baseline': str(BASELINE), 'baseline_sha256': BASELINE_SHA, 'zip_layer': zip_proof, 'runtime_payloads': sorted(expected_payloads), 'original_source_assets_hash_checked': len(selected_originals), 'scripts': len(script_proofs), 'counts': dict(stats), 'maximums': dict(maxima), 'layout_changed_variants': len(changes), 'layout_changed_fields': 612, 'layout_changed_files': 155, 'total_changed_fields_including_supplements': 616, 'total_changed_dat_members': len(changed_files), 'new_supplement_occurrences': 4, 'new_unique_translation': 1, 'prior_direct_supplements_retained': 5014, 'supplements': supplement_readback, 'table_values': sum((row['values'] for row in table_proofs)), 'tables': table_proofs, 'fonts': font_proofs, 'cpk': cpk_proofs, 'unchanged_docs_licenses_previews': sorted(copied_docs), 'system_cpk_and_ips_byte_identical': True, 'all_nonselected_compressed_members_identical': True, 'frozen_text_macros_display_segments_and_branch_page_topology_preserved': True, 'new_boundary_issues': new_boundary_issues, 'new_short_rows': new_short, 'new_pauses': reviewed_pauses, 'manifest_contains_final_independent_layout_counts': 'counts_source' in manifest['layout'], 'runtime_tested': False, 'release_status': 'static-test-candidate-awaiting-user-acceptance', 'known_limits': ['872 logical units remains the symmetric-inset candidate reference, not a proven retail clipping edge.', 'Five-character name parts are a stress example, not a proven maximum name-entry length.', 'No game, emulator, hardware, or GPU execution. Loader activation and actual UI appearance await acceptance.', 'Inherited donor identifies DeepSeek-V4.1-Flash unproofread MT; no whole-game manual proofreading claimed.', 'font_Normal active surface binding and three long glossary readings retain the previous runtime-review limits.']}
    save('final_zip_verification.json', report)
    save('final_script_readback.json', script_proofs)
    dump('最终ZIP静态核验.json', report, REPORT_DIR)
    dump('最终脚本回读记录.json', script_proofs, REPORT_DIR)
    record(f'最终ZIP独立静态核验通过：442个DAT、75,538个显示分支、1,254个表显示值；字体与IPS原字节保持，新增4处补译，runtime_tested:false。')
    print(json.dumps({key: report[key] for key in ('status', 'archive', 'archive_bytes', 'archive_sha256', 'counts', 'maximums', 'layout_changed_variants', 'total_changed_dat_members', 'new_supplement_occurrences', 'runtime_tested')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
