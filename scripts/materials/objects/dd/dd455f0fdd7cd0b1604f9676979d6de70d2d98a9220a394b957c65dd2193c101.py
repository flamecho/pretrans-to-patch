"""Reuse proven font/resource bytes; reseal only final names-aware text and docs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import defaultdict
import json
from pathlib import Path
import zipfile
from continue_intake import W, PREFIX, save, sha, progress
from build_release import replace_fields, STAGE

def main():
    initial = json.loads((W / 'candidate_package.json').read_text('utf8'))
    assert 'packaging_revision' not in initial
    old = Path(initial['path'])
    assert sha(old.read_bytes()) == initial['sha256']
    save(W / 'initial_candidate_package_preserved.json', initial)
    path = old.with_name(old.stem + '_r2.zip')
    assert not path.exists()
    freeze = json.loads((W / 'final_layout_freeze.json').read_text('utf8'))
    layout = Path(freeze['path'])
    assert sha(layout.read_bytes()) == freeze['sha256']
    final = [json.loads(l) for l in layout.read_text('utf8').splitlines()]
    initialrows = [json.loads(l) for l in (W / 'wrapped_text_final.jsonl').read_text('utf8').splitlines()]
    edits = defaultdict(list)
    for a, b in zip(initialrows, final):
        assert (a['member'], a['row'], a['field']) == (b['member'], b['row'], b['field'])
        assert a['target'].replace('/n/', '') == b['target'].replace('/n/', '')
        if a['target'] != b['target']:
            assert a['kind'] == 'body_or_title_or_prompt'
            edits[a['member']].append(dict(row=a['row'], field=a['field'], source=a['target'], target=b['target']))
    changed = []
    with zipfile.ZipFile(old) as z:
        for member, rows in edits.items():
            source = z.read(PREFIX + member)
            target = replace_fields(source, rows)
            (STAGE / PREFIX / member).write_bytes(target)
            changed.append(dict(member=PREFIX + member, sha256=sha(target), fields=len(rows)))
        manifest = json.loads(z.read('manifest.json'))
        readme = z.read('使用说明.txt').decode('utf-8-sig')
        readme = readme.replace(_ptp_config.value('original_text_28621edfa9'), _ptp_config.value('replacement_text_70829951e8')).replace(_ptp_config.value('original_text_3d4d8ccc2a'), _ptp_config.value('replacement_text_df5e4c10f5')).replace(_ptp_config.value('original_text_eefc1dc70c'), _ptp_config.value('replacement_text_3b0d5efad7'))
        readme += _ptp_config.value('text_data_f551dfa4dd')
        (STAGE / '使用说明.txt').write_text(readme, 'utf-8-sig')
        manifest.update(packaging_revision=2, final_layout_sha256=freeze['sha256'], fixed_visible_characters=3003, native_name_stress_limits={'surname': 9, 'given_name': 9, 'pet': 10})
        for r in manifest['files']:
            data = (STAGE / r['path']).read_bytes()
            r.update(bytes=len(data), sha256=sha(data))
        save(STAGE / 'manifest.json', manifest)
        modified = {r['member'] for r in changed}
        for name in z.namelist():
            if name.startswith('atmosphere/') and name not in modified:
                assert z.read(name) == (STAGE / name).read_bytes(), name
    with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in sorted(STAGE.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(STAGE).as_posix())
    package = dict(path=str(path), bytes=path.stat().st_size, sha256=sha(path.read_bytes()), runtime_tested=False, delivered_to_requested_folder=False, packaging_revision=2, layout_path=str(layout))
    save(W / 'candidate_package.json', package)
    save(W / 'native_name_revision_write_audit.json', dict(changed_scripts=changed, initial_candidate_preserved=str(old), nontext_and_fonts_unchanged=True, flattened_wording_unchanged=True))
    progress('最终r2候选已封包：只更新9字姓名压力下的软换行及说明/清单，11份字体包直接复用同一已制作字节。开始从最终ZIP独立核验。')
    print(json.dumps(package, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
