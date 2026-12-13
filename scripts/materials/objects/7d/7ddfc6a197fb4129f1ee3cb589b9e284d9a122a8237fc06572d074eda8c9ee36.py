"""Refresh final manifest statistics from independent packaged-byte readback.

Preserves the first candidate and its evidence. Runtime payloads stay identical.
"""
from job import *
import zipfile

def main():
    proof = json.loads((TASK / 'final_zip_verification.json').read_text('utf-8'))
    assert proof['status'] == 'PASS' and proof['archive_sha256'] == sha(OUT.read_bytes())
    history = TASK / 'candidate_history_before_final_statistics'
    assert not history.exists()
    history.mkdir()
    for name in ('final_zip_verification.json', 'packaged_candidate.json'):
        (history / name).write_bytes((TASK / name).read_bytes())
    stage = TASK / 'release_stage_v1_1_1'
    manifest_path = stage / 'PATCH_MANIFEST.json'
    (history / 'PATCH_MANIFEST.json').write_bytes(manifest_path.read_bytes())
    manifest = json.loads(manifest_path.read_text('utf-8'))
    manifest['layout']['baseline_counts_v1_1_0'] = manifest['layout']['counts']
    manifest['layout']['counts'] = proof['counts']
    manifest['layout']['counts_source'] = 'Independent readback of packaged literals; inherited planner annotations are not used.'
    manifest['layout']['baseline_reviewed_exact_text_overrides'] = manifest['layout']['reviewed_exact_text_overrides']
    manifest['layout']['incremental_context_overrides'] = 6
    manifest['layout']['new_ellipsis_pause_cuts_reviewed'] = len(proof['new_pauses'])
    manifest['wording_counts_scope'] = 'v1.1.0 baseline classifications; the four newly translated captions are recorded separately in incremental_revision.'
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    retained = history / 'v1.1.1_before_final_statistics.zip'
    assert OUT.resolve().parent == BASELINE.resolve().parent
    assert retained.resolve().is_relative_to(TASK.resolve())
    OUT.rename(retained)
    with zipfile.ZipFile(OUT, 'x', zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file():
                archive.write(path, path.relative_to(stage).as_posix())
    with zipfile.ZipFile(retained) as old, zipfile.ZipFile(OUT) as new:
        assert old.namelist() == new.namelist()
        for name in old.namelist():
            if name != 'PATCH_MANIFEST.json':
                assert old.read(name) == new.read(name)
    result = {'archive': str(OUT), 'bytes': OUT.stat().st_size, 'sha256': sha(OUT.read_bytes()), 'independent_verification_pending': True, 'payloads': manifest['payloads'], 'runtime_tested': False, 'previous_candidate_retained': str(retained), 'change_from_previous_candidate': 'Manifest statistics only; every runtime payload remains byte-identical.'}
    save('packaged_candidate.json', result)
    record('已用最终ZIP实际回读统计更新发布清单，避免沿用旧版断点分布；第一份候选包和核验记录已留存，四个运行文件字节完全相同。')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
