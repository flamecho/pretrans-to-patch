"""Keep all sealed font/native bytes and replace only approved wrap fields."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json, shutil, zipfile
from pathlib import Path
from collections import defaultdict
from continue_intake import W, PREFIX, save, sha, file_sha, progress
from build_release import replace_fields

def main():
    old = json.loads((W / 'candidate_package.json').read_text('utf8'))
    source = Path(old['path'])
    assert file_sha(source) == old['sha256']
    audit = json.loads((W / 'wrap_visual_polish_audit.json').read_text('utf8'))
    layout = W / 'wrapped_text_release.jsonl'
    assert file_sha(layout) == audit['output_sha256']
    groups = defaultdict(list)
    for r in audit['changes']:
        groups[r['member']].append(dict(row=r['row'], field=r['field'], source=r['before'], target=r['after']))
    target = source.with_name(source.stem + '_r2.zip')
    assert not target.exists()
    history = W / 'candidate_r1_audit'
    history.mkdir()
    for p in W.glob('sealed*.json'):
        shutil.copyfile(p, history / p.name)
    for name in ['candidate_package.json', 'release_verification.json', 'embedded_font_manifest.json']:
        shutil.copyfile(W / name, history / name)
    payload = {}
    changed = []
    with zipfile.ZipFile(source) as z:
        assert z.testzip() is None
        manifest = json.loads(z.read('manifest.json'))
        for name in z.namelist():
            if name == 'manifest.json':
                continue
            data = z.read(name)
            if name.startswith(PREFIX) and name[len(PREFIX):] in groups:
                new = replace_fields(data, groups[name[len(PREFIX):]])
                changed.append(dict(path=name, before_sha256=sha(data), after_sha256=sha(new)))
                data = new
            payload[name] = data
    manifest.update(packaging_revision=2, final_layout_sha256=file_sha(layout), visual_polish_pages=len(audit['changes']))
    manifest['files'] = [dict(path=name, bytes=len(data), sha256=sha(data)) for name, data in sorted(payload.items())]
    payload['manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, data in sorted(payload.items()):
            z.writestr(name, data)
    pkg = dict(path=str(target), bytes=target.stat().st_size, sha256=file_sha(target), runtime_tested=False, delivered_to_requested_folder=False, packaging_revision=2, layout_path=str(layout), semantic_review_path=str(W / 'wrap_manual_review_audit_r2.json'))
    save(W / 'candidate_package.json', pkg)
    save(W / 'layout_revision_package_changes.json', dict(source=old, target=pkg, changed_script_files=changed, all_other_members_identical=True))
    progress(f'排版复核r2重新封包完成：仅{len(changed)}个脚本文件的软换行改变，所有字体及原生资源逐字节复用已验证成品，开始最终ZIP重验。')
    print(json.dumps(pkg, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
