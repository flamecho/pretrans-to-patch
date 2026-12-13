"""New complete patch retaining v1.0.0 font glyphs and completed supplements."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from intake_source import cpk

def main():
    assert sha(FONT_SOURCE.read_bytes()) == FONT_SOURCE_SHA
    assert sha(TEXT_SOURCE.read_bytes()) == TEXT_SOURCE_SHA
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    assert summary['pending'] == 0
    font_note = json.loads((TASK / 'sparse_font_preservation.json').read_text('utf-8'))
    native = json.loads((TASK / 'native_font_readback.json').read_text('utf-8'))
    targets = {name: {int(key): value for key, value in values.items()} for name, values in json.loads((TASK / 'script_targets.json').read_text('utf-8')).items()}
    replacements = defaultdict(dict)
    proofs = []
    for carrier in ('STORY_01.cpk', 'STORY_02.cpk'):
        raw = (TASK / 'text_source_cpks' / carrier).read_bytes()
        source = MemoryCpk(raw)
        for entry in source.entries:
            relative = Path(carrier).stem + '/' + entry['name']
            if relative not in targets:
                continue
            original = source.raw(entry)
            revised, _ = typed.rewrite(original, targets[relative])
            actual, proof = typed.verify(original, revised, targets[relative])
            assert actual == targets[relative] and revised != original
            output = TASK / 'changed_scripts' / relative
            assert not output.exists()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(revised)
            replacements[carrier][entry['name']] = revised
            proofs.append({'file': relative, **proof, 'source_sha256': sha(original), 'new_sha256': sha(revised)})
        record(f'{carrier}原字库度量下的换行脚本已准备，修改{len(replacements[carrier])}项，正文与结构逆变换检查通过。')
    for row in font_note['fonts']:
        raw = (TASK / 'fonts_final' / row['file']).read_bytes()
        assert sha(raw) == row['output_sha256']
        assert next((value for value in native['fonts'] if value['font'] + '.ffu' == row['file']))['sha256'] == sha(raw)
        replacements['SYSTEM.cpk']['WINDOW/FONT/' + row['file']] = raw
    assert len(proofs) == len(targets)
    save('script_rewrite_proofs.json', proofs)
    env = dict(struct=struct, UTF=cpk.UTF, TYPE_SIZE=cpk.TYPE_SIZE, utf_decrypt=cpk.utf_decrypt)
    tree = ast.parse((TOOLS / 'build_bws_patch.py').read_text('utf-8'))
    node = next((node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'patch_utf'))
    exec(compile(ast.Module(body=[node], type_ignores=[]), 'isolated_cpk_utf_patcher', 'exec'), env)
    legacy.repack_mode2.__globals__.update(CPK=cpk.CPK, patch_utf=env['patch_utf'])
    stage = TASK / 'release_stage'
    assert not stage.exists() and (not OUT.exists())
    stage.mkdir()
    with zipfile.ZipFile(TEXT_SOURCE) as source:
        manifest = json.loads(source.read('PATCH_MANIFEST.json'))
        for name in source.namelist():
            if name.startswith('ThirdParty/Translation/') or name == IPS:
                output = stage / name
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(source.read(name))
    resources = []
    for carrier in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk'):
        destination = stage / (PREFIX + carrier)
        destination.parent.mkdir(parents=True, exist_ok=True)
        proof = legacy.repack_mode2(TASK / 'text_source_cpks' / carrier, destination, replacements[carrier])
        resources.append({'file': carrier, **proof})
        record(f'{carrier}重建完成，已保留全部未选成员的原压缩数据。')
    save('resource_rebuild_reports.json', resources)
    license_path = stage / 'ThirdParty/Fonts/v1_0_0_original/OFL.txt'
    license_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(FONT_SOURCE) as source:
        name = next((name for name in source.namelist() if name.endswith('_OFL.txt')))
        license_path.write_bytes(source.read(name))
        if 'LICENSE' in source.namelist():
            output = stage / 'ThirdParty/OriginalPatch/LICENSE'
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(source.read('LICENSE'))
    preview = stage / '预览/原补丁与修正版_三套字库十字对照.png'
    preview.parent.mkdir(exist_ok=True)
    preview.write_bytes((TASK / preview.name).read_bytes())
    source_note = {'user_selected_font_archive': str(FONT_SOURCE), 'archive_sha256': FONT_SOURCE_SHA, **font_note, 'font_display_name_requested': '霞鹜文楷', 'purpose': 'Restore existing v1.0.0 glyphs and add only missing mappings with its matching source raster.'}
    (stage / 'ThirdParty/Fonts/来源与保留记录.json').write_text(json.dumps(source_note, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    payloads = []
    for row in manifest['payloads']:
        path = stage / row['path']
        payloads.append({'path': row['path'], 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())})
    revision = {'version': '1.1.2', 'correction': 'v1.1.1 incorrectly treated v1.1.0 as the original font baseline.', 'user_selected_original_font_archive': str(FONT_SOURCE), 'font_archive_sha256': FONT_SOURCE_SHA, 'translated_text_baseline': str(TEXT_SOURCE), 'translated_text_baseline_sha256': TEXT_SOURCE_SHA, 'font_glyphs_from_user_selected_v1_0_0': True, 'existing_font_glyphs_metrics_palette_preserved': True, 'missing_mapping_additions': {r['file']: r['missing_only_added'] for r in font_note['fonts']}, 'layout_changed_variants_vs_v1_1_1': summary['changed_variants'], 'layout_changed_fields_vs_v1_1_1': summary['changed_fields'], 'layout_changed_dat_members_vs_v1_1_1': summary['changed_files'], 'inherited_supplements_preserved': 5014, 'inherited_recent_caption_supplement_occurrences_preserved': 4, 'all_wording_and_nonlayout_script_structure_preserved_vs_v1_1_1': True, 'original_font_reference_width': 872, 'retail_clip_proven': False, 'native_font_reader_required_characters_per_font': 3227, 'runtime_tested': False}
    manifest.update(version='1.1.2', status='static-test-candidate-awaiting-acceptance', payloads=payloads, fonts=font_note['fonts'], font_source=source_note, incremental_revision=revision, previous_revision=manifest['incremental_revision'])
    manifest['layout'] = {'font_size': 35, 'native_spacing': -10, 'native_row_pitch': 35, 'font_source': 'user-selected v1.0.0 font glyphs', 'width_reference': 872, 'retail_hard_clip_width_proven': False, 'stress_characters_per_name_part': 5, 'layout_sha256': sha((TASK / 'planned_pages.jsonl').read_bytes()), 'counts': summary['counts'], 'maximums': summary['maximums'], 'changed_variants_vs_v1_1_1': summary['changed_variants'], 'context_review': json.loads((TASK / 'context_decisions.json').read_text('utf-8')), 'short_name_exception': summary['short_name_exception'], 'reviewed_new_pauses': summary['new_pauses_for_review'], 'runtime_tested': False}
    manifest['license_notices'] = sorted((path.relative_to(stage).as_posix() for path in (stage / 'ThirdParty').rglob('*') if path.is_file() and path.name in ('LICENSE', 'OFL.txt')))
    manifest['wording_counts_scope'] = 'Inherited v1.1.0 classifications plus four caption supplements preserved from v1.1.1.'
    readme = f"# 忍び、恋うつつ 简体中文补译与软换行修订 v1.1.2\n\n本版恢复用户指定的 v1.0.0 原补丁字库，原补丁文件名为 `{FONT_SOURCE.name}{_ptp_config.value('text_data_f3c1afc4f1')}{summary['changed_variants']}{_ptp_config.value('text_data_b9138bd29c')}{TITLE}`，完整 Build ID 为 `{BUILD}{_ptp_config.value('text_data_34ed3ec0a3')}"
    (stage / '使用说明.md').write_text(readme, encoding='utf-8')
    (stage / 'PATCH_MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (stage / '本次修订记录.json').write_text(json.dumps(revision, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (stage / 'RUNTIME_FILES.txt').write_text('\n'.join(sorted((r['path'] for r in payloads))) + '\n', encoding='utf-8')
    (stage / 'SHA256SUMS.txt').write_text(''.join((r['sha256'] + '  ' + r['path'] + '\n' for r in payloads)), encoding='utf-8')
    save('build_input_hashes.json', {name: sha((TASK / name).read_bytes()) for name in ('planned_pages.jsonl', 'script_targets.json', 'source_field_maps.json', 'layout_changes.json', 'planner_summary.json', 'sparse_font_preservation.json', 'native_font_readback.json', 'required_characters.json')})
    with zipfile.ZipFile(OUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(stage).as_posix())
    result = {'archive': str(OUT), 'bytes': OUT.stat().st_size, 'sha256': sha(OUT.read_bytes()), 'independent_verification_pending': True, 'runtime_tested': False}
    save('packaged_candidate.json', result)
    record('v1.1.2候选包已封装到NS目录，进入最终ZIP独立回读，核对字体确实来自用户指定v1.0.0及全部原字形保留。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
