raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
from pathlib import Path, PurePosixPath
import sys, io, csv, json, sqlite3, zipfile, hashlib, zlib
W = Path(__file__).resolve().parent
sys.path[:0] = [str(W / 'tools312'), str(W / 'pydeps'), str(W)]
sys.stdout.reconfigure(encoding='utf-8')
import lz4.block, UnityPy
sys.path.insert(0, str(Path(_ptp_config.value('input_9930065394'))))
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload
B = W / 'build_v024_20261212'
r = json.loads((B / 'revision_receipt.json').read_text(encoding='utf-8'))
db = Path(r['database'])
back = Path(r['database_backup'])
oldterm = '阿列克'
newterm = '亚历克'

def q(p):
    c = sqlite3.connect(p.as_uri() + '?mode=ro', uri=True)
    assert c.execute('pragma integrity_check').fetchall() == [('ok',)]
    v = c.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()
    c.close()
    return v
before, after = (q(back), q(db))
assert len(before) == len(after) == 28526
changed = occurrences = 0
for old, new in zip(before, after):
    assert old[0] == new[0] and old[1] == new[1] and (old[3] == new[3])
    expected = (old[2] or '').replace(oldterm, newterm) if old[2] is not None else None
    assert new[2] == expected
    if old[2] != new[2]:
        changed += 1
        occurrences += old[2].count(oldterm)
    assert oldterm not in (new[2] or '')
assert (changed, occurrences) == (807, 810)
zip_path = Path(r['zip'])
prefix = 'atmosphere/contents/01007FF023A0E000/romfs/'
with zipfile.ZipFile(zip_path) as z, zipfile.ZipFile(Path(_ptp_config.value('input_4ecffdc07e'))) as prior:
    assert z.testzip() is None
    names = z.namelist()
    assert len(names) == len(set(names)) == 179 and set(names) == set(prior.namelist())
    assert all((not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and ('\\' not in n) for n in names))
    manifest = json.loads(z.read('patch-manifest.json').decode('utf-8'))
    assert manifest['version'] == '0.1.7'
    coverage = {x['path'] for x in manifest['payload_files']} | {x['path'] for x in manifest['support_files']} | {'patch-manifest.json'}
    assert coverage == set(names)
    for rec in manifest['payload_files']:
        data = z.read(rec['path'])
        assert hashlib.sha256(data).hexdigest() == rec['patch_sha256'] and len(data) == rec['patch_bytes']
        assert oldterm.encode() not in data and oldterm.encode('utf-16-le') not in data
    for rec in manifest['support_files']:
        data = z.read(rec['path'])
        assert hashlib.sha256(data).hexdigest() == rec['sha256'] and len(data) == rec['bytes']
    changed_names = [n for n in names if z.read(n) != prior.read(n)]
    actual_runtime = {n.removeprefix(prefix) for n in changed_names if n.startswith(prefix)}
    assert actual_runtime == set(r['changed_runtime_files'])
    text_hits = 0
    for n in names:
        if not n.startswith(prefix):
            continue
        if n.endswith(('.h', '.csv')):
            old = prior.read(n)
            new = z.read(n)
            assert new == old.replace(oldterm.encode(), newterm.encode()), n
            text_hits += old.count(oldterm.encode())
    assert text_hits == 832
    cache_rel = 'Data/StreamingAssets/aa/Switch/scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle'
    old = UnityPy.load(prior.read(prefix + cache_rel))
    new = UnityPy.load(z.read(prefix + cache_rel))
    om = {(o.assets_file.name, o.path_id, o.type.name): o for o in old.objects}
    nm = {(o.assets_file.name, o.path_id, o.type.name): o for o in new.objects}
    assert om.keys() == nm.keys()
    cache_fields = cache_occ = changed_objects = 0
    for key in om:
        if om[key].type.name == 'MonoBehaviour':
            ot = om[key].read_typetree()
            nt = nm[key].read_typetree()
            expected = json.loads(json.dumps(ot, ensure_ascii=False).replace(oldterm, newterm))
            assert nt == expected, key
            if nt != ot:
                changed_objects += 1
            for entry in ot['dataList']:
                if oldterm in entry['text']:
                    cache_fields += 1
                    cache_occ += entry['text'].count(oldterm)
        else:
            assert om[key].get_raw_data() == nm[key].get_raw_data()
    assert (cache_fields, cache_occ, changed_objects) == (820, 823, 87)
    dpath = prefix + 'Data/StreamingAssets/Setting/DICT.csv'
    assert z.read(dpath) == prior.read(dpath)
    rows = list(csv.reader(io.StringIO(z.read(dpath).decode('utf-8-sig'), newline='')))
    assert len(rows) == 299 and all((len(line) <= 15 for row in rows for line in row[2].splitlines())) and (not any((row[2].startswith('】') for row in rows)))
    assert sum(('【' in row[1] for row in rows)) == 81
    for row in rows:
        if '【' in row[1]:
            assert row[1] == row[4] and row[1].endswith('】')
    catalog = z.read(prefix + 'Data/StreamingAssets/aa/catalog.bin')
    for bundle in manifest['catalog']['bundles']:
        bpath = B / 'payload' / bundle['path']
        data = z.read(prefix + bundle['path'].removeprefix('romfs/'))
        assert data == bpath.read_bytes()
        raw, _ = load_unityfs_payload(bpath)
        assert oldterm.encode() not in raw and oldterm.encode('utf-16-le') not in raw
        rec, = find_bundle_records(catalog, bundle['name'])
        assert rec['catalog_crc32'] == zlib.crc32(raw) & 4294967295 and rec['catalog_bundle_size'] == len(data) and (rec['hash_bytes_hex'] == hashlib.md5(data).hexdigest())
sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
assert sha == r['zip_sha256']
out = {'status': 'PASS', 'database_rows_changed': changed, 'database_occurrences': occurrences, 'script_and_choice_occurrences': text_hits, 'cache_fields': cache_fields, 'cache_occurrences': cache_occ, 'cache_objects_changed': changed_objects, 'dictionary_rows': 299, 'dictionary_title_suffixes': 81, 'maximum_dictionary_line': 15, 'old_name_remaining': 0, 'zip_members': 179, 'sha256': sha, 'runtime_tested': False}
(B / 'independent_verification.json').write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
print(json.dumps(out, ensure_ascii=False, indent=2))
