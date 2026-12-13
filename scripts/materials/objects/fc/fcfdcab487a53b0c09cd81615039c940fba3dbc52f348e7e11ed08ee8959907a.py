"""Merge one fitting verb/name phrase found in final visual review; wording fixed."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import json
from pathlib import Path
import zipfile
from continue_intake import W, PREFIX, save, sha, progress
from build_release import replace_fields
from layout_text import measure_factory

def main():
    pkg = json.loads((W / 'candidate_package.json').read_text('utf8'))
    assert pkg['packaging_revision'] == 2
    save(W / 'candidate_package_r2_preserved.json', pkg)
    rows = [json.loads(l) for l in Path(pkg['layout_path']).read_text('utf8').splitlines()]
    member = 'Data/StreamingAssets/snr/1110623_30101.csv'
    r = next((r for r in rows if r['member'] == member and r['row'] == 101 and (r['field'] == 13)))
    before = r['target']
    assert before.count('/n/') == 3
    after = before.replace(_ptp_config.value('original_text_14b19c27dd'), _ptp_config.value('replacement_text_877f1c1f5e'))
    assert after != before and after.replace('/n/', '') == before.replace('/n/', '')
    measure = measure_factory(W / 'final_font_data/Regular.ttf')
    assert all((measure(t, 32, True) <= 800 for t in after.split('/n/')))
    r['target'] = after
    layout = W / 'wrapped_text_revision3.jsonl'
    assert not layout.exists()
    layout.write_text(''.join((json.dumps(r, ensure_ascii=False) + '\n' for r in rows)), 'utf8')
    old = Path(pkg['path'])
    assert sha(old.read_bytes()) == pkg['sha256']
    path = old.with_name(old.name.replace('_r2.zip', '_r3.zip'))
    assert not path.exists()
    with zipfile.ZipFile(old) as z:
        updates = {PREFIX + member: replace_fields(z.read(PREFIX + member), [dict(row=101, field=13, source=before, target=after)])}
        readme = z.read('使用说明.txt').decode('utf-8-sig').replace(_ptp_config.value('original_text_2bd1e919f2'), _ptp_config.value('replacement_text_e3fe36070f'))
        updates['使用说明.txt'] = b'\xef\xbb\xbf' + readme.encode('utf8')
        manifest = json.loads(z.read('manifest.json'))
        manifest.update(packaging_revision=3, final_layout_sha256=sha(layout.read_bytes()))
        for record in manifest['files']:
            if record['path'] in updates:
                data = updates[record['path']]
                record.update(bytes=len(data), sha256=sha(data))
        updates['manifest.json'] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf8')
        with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as dest:
            for info in z.infolist():
                if not info.is_dir():
                    dest.writestr(info.filename, updates.get(info.filename, z.read(info.filename)))
    save(W / 'semantic_tail_revision3.json', dict(member=member, row=101, before=before, after=after, stress_widths=[measure(t, 32, True) for t in after.split('/n/')], reason='Final review: the entire verb/name/nominal phrase fits; merge the unnecessary soft break, retain sentence punctuation cuts.', old_package=pkg, unchanged_font_resources=True, flat_text_identical=True))
    pkg.update(path=str(path), bytes=path.stat().st_size, sha256=sha(path.read_bytes()), packaging_revision=3, layout_path=str(layout))
    save(W / 'candidate_package.json', pkg)
    progress('成品目视复核发现1处“触碰姓名／这件事”可整组容纳，已仅合并这一处软换行；以新r3保留r2，正文及字体不变。正在复核最终封包并准备Eden安装。')
    print(pkg['path'], pkg['sha256'])
if __name__ == '__main__':
    main()
