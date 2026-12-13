"""Freeze the delivered v1.0.1, migrating prior analysis onto its real offsets."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
from bisect import bisect_right
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile
HERE = Path(__file__).resolve().parent
OLD = HERE.parent / _ptp_config.value('input_874094b368')
for name in ('project.py', 'preview_raster.py', 'layout_text.py', 'audit_semantics.py', 'verify_native_full.py'):
    assert not (HERE / name).exists()
    shutil.copyfile(OLD / name, HERE / name)
sys.path.insert(0, str(HERE))
from project import *
from build_bws_patch import CPK
release = Path(_ptp_config.value('input_264cbf88ba'))
assert sha(release.read_bytes()) == 'f37e24ec526f69ba5deaaed1e0d3265c12c48b1e536be626f3e17d847c635b97'
intake = load(OLD / 'intake.json')
intake.update(release=str(release), release_sha256=sha(release.read_bytes()), previous_visual_digit_validation='invalidated by user screenshot', font_preview_approved=True)
save(HERE / 'intake.json', intake)
for directory in ('font_preview_v2', 'font_analysis', 'native_v101'):
    shutil.copytree(OLD / directory, HERE / directory)
for name in ('main.flat',):
    shutil.copyfile(OLD / name, HERE / name)
for name in ('required_characters.json', 'supplements.json', 'table_edits_final.json'):
    path = HERE / 'text' / name
    path.parent.mkdir(exist_ok=True)
    shutil.copyfile(OLD / 'text' / name, path)
with zipfile.ZipFile(release) as z:
    assert z.testzip() is None
    for name in z.namelist():
        if name.startswith(PREFIX):
            path = HERE / 'baseline/payload' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(z.read(name))
        elif name.endswith('.ips'):
            assert z.read(name) == (HERE / 'native_v101' / Path(name).name).read_bytes()
    for name in ('licenses/继承内容_LICENSE.txt', 'licenses/继承字库_OFL.txt'):
        path = HERE / 'baseline/documentation' / Path(name).name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(z.read(name))
identities = load(OLD / 'baseline_audit/script_identity.json')
maps = {}
archives = {name: CPK(str(BASE / (name + '.CPK'))) for name in ('STORY_01', 'STORY_02', 'SYSTEM')}
try:
    entries = {name: {e['name']: e for e in archive.entries} for name, archive in archives.items()}
    stats = Counter()
    for identity in identities:
        archive, file = (identity['archive'], identity['file'])
        before = (OLD / 'baseline/scripts' / archive / file).read_bytes()
        current = archives[archive].raw(entries[archive][file])
        a, _ = layout(before, 2)
        b, _ = layout(current, 2)
        assert len(a) == len(b)
        mapping = {}
        for (at, meta), (bt, newmeta) in zip(a.items(), b.items(), strict=True):
            assert meta[:2] == newmeta[:2]
            left = command_strings(before, at, meta[1])
            right = command_strings(current, bt, newmeta[1])
            assert [i for i, _, _ in left] == [i for i, _, _ in right]
            for (i, f, value), (_, nf, nvalue) in zip(left, right, strict=True):
                assert flat(value) == flat(nvalue), (archive, file, f, value, nvalue)
                mapping[f] = nf
        maps[archive, file] = mapping
        path = HERE / 'baseline/scripts' / archive / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(current)
        identity['previous_baseline_sha256'] = identity['baseline_sha256']
        identity['baseline_sha256'] = sha(current)
        stats['scripts'] += 1
        stats['commands'] += len(b)
    system = archives['SYSTEM']
    for e in system.entries:
        if e['name'].startswith('WINDOW/FONT/'):
            path = HERE / 'fonts_baseline' / Path(e['name']).name
            path.parent.mkdir(exist_ok=True)
            payload = system.raw(e)
            assert payload == (OLD / 'fonts_full' / path.name).read_bytes()
            path.write_bytes(payload)
finally:
    for archive in archives.values():
        archive.f.close()
pages = load(OLD / 'baseline_audit/pages.json')
for row in pages:
    archive, file = (row['archive'], row['file'])
    data = (HERE / 'baseline/scripts' / archive / file).read_bytes()
    for version in row['versions']:
        for piece in version['pieces']:
            piece['previous_field'] = piece['field']
            piece['field'] = maps[archive, file][piece['field']]
            value = literal(data, piece['field'])
            assert flat(value) == flat(piece['target'])
            piece['target'] = value
        assert flat(''.join((unmark(p['target']) for p in version['pieces']))) == flat(version['baseline_text'])
save(HERE / 'baseline_audit/pages.json', pages)
save(HERE / 'baseline_audit/script_identity.json', identities)
frozen = load(OLD / 'text/frozen_pages.json')
for row in frozen:
    row['previous_fields'] = row['fields']
    row['fields'] = [maps[row['archive'], row['file']][f] for f in row['fields']]
    assert sha(row['text'].encode()) == row['sha256']
save(HERE / 'text/frozen_pages.json', frozen)
strings = load(OLD / 'baseline_audit/all_strings.json')
for row in strings:
    key = (row['archive'], row['file'])
    if row.get('field') in maps.get(key, {}):
        row['field'] = maps[key][row['field']]
save(HERE / 'baseline_audit/all_strings.json', strings)
save(HERE / 'baseline/proof.json', {'archive': str(release), 'sha256': intake['release_sha256'], 'counts': dict(stats), 'current_package_offsets': True, 'flattened_all_literals_identical_to_prior': True, 'frozen_wording': len(frozen), 'runtime_tested': False})
progress('已冻结v1.0.1实际发行包，289脚本全部按现包偏移重新定位；旧版仅作结构桥接，当前中文正文与控制码逐字核对一致。')
