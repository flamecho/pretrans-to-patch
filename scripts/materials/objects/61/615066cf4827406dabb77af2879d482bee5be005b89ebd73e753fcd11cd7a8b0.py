"""Independent packaged-byte checks for original-font restoration and wraps."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
MACRO = re.compile('#[A-Za-z]+\\[[^\\]]*\\]')
START_FORBIDDEN = set('，。！？!?、,；：;:）)]}」』》〉】〗〕”’…‥—―ー～〜')
END_FORBIDDEN = set('（([{「『《〈【〖〔“‘')

def relocation(raw, targets):
    ends, totals = ([], [])
    delta = 0
    for field, value in sorted(targets.items()):
        old_size = struct.unpack_from('<I', raw, field + 12)[0]
        new_size = (len(value.encode()) + 1 + 3) // 4 * 4
        delta += new_size - old_size
        ends.append(field + 16 + old_size)
        totals.append(delta)

    def locate(position):
        index = bisect_right(ends, position) - 1
        return position + (totals[index] if index >= 0 else 0)
    return locate

def literal(raw, field):
    kind, words, one, length = struct.unpack_from('<4I', raw, field)
    assert kind == 0 and one == 1 and (words * 4 == length)
    value = raw[field + 16:field + 16 + length]
    stop = value.index(0)
    assert not any(value[stop:])
    return value[:stop].decode('utf-8')

def append(values):
    value = ''
    for part in values:
        value = value + '#n' + part if value else part
    return value

def expanded(text, stress=False):
    return text.replace('#Name[1]', '某' * 5 if stress else '片桐').replace('#Name[2]', '某' * 5 if stress else '枫')

def shown(text):
    return MACRO.sub('', expanded(text)).replace('\t', '')

def width(text, font, stress=False):
    value = MACRO.sub('', expanded(text, stress)).replace('\t', '')
    pen = right = 0.0
    for char in value:
        glyph = font['glyphs'][font['mapping'][utf8key(char)]]
        right = max(right, pen + 35 * glyph['width'] / glyph['height'])
        pen += 35 * (glyph['width'] - 10) / glyph['height']
    return right

def main():
    assert sha(TEXT_SOURCE.read_bytes()) == TEXT_SOURCE_SHA
    assert sha(FONT_SOURCE.read_bytes()) == FONT_SOURCE_SHA
    inputs = json.loads((TASK / 'build_input_hashes.json').read_text('utf-8'))
    assert all((sha((TASK / name).read_bytes()) == digest for name, digest in inputs.items()))
    generic = load_file('shinobi_v113_zip_checks', Path(_ptp_config.value('input_6c5dbcc049')))
    zip_proof = generic.verify(OUT, 'SHA256SUMS.txt', ['atmosphere/'])
    targets = {name: {int(k): v for k, v in values.items()} for name, values in json.loads((TASK / 'script_targets.json').read_text('utf-8')).items()}
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    font_notes = json.loads((TASK / 'font_bake_manifest.json').read_text('utf-8'))
    native = json.loads((TASK / 'native_font_verification.json').read_text('utf-8'))
    required = set(json.loads((TASK / 'required_characters.json').read_text('utf-8')))
    original_fonts = {}
    with zipfile.ZipFile(FONT_SOURCE) as original_zip:
        original_system = MemoryCpk(original_zip.read(next((name for name in original_zip.namelist() if name.endswith('/SYSTEM.cpk')))))
        for entry in original_system.entries:
            if entry['name'].endswith('.ffu'):
                original_fonts[Path(entry['name']).name] = read_font(original_system.raw(entry))
    fonts, before_scripts, after_scripts, locations = ({}, {}, {}, {})
    script_proofs, container_proofs, table_proofs, font_proofs = ([], [], [], [])
    table_rows = json.loads((BASE / 'layout/table_targets.json').read_text('utf-8'))
    tables = defaultdict(list)
    for row in table_rows:
        tables[row['file']].append(row)
    expected_payloads = {PREFIX + name for name in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk')} | {IPS}
    record('开始最终ZIP独立核验：回读最终统一字库，逐字形核对源字体生成记录及已展示样字，并回读全部脚本与显示分支。')
    with zipfile.ZipFile(TEXT_SOURCE) as old_zip, zipfile.ZipFile(OUT) as new_zip:
        manifest = json.loads(new_zip.read('PATCH_MANIFEST.json'))
        assert manifest['version'] == '1.1.3' and manifest['runtime_tested'] is False
        assert manifest['title_id'] == TITLE and manifest['build_id'] == BUILD
        assert manifest['font_source']['archive_sha256'] == FONT_SOURCE_SHA
        assert manifest['font_source']['user_selected_font_archive'] == str(FONT_SOURCE)
        payloads = manifest['payloads']
        assert len(payloads) == 4 and {row['path'] for row in payloads} == expected_payloads
        assert {name for name in new_zip.namelist() if name.startswith('atmosphere/')} == expected_payloads
        assert new_zip.read('RUNTIME_FILES.txt').decode('utf-8').splitlines() == sorted(expected_payloads)
        assert not any((name.lower().endswith(('.xci', '.nsp', '.nca', '.nso', '.sqlite', '.keys', '.exe', '.ps1', '.bat')) for name in new_zip.namelist()))
        for row in payloads:
            raw = new_zip.read(row['path'])
            assert sha(raw) == row['sha256'] and len(raw) == row['bytes']
        for name in old_zip.namelist():
            if name.startswith('ThirdParty/Translation/'):
                assert old_zip.read(name) == new_zip.read(name)
        assert old_zip.read(IPS) == new_zip.read(IPS)
        for carrier in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk'):
            before = old_zip.read(PREFIX + carrier)
            after = new_zip.read(PREFIX + carrier)
            old, new = (MemoryCpk(before), MemoryCpk(after))
            assert old.hdr['CpkMode'] == new.hdr['CpkMode'] == 2
            assert old.hdr['Align'] == new.hdr['Align'] == 2048
            assert [row['name'] for row in old.entries] == [row['name'] for row in new.entries]
            allowed = {'ContentSize', 'EtocOffset', 'EnabledPackedSize', 'EnabledDataSize'}
            assert {k: v for k, v in old.hdr.items() if k not in allowed} == {k: v for k, v in new.hdr.items() if k not in allowed}
            offset, length = (old.hdr['ItocOffset'], old.hdr['ItocSize'])
            assert before[offset:offset + length] == after[offset:offset + length]
            assert before[old.hdr['EtocOffset']:] == after[new.hdr['EtocOffset']:]
            assert old.itoc.rows == new.itoc.rows and old.toc.columns == new.toc.columns
            changed, untouched = ([], 0)
            for a, b, ta, tb in zip(old.entries, new.entries, old.toc.rows, new.toc.rows, strict=True):
                relative = Path(carrier).stem + '/' + a['name']
                name = Path(a['name']).name
                assert b['offset'] % 2048 == 0
                assert b['offset'] + b['FileSize'] <= new.hdr['EtocOffset']
                assert {k: v for k, v in ta.items() if k not in ('FileSize', 'ExtractSize', 'FileOffset', 'CRC')} == {k: v for k, v in tb.items() if k not in ('FileSize', 'ExtractSize', 'FileOffset', 'CRC')}
                old_packed = before[a['offset']:a['offset'] + a['FileSize']]
                new_packed = after[b['offset']:b['offset'] + b['FileSize']]
                selected = relative in targets or (carrier == 'SYSTEM.cpk' and name in original_fonts)
                if selected:
                    assert old_packed != new_packed
                    changed.append(a['name'])
                else:
                    assert old_packed == new_packed, ('unexpected changed resource', relative)
                    assert {k: v for k, v in ta.items() if k != 'FileOffset'} == {k: v for k, v in tb.items() if k != 'FileOffset'}
                    untouched += 1
                if a['name'].endswith('.DAT'):
                    old_raw, new_raw = (old.raw(a), new.raw(b))
                    actual, proof = typed.verify(old_raw, new_raw, targets.get(relative, {}))
                    assert actual == targets.get(relative, {})
                    before_scripts[relative], after_scripts[relative] = (old_raw, new_raw)
                    locations[relative] = relocation(old_raw, targets.get(relative, {}))
                    script_proofs.append({'file': relative, **proof, 'baseline_sha256': sha(old_raw), 'packaged_sha256': sha(new_raw), 'nonselected_bytes_reference_topology_preserved': True})
                    if len(script_proofs) % 80 == 0:
                        record(f'最终ZIP已核对{len(script_proofs)}/442个DAT，补译正文及分支、页界引用结构保持。')
                elif name in original_fonts:
                    fonts[name] = read_font(new.raw(b))
                    font, original = (fonts[name], original_fonts[name])
                    note = next((row for row in font_notes['fonts'] if row['file'] == name))
                    assert sha(font['raw']) == note['output_sha256']
                    assert note['source_outline_sha256'] == FONT_SHA == sha(FONT_PATH.read_bytes())
                    assert font['prefix'] == original['prefix'] and font['footer'] == original['footer']
                    assert font['raw'][:2] == original['raw'][:2]
                    generated = {row['char']: row for row in note['source_records']}
                    changed_indices = {font['mapping'][utf8key(char)] for char in generated}
                    preserved = 0
                    for key, index in original['mapping'].items():
                        assert font['mapping'][key] == index
                        if index not in changed_indices:
                            assert fingerprint(original['glyphs'][index]) == fingerprint(font['glyphs'][index])
                            preserved += 1
                    assert all((utf8key(char) in font['mapping'] for char in required))
                    for char, row in generated.items():
                        bitmap, glyph = decode(font, char)
                        assert fingerprint(glyph) == row['record_sha256']
                        assert list(bitmap.getchannel('A').getbbox()) == row['ink_bounds']
                        assert row['full_quantized_contour_inside_cell']
                    native_note = next((row for row in native['fonts'] if row['file'] == name))
                    assert native_note['sha256'] == sha(font['raw'])
                    assert native_note['native_characters_checked'] == len(required)
                    for char, digest in native_note['sample_records'].items():
                        assert fingerprint(font['glyphs'][font['mapping'][utf8key(char)]]) == digest
                    preview_note = next((row for row in manifest['font_preview_records'] if row['file'] == name))
                    assert preview_note['sample_records'] == native_note['sample_records']
                    assert preview_note['sha256'] == sha(font['raw'])
                    font_proofs.append({'file': name, 'v1_0_0_sha256': sha(original['raw']), 'packaged_sha256': sha(font['raw']), 'uniform_source_raster_records_verified': len(generated), 'source_outline_sha256': FONT_SHA, 'native_lookup_and_final_preview_records_bound_to_package': True, 'original_unused_records_preserved': preserved, 'original_mapping_indices_palette_footer_preserved': True, 'required_characters': len(required), 'shared_baseline': note['settings']['baseline'], 'fit_exceptions': note['fit_exceptions']})
                elif name in tables:
                    raw = new.raw(b)
                    rows = tables[name]
                    if rows[0]['kind'] == 'GSTL':
                        actual = {row['key']: row['value'] for row in gstl.read(raw)['rows']}
                        assert all((actual[row['key']] == row['target'] for row in rows))
                    else:
                        actual = {(row['row'], row['column']): row['text'] for row in gbnl.read(raw)['values']}
                        assert all((actual[row['row'], row['column']] == row['target'] for row in rows))
                    table_proofs.append({'member': a['name'], 'selected_values': len(rows), 'sha256': sha(raw)})
            container_proofs.append({'file': carrier, 'members': len(new.entries), 'changed': changed, 'untouched_compressed_members': untouched, 'member_order_alignment_itoc_and_tail_verified': True})
            record(f'{carrier}最终包检查完成，改动{len(changed)}个批准成员，保留{untouched}个成员的原压缩字节。')
    assert len(script_proofs) == 442 and len(fonts) == 3
    assert sum((row['selected_values'] for row in table_proofs)) == 1254
    assert sum((len(row['changed']) for row in container_proofs)) == len(targets) + 3
    maps = json.loads((TASK / 'source_field_maps.json').read_text('utf-8'))
    decisions = {row['selector']: row for row in json.loads((TASK / 'context_decisions.json').read_text('utf-8'))}
    changes = {row['selector']: row for row in json.loads((TASK / 'layout_changes.json').read_text('utf-8'))}
    counters, maximums = (Counter(), Counter())
    shorts, pauses = ([], [])
    required_actual = set('新建存档数据逢坂城骚动绘卷')
    frozen = (BASE / 'wording_review/frozen_pages.jsonl').open(encoding='utf-8')
    old_plan = (WRAP / 'planned_pages.jsonl').open(encoding='utf-8')
    new_plan = (TASK / 'planned_pages.jsonl').open(encoding='utf-8')
    for a, b, c in zip(frozen, old_plan, new_plan, strict=True):
        a, b, c = (json.loads(a), json.loads(b), json.loads(c))
        assert (a['file'], a['group_index']) == (b['file'], b['group_index']) == (c['file'], c['group_index'])
        relative = a['file']
        for vi, (av, bv, cv) in enumerate(zip(a['variants'], b['variants'], c['variants'], strict=True)):
            selector = f"{relative}:{a['group_index']}:{vi}"
            before_values, after_values = ([], [])
            for row in av['source_fields']:
                field = maps[relative][str(row['field'])]
                before_values.append(literal(before_scripts[relative], field))
                after_values.append(literal(after_scripts[relative], locations[relative](field)))
            assert before_values == bv['field_values'] and after_values == cv['field_values']
            flat = ''.join((value.replace('#n', '') for value in after_values))
            assert flat == av['text'] == ''.join(cv['lines'])
            assert MACRO.findall(flat) == MACRO.findall(av['text'])
            assert not re.search('[ぁ-ゖァ-ヺｦ-ﾟ]', MACRO.sub('', flat))
            required_actual.update(MACRO.sub('', flat))
            position, native_lines = (0, [])
            assert len(bv['display_segments']) == len(cv['display_segments'])
            for old_part, new_part in zip(bv['display_segments'], cv['display_segments'], strict=True):
                count = new_part['source_field_count']
                assert (old_part['text'], old_part['source_field_count']) == (new_part['text'], count)
                values = after_values[position:position + count]
                assert values == new_part['field_values']
                assert append(values).split('#n') == new_part['lines']
                assert ''.join((value.replace('#n', '') for value in values)) == new_part['text']
                native_lines.extend(new_part['lines'])
                position += count
                counters['segments'] += 1
            assert position == len(after_values) and native_lines == cv['lines']
            assert len(native_lines) <= 3
            actual_widths = [max(width(line, fonts['advfont.ffu']), width(line, fonts['advfont.ffu'], True)) for line in native_lines]
            assert all((value <= 872.001 for value in actual_widths))
            assert all((abs(x - y) < 0.001 for x, y in zip(actual_widths, cv['widths'], strict=True)))
            maximums['width'] = max(maximums['width'], *actual_widths)
            maximums['rows'] = max(maximums['rows'], len(native_lines))
            for stress in (False, True):
                values = [expanded(value, stress) for value in after_values]
                maximums['field_bytes'] = max(maximums['field_bytes'], *(len(value.encode()) for value in values))
                maximums['message_bytes'] = max(maximums['message_bytes'], len(append(values).encode()))
            if native_lines != bv['lines']:
                assert selector in changes
                assert changes[selector] == {'selector': selector, 'exact_flattened_text': flat, 'before': bv['lines'], 'after': native_lines, 'widths': actual_widths}
                lengths = [len(shown(line).strip('「」『』（）“”‘’ \t\u3000')) for line in native_lines]
                if min(lengths) < 6 or max(lengths) > min(lengths) * 3.5:
                    assert selector == 'STORY_01/SCRIPT/1204.DAT:225:1'
                    shorts.append(selector)
                old_cuts, cut = (set(), 0)
                for line in bv['lines'][:-1]:
                    cut += len(line)
                    old_cuts.add(cut)
                cut = 0
                for left, right in zip(native_lines, native_lines[1:]):
                    cut += len(left)
                    assert shown(right)[0] not in START_FORBIDDEN and shown(left)[-1] not in END_FORBIDDEN
                    assert not (left.endswith('#Name[1]') and right.startswith('#Name[2]'))
                    if cut not in old_cuts and shown(left).rstrip('」』）”’').endswith(('…', '—', '―')):
                        assert selector in decisions
                        pauses.append(selector)
                counters['changed_variants'] += 1
            counters['variants'] += 1
        counters['groups'] += 1
        if counters['groups'] % 25000 == 0:
            record(f"包内显示文本重建完成{counters['groups']}组，最终字宽、冻结正文及动态姓名位置均一致。")
    assert counters['variants'] == 75538 and counters['groups'] == 75072
    assert counters['changed_variants'] == summary['changed_variants'] == len(changes)
    assert maximums['field_bytes'] <= 319 and maximums['message_bytes'] <= 383
    assert dict(maximums) == summary['maximums']
    for row in table_rows:
        required_actual.update(re.sub('#[A-Za-z]+(?:\\[[^\\]]*\\])?', '', row['target']))
    required_actual.difference_update('\r\n\t')
    assert required_actual <= required, ''.join(sorted(required_actual - required))
    recent = json.loads((WRAP / 'supplement_ledger.json').read_text('utf-8'))
    old_targets = {name: {int(k): v for k, v in rows.items()} for name, rows in json.loads((WRAP / 'combined_targets.json').read_text('utf-8')).items()}
    old_stories = {name: MemoryCpk((WRAP / 'baseline_cpks' / name).read_bytes()) for name in ('STORY_01.cpk', 'STORY_02.cpk')}
    for row in recent:
        carrier, member = row['file'].split('/', 1)
        archive = old_stories[carrier + '.cpk']
        raw = archive.raw(next((entry for entry in archive.entries if entry['name'] == member)))
        field = relocation(raw, old_targets[row['file']])(row['baseline_package_field'])
        assert literal(before_scripts[row['file']], field) == row['target'] == '逢坂城骚动绘卷'
        assert literal(after_scripts[row['file']], locations[row['file']](field)) == row['target']
    assert len(recent) == 4
    assert all((sha((TASK / name).read_bytes()) == digest for name, digest in inputs.items()))
    report = {'status': 'PASS', 'archive': str(OUT), 'archive_bytes': OUT.stat().st_size, 'archive_sha256': sha(OUT.read_bytes()), 'user_selected_font_source': str(FONT_SOURCE), 'font_source_sha256': FONT_SOURCE_SHA, 'translated_text_source': str(TEXT_SOURCE), 'translated_text_source_sha256': TEXT_SOURCE_SHA, 'zip': zip_proof, 'runtime_files': sorted(expected_payloads), 'uniform_fonts': font_proofs, 'containers': container_proofs, 'scripts': len(script_proofs), 'counts': dict(counters), 'maximums': dict(maximums), 'changed_script_fields': summary['changed_fields'], 'changed_dat_members': len(targets), 'selected_table_values': 1254, 'tables': table_proofs, 'four_recent_caption_supplements_retained': True, 'all_wording_macros_voice_branch_page_topology_preserved': True, 'short_dynamic_name_exception': shorts, 'reviewed_new_pause_selectors': pauses, 'runtime_tested': False, 'limits': ['872-unit reference remains a candidate. Retail clipping boundary is not proven.', 'Five-character name parts are stress cases, not a proven input maximum.', 'Actual UI binding of font_Normal and long glossary readings require screen acceptance.', 'Game, emulator, OS and GPU execution were not performed.']}
    save('final_zip_verification.json', report)
    save('final_script_readback.json', script_proofs)
    dump('最终ZIP静态核验.json', report, REPORT_DIR)
    dump('最终脚本回读记录.json', script_proofs, REPORT_DIR)
    record('v1.1.3最终ZIP独立静态核验通过：三套所需非空白字形全部来自同一中文源字体，样字与最终包一致，442个DAT与75,538个显示分支全部回读通过。')
    print(json.dumps({k: report[k] for k in ('status', 'archive', 'archive_bytes', 'archive_sha256', 'counts', 'maximums', 'changed_script_fields', 'changed_dat_members', 'runtime_tested')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
