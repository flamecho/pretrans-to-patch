"""Build v1.1.1 from v1.1.0: soft breaks and separately proven captions only."""
import _ptp_source_config_2acd589aad as _ptp_config
from job import *
from intake_source import cpk

def main():
    manifest, blobs = load_baseline()
    summary = json.loads((TASK / 'planner_summary.json').read_text('utf-8'))
    audit = json.loads((TASK / 'layout_integrity_audit.json').read_text('utf-8'))
    assert summary['pending'] == 0 and (not audit['dynamic_splits']) and (not audit['new_short'])
    assert audit['maximum_rows'] <= 3 and audit['maximum_field_bytes'] <= 319 and (audit['maximum_message_bytes'] <= 383)
    targets = {name: {int(k): v for k, v in rows.items()} for name, rows in json.loads((TASK / 'script_targets.json').read_text('utf-8')).items()}
    supplements = json.loads((TASK / 'supplement_targets.json').read_text('utf-8'))
    for name, values in supplements.items():
        for field, text in values.items():
            assert int(field) not in targets.setdefault(name, {})
            targets[name][int(field)] = text
    save('combined_targets.json', {name: {str(k): v for k, v in values.items()} for name, values in targets.items()})
    replacements = defaultdict(dict)
    proofs = []
    for carrier, blob in blobs.items():
        archive = MemoryCpk(blob)
        for entry in archive.entries:
            relative = Path(carrier).stem + '/' + entry['name']
            if relative not in targets:
                continue
            raw = archive.raw(entry)
            new, stats = typed.rewrite(raw, targets[relative])
            values, verified = typed.verify(raw, new, targets[relative])
            assert values == targets[relative] and raw != new
            path = TASK / 'changed_scripts' / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            assert not path.exists(), 'Keep previous candidates.'
            path.write_bytes(new)
            replacements[carrier][entry['name']] = new
            proofs.append({'file': relative, 'baseline_sha256': sha(raw), 'new_sha256': sha(new), **verified, 'all_nonliteral_bytes_and_reference_topology_verified': True})
        record(f'{carrier}待重建成员已准备；字体和其他未选成员继续从原补丁原样保留。')
    assert len(proofs) == len(targets)
    save('script_rewrite_proofs.json', proofs)
    env = {'struct': struct, 'UTF': cpk.UTF, 'TYPE_SIZE': cpk.TYPE_SIZE, 'utf_decrypt': cpk.utf_decrypt}
    tree = ast.parse((TOOLS / 'build_bws_patch.py').read_text('utf-8'))
    node = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'patch_utf'))
    exec(compile(ast.Module(body=[node], type_ignores=[]), 'isolated_current_cpk_utf_patch', 'exec'), env)
    legacy.repack_mode2.__globals__.update(CPK=cpk.CPK, patch_utf=env['patch_utf'])
    stage = TASK / 'release_stage_v1_1_1'
    assert not stage.exists()
    stage.mkdir()
    resource_reports = {}
    with zipfile.ZipFile(BASELINE) as source_zip:
        for info in source_zip.infolist():
            if info.is_dir():
                continue
            destination = stage / info.filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            carrier = Path(info.filename).name
            if carrier in replacements:
                result = legacy.repack_mode2(TASK / 'baseline_cpks' / carrier, destination, replacements[carrier])
                resource_reports[carrier] = result
                record(f'{carrier}重建完成，修改{len(replacements[carrier])}个脚本成员；未改成员压缩字节、ITOC和尾部已核对。')
            else:
                destination.write_bytes(source_zip.read(info.filename))
    save('resource_rebuild_reports.json', resource_reports)
    payloads = []
    for old_payload in manifest['payloads']:
        path = stage / old_payload['path']
        payloads.append({'path': old_payload['path'], 'bytes': path.stat().st_size, 'sha256': sha(path.read_bytes())})
        if not Path(old_payload['path']).name.startswith('STORY_'):
            assert payloads[-1]['sha256'] == old_payload['sha256']
    review = json.loads((TASK / 'layout_changes.json').read_text('utf-8'))
    supplement_ledger = json.loads((TASK / 'supplement_ledger.json').read_text('utf-8'))
    change_note = {'baseline': BASELINE.name, 'baseline_sha256': BASELINE_SHA, 'version': '1.1.1', 'layout_changed_variants': len(review), 'layout_changed_fields': summary['changed_fields'], 'layout_changed_files': summary['changed_files'], 'new_supplement_occurrences': len(supplement_ledger), 'new_unique_translations': 1, 'supplement_example': {'source': '逢坂城騒動絵巻', 'translation': '逢坂城骚动绘卷'}, 'prior_direct_supplement_occurrences_retained': 5014, 'fonts_and_ips_byte_identical_to_baseline': True, 'wording_outside_supplement_whitelist_frozen': True, 'name_control_branch_page_boundaries_preserved': True, 'layout_geometry': {'size': 35, 'tracking': -10, 'row_pitch': 35, 'origin_step': 30.625, 'reference_width': 872, 'retail_hard_clip_width_proven': False}, 'static_audit': {key: audit[key] for key in ('maximum_rows', 'maximum_field_bytes', 'maximum_message_bytes')}, 'runtime_tested': False}
    readme = (stage / '使用说明.md').read_text('utf-8')
    readme = readme.replace(_ptp_config.value('original_text_b56ce698b2'), _ptp_config.value('replacement_text_8325ed5197'))
    readme += f"{_ptp_config.value('text_data_912e800442')}{len(review)}{_ptp_config.value('text_data_26056bfa73')}"
    (stage / '使用说明.md').write_text(readme, encoding='utf-8')
    manifest.update(version='1.1.1', payloads=payloads, incremental_revision=change_note)
    manifest['layout'] = {**manifest['layout'], 'layout_sha256': sha((TASK / 'planned_pages.jsonl').read_bytes()), 'incremental_revision_changed_variants': len(review), 'wording_unchanged': True}
    (stage / 'PATCH_MANIFEST.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (stage / 'SHA256SUMS.txt').write_text(''.join((p['sha256'] + '  ' + p['path'] + '\n' for p in payloads)), encoding='utf-8')
    (stage / '本次修订记录.json').write_text(json.dumps(change_note, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    save('release_change_note.json', change_note)
    save('build_input_hashes.json', {name: sha((TASK / name).read_bytes()) for name in ('planned_pages.jsonl', 'field_maps.json', 'combined_targets.json', 'script_targets.json', 'supplement_targets.json', 'supplement_ledger.json', 'layout_changes.json', 'planner_summary.json', 'layout_integrity_audit.json', 'supplement_and_ui_audit.json')})
    assert not OUT.exists(), 'Never overwrite a prior release.'
    with zipfile.ZipFile(OUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(stage).as_posix())
    result = {'archive': str(OUT), 'bytes': OUT.stat().st_size, 'sha256': sha(OUT.read_bytes()), 'independent_verification_pending': True, 'payloads': payloads, 'runtime_tested': False}
    save('packaged_candidate.json', result)
    record('v1.1.1候选包已放入NS输出目录，进入独立最终ZIP回读；当前尚未宣布完成，旧成品和所有工作资料保留。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
