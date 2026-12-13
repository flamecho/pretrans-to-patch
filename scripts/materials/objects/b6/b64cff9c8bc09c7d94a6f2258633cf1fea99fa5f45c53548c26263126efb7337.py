"""Build a versioned four-file native Switch delta from verified inputs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2acd589aad as _ptp_config
from context import *
from intake_source import cpk

def main():
    assert not OUT.exists()
    assert sha(FONT_SOURCE.read_bytes()) == FONT_SOURCE_SHA
    assert sha(TEXT_SOURCE.read_bytes()) == TEXT_SOURCE_SHA
    assert sha(FONT_PATH.read_bytes()) == FONT_SHA
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    font_note = json.loads((TASK / 'font_bake_manifest.json').read_text('utf-8'))
    native = json.loads((TASK / 'native_font_verification.json').read_text('utf-8'))
    assert summary['pending'] == 0 and native['status'] == 'PASS'
    assert json.loads((TASK / 'native_layout_verification.json').read_text('utf-8'))['status'] == 'PASS'
    targets = {name: {int(k): v for k, v in rows.items()} for name, rows in json.loads((TASK / 'script_targets.json').read_text('utf-8')).items()}
    replacements, proofs = (defaultdict(dict), [])
    for carrier in ('STORY_01.cpk', 'STORY_02.cpk'):
        source = MemoryCpk((TASK / 'text_source_cpks' / carrier).read_bytes())
        for entry in source.entries:
            relative = Path(carrier).stem + '/' + entry['name']
            if relative not in targets:
                continue
            before = source.raw(entry)
            after, _ = typed.rewrite(before, targets[relative])
            actual, proof = typed.verify(before, after, targets[relative])
            assert actual == targets[relative] and after != before
            output = TASK / 'changed_scripts' / relative
            assert not output.exists()
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_bytes(after)
            replacements[carrier][entry['name']] = after
            proofs.append(dict(file=relative, **proof, source_sha256=sha(before), output_sha256=sha(after)))
    assert len(proofs) == len(targets)
    save('script_rewrite_proofs.json', proofs)
    for row in font_note['fonts']:
        raw = (TASK / 'fonts_final' / row['file']).read_bytes()
        assert sha(raw) == row['output_sha256'] == next((n for n in native['fonts'] if n['file'] == row['file']))['sha256']
        replacements['SYSTEM.cpk']['WINDOW/FONT/' + row['file']] = raw
    env = dict(struct=struct, UTF=cpk.UTF, TYPE_SIZE=cpk.TYPE_SIZE, utf_decrypt=cpk.utf_decrypt)
    tree = ast.parse((TOOLS / 'build_bws_patch.py').read_text('utf-8'))
    node = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'patch_utf'))
    exec(compile(ast.Module(body=[node], type_ignores=[]), 'isolated_cpk_utf_patcher', 'exec'), env)
    legacy.repack_mode2.__globals__.update(CPK=cpk.CPK, patch_utf=env['patch_utf'])
    stage = TASK / 'release_stage'
    assert not stage.exists()
    stage.mkdir()
    with zipfile.ZipFile(TEXT_SOURCE) as source:
        manifest = json.loads(source.read('PATCH_MANIFEST.json'))
        for name in source.namelist():
            if name.startswith('ThirdParty/Translation/') or name == IPS:
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read(name))
    resource_proofs = []
    for carrier in ('STORY_01.cpk', 'STORY_02.cpk', 'SYSTEM.cpk'):
        target = stage / (PREFIX + carrier)
        target.parent.mkdir(parents=True, exist_ok=True)
        proof = legacy.repack_mode2(TASK / 'text_source_cpks' / carrier, target, replacements[carrier])
        resource_proofs.append(dict(file=carrier, **proof))
        record(f'{carrier}已封装最终重新栅格化字库/软换行，未选成员原压缩字节保持。')
    save('resource_rebuild_reports.json', resource_proofs)
    with zipfile.ZipFile(FONT_SOURCE) as source:
        license_member = next((name for name in source.namelist() if name.endswith('_OFL.txt')))
        target = stage / 'ThirdParty/Fonts/LXGWWenKai/OFL.txt'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read(license_member))
        if 'LICENSE' in source.namelist():
            target = stage / 'ThirdParty/OriginalPatch/LICENSE'
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(source.read('LICENSE'))
    for row in native['previews']:
        source = Path(row['path'])
        assert sha(source.read_bytes()) == row['sha256']
        target = stage / '预览' / source.name
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(source.read_bytes())
    source_note = dict(user_selected_font_archive=str(FONT_SOURCE), archive_sha256=FONT_SOURCE_SHA, source_outline=str(FONT_PATH), source_outline_sha256=FONT_SHA, family='霞鹜文楷', original_v100_mixed_glyphs_replaced=True, actual_used_nonblank_glyphs_from_one_source=True, unused_native_records_preserved=True, font_files=[dict(file=r['file'], sha256=r['output_sha256'], settings=r['settings'], generated=r['nonblank_generated'], fit_exceptions=r['fit_exceptions']) for r in font_note['fonts']])
    (stage / 'ThirdParty/Fonts/来源与生成说明.json').write_text(json.dumps(source_note, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    payloads = []
    for row in manifest['payloads']:
        path = stage / row['path']
        payloads.append(dict(path=row['path'], bytes=path.stat().st_size, sha256=sha(path.read_bytes())))
    revision = dict(version='1.1.3', translated_text_baseline=str(TEXT_SOURCE), translated_text_baseline_sha256=TEXT_SOURCE_SHA, user_selected_font_baseline=str(FONT_SOURCE), font_baseline_sha256=FONT_SOURCE_SHA, source_outline_sha256=FONT_SHA, existing_translation_and_supplements_preserved=True, inherited_direct_supplements=5014, inherited_recent_caption_supplements=4, fresh_source_rasterized=True, supersample=8, finished_bitmap_blur=False, actual_required_nonblank_font_family_uniform=True, frozen_wording_macros_controls_voices_branches_page_boundaries_preserved=True, changed_variants=summary['changed_variants'], changed_fields=summary['changed_fields'], changed_dat_members=summary['changed_files'], runtime_tested=False)
    manifest.update(version='1.1.3', status='static-verified-candidate-awaiting-runtime-acceptance', runtime_tested=False, payloads=payloads, fonts=source_note['font_files'], font_source=source_note, incremental_revision=revision, previous_revision=manifest['incremental_revision'])
    manifest['layout'] = dict(font_size=35, native_spacing=-10, native_row_pitch=35, candidate_width=872, retail_hard_clip_width_proven=False, stress_characters_per_name_part=5, counts=summary['counts'], maximums=summary['maximums'], layout_sha256=sha((TASK / 'planned_pages.jsonl').read_bytes()), context_review=json.loads((TASK / 'context_decisions.json').read_text('utf-8')), short_name_exception=summary['short_name_exception'], runtime_tested=False)
    manifest['font_preview_records'] = [dict(file=r['file'], sha256=r['sha256'], sample_records=r['sample_records']) for r in native['fonts']]
    manifest['license_notices'] = sorted((p.relative_to(stage).as_posix() for p in (stage / 'ThirdParty').rglob('*') if p.is_file() and p.name in ('LICENSE', 'OFL.txt')))
    readme = f"# 忍び、恋うつつ 简体中文补译、软换行及字库修订 v1.1.3\n\n本版沿用用户指定原补丁的中文字体家族 {source_note['family']}{_ptp_config.value('text_data_08e8041a1d')}{summary['changed_variants']}个显示分支、{summary['changed_fields']}个字段，最多三行；仅增删软换行，去掉软换行后正文逐字相同。动态姓名、控制码、语音、分支、点击和翻页边界均保留。\n\n## 安装与恢复\n\nTitle ID：{TITLE}。完整Build ID：{BUILD}{_ptp_config.value('text_data_bf0b94a35c')}"
    (stage / '使用说明.md').write_text(readme, encoding='utf-8')
    for name, obj in (('PATCH_MANIFEST.json', manifest), ('本次修订记录.json', revision)):
        (stage / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (stage / 'RUNTIME_FILES.txt').write_text('\n'.join(sorted((r['path'] for r in payloads))) + '\n', encoding='utf-8')
    (stage / 'SHA256SUMS.txt').write_text(''.join((r['sha256'] + '  ' + r['path'] + '\n' for r in payloads)), encoding='utf-8')
    save('build_input_hashes.json', {name: sha((TASK / name).read_bytes()) for name in ('planned_pages.jsonl', 'script_targets.json', 'source_field_maps.json', 'layout_changes.json', 'planner_summary.json', 'font_bake_manifest.json', 'native_font_verification.json', 'native_layout_verification.json', 'required_characters.json')})
    with zipfile.ZipFile(OUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(stage).as_posix())
    result = dict(archive=str(OUT), bytes=OUT.stat().st_size, sha256=sha(OUT.read_bytes()), independent_verification_pending=True, runtime_tested=False)
    save('packaged_candidate.json', result)
    record('v1.1.3新版本已封装到NS输出目录，开始独立回读最终ZIP；旧版与原始资源保留。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
