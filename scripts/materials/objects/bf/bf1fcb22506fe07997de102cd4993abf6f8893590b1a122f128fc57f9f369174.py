"""Five targeted native-advance wrap corrections; reuse verified font/resource bytes."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
from pathlib import Path
import re
import shutil
import zipfile
from continue_intake import W, PREFIX, save, sha, progress
ANCHORS = {('1110003_00401.csv', 134): '葡萄酒的外观，', ('1110830_00501.csv', 94): '侍从，', ('1110903_30101.csv', 106): '芬大人，', ('5110001_00301.csv', 97): '隐约的，', ('5110012_00301.csv', 71): '父王──'}

def main():
    pkg = json.loads((W / 'candidate_package.json').read_text('utf8'))
    oldpath = Path(pkg['path'])
    assert sha(oldpath.read_bytes()) == pkg['sha256']
    previous = pkg.get('packaging_revision', 1)
    assert previous in {1, 2}
    revision = previous + 1
    anchors = ANCHORS if revision == 2 else {('1110724_00401.csv', 59): '没有魔力的人', ('1150726_10101.csv', 130): '我慢慢咀嚼着'}
    archive_dir = W / f'candidate_r{previous}_static_diagnostics'
    archive_dir.mkdir(exist_ok=True)
    for path in W.glob('sealed_*.json'):
        shutil.copyfile(path, archive_dir / path.name)
    shutil.copyfile(W / 'candidate_package.json', archive_dir / 'candidate_package.json')
    frozen = Path(pkg.get('layout_path', str(W / 'wrapped_text_final.jsonl')))
    rows = [json.loads(l) for l in frozen.read_text('utf8').splitlines()]
    updates = {}
    audit = []
    for r in rows:
        k = (r['member'].split('/')[-1], r['row'])
        if k not in anchors:
            continue
        before = r['target']
        flat = before.replace('/n/', '')
        anchor = anchors[k]
        assert flat.count(anchor) == 1, k
        pos = flat.index(anchor) + len(anchor)
        r['target'] = flat[:pos] + '/n/' + flat[pos:]
        assert r['target'].replace('/n/', '') == flat
        updates[r['member'], r['row'], r['field']] = r['target']
        audit.append(dict(member=r['member'], row=r['row'], before=before, after=r['target'], reason='Final native-advance/forbidden-line-start check; change soft breaks only.'))
    assert len(updates) == len(anchors)
    out = W / f'wrapped_text_revision{revision}.jsonl'
    assert not out.exists()
    out.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), 'utf8')
    save(W / f'native_advance_wrap_corrections_r{revision}.json', audit)
    dest = oldpath.with_name(re.sub('_r\\d+$', '', oldpath.stem) + f'_r{revision}.zip')
    assert not dest.exists()
    with zipfile.ZipFile(oldpath) as z:
        manifest = json.loads(z.read('manifest.json'))
        changed = {}
        for member, row, field in updates:
            name = PREFIX + member
            if name not in changed:
                raw = z.read(name)
                changed[name] = [raw.startswith(b'\xef\xbb\xbf'), raw.decode('utf-8-sig').splitlines(keepends=True)]
            bom, lines = changed[name]
            line = lines[row - 1]
            eol = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
            cells = (line[:-len(eol)] if eol else line).split(',')
            cells[field] = updates[member, row, field]
            lines[row - 1] = ','.join(cells) + eol
        payload = {name: (b'\xef\xbb\xbf' if bom else b'') + ''.join(lines).encode('utf8') for name, (bom, lines) in changed.items()}
        manifest['final_layout_sha256'] = sha(out.read_bytes())
        manifest['packaging_revision'] = revision
        for row in manifest['files']:
            if row['path'] in payload:
                data = payload[row['path']]
                row.update(bytes=len(data), sha256=sha(data))
        payload['manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf8')
        with zipfile.ZipFile(dest, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as outzip:
            for info in z.infolist():
                outzip.writestr(info.filename, payload.get(info.filename, z.read(info.filename)))
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
    moved = archive_dir / oldpath.name
    assert not moved.exists() and W.resolve() in moved.resolve().parents
    oldpath.rename(moved)
    save(archive_dir / 'disposition.json', dict(status='superseded: static native-width/line-start check failed', original_output=str(oldpath), retained_candidate=str(moved), sha256=pkg['sha256'], files_not_deleted=True))
    newpkg = dict(path=str(dest), bytes=dest.stat().st_size, sha256=sha(dest.read_bytes()), layout_path=str(out), packaging_revision=revision, runtime_tested=False, delivered_to_requested_folder=False)
    save(W / 'candidate_package.json', newpkg)
    progress(f'最终禁则/字宽复核的{len(anchors)}处软换行已局部修正，新ZIP为r{revision}；11份字体资源及其他未改成员字节直接复用。旧候选保留为诊断资料，无删除或覆盖。')
    print(json.dumps(newpkg, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
