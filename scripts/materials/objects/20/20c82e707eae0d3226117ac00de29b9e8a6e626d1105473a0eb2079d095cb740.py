from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import sys, pathlib, json, re, csv, io, shutil, sqlite3, hashlib, zipfile, struct, zlib, copy, collections
W = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(W / 'tools312'), str(W / 'pydeps'), str(W)]
sys.stdout.reconfigure(encoding='utf-8', errors='strict')
import lz4.block
import UnityPy
CASES = pathlib.Path(_ptp_config.value('input_425f981193'))
sys.path.insert(0, str(CASES / 'sins-of-kaleido-ns-20261205/sources'))
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload, parse_catalog_header
from extract_project import invocation, unquote, SCRIPT_CALL, REWORD_CALL
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
BASE = W / 'build_v023_20261212/payload'
BUILD = W / 'build_v024_20261212'
PAY = BUILD / 'payload'
ROM = PAY / 'romfs'
SRC = W / 'update'
DB = pathlib.Path(_ptp_config.value('input_700d378b9b')) / f'{GAME}.sqlite'
DEST = pathlib.Path(_ptp_config.value('input_3be1c1dc17'))
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.7_20261212_Atmosphere_SD根目录版.zip'
REPORT = pathlib.Path(_ptp_config.value('input_21609f2a27')) / f'{GAME}_NS简中补丁验收_v0.1.7.md'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
CACHE_REL = 'Data/StreamingAssets/aa/Switch/scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle'
CATALOG_REL = 'Data/StreamingAssets/aa/catalog.bin'
OLD, NEW = ('阿列克', '亚历克')
old8, new8 = (OLD.encode('utf-8'), NEW.encode('utf-8'))
assert len(old8) == len(new8) == 9

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def read_csv(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')))

def objects(env):
    ans = {}
    for obj in env.objects:
        key = (obj.assets_file.name, obj.path_id, obj.type.name)
        assert key not in ans
        ans[key] = obj
    return ans
assert not BUILD.exists(), BUILD
assert not ZIP.exists() and (not ZIP.with_suffix('.building').exists()), ZIP
base_manifest = json.loads((BASE / 'patch-manifest.json').read_text(encoding='utf-8'))
assert base_manifest['version'] == '0.1.6'
base_zip = DEST / base_manifest['artifact']['filename']
assert sha(base_zip.read_bytes()) == '57732772fad75e251c57081143f23a0202e56057c65d88ca6e6ef03fbbca4d3b'
shutil.copytree(BASE, PAY)
EVID = BUILD / 'evidence'
EVID.mkdir()
(BUILD / 'progress.md').write_text('# v0.1.7 进度\n\n- 已继承 v0.1.6；正在统一昵称并同步译库。\n', encoding='utf-8')
db_before_sha = sha(DB.read_bytes())
con = sqlite3.connect(DB)
assert con.execute('pragma quick_check').fetchall() == [('ok',)]
before_rows = con.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()
assert len(before_rows) == 28526
backup = BUILD / 'backups' / DB.name
backup.parent.mkdir()
backup_con = sqlite3.connect(backup)
con.backup(backup_con)
backup_con.close()
backup_verify = sqlite3.connect(backup.as_uri() + '?mode=ro', uri=True)
assert backup_verify.execute('pragma quick_check').fetchall() == [('ok',)]
assert backup_verify.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall() == before_rows
backup_verify.close()
backup_sha = sha(backup.read_bytes())
planned_db = []
for rid, source, machine, origin in before_rows:
    if not machine or OLD not in machine:
        continue
    data = json.loads(machine)
    assert isinstance(data.get('rengong'), str) and OLD in data['rengong']
    assert all((not isinstance(v, str) or OLD not in v for k, v in data.items() if k != 'rengong'))
    new_machine = machine.replace(OLD, NEW)
    expected = dict(data)
    expected['rengong'] = data['rengong'].replace(OLD, NEW)
    assert json.loads(new_machine) == expected
    planned_db.append({'id': rid, 'before_machineTrans': machine, 'after_machineTrans': new_machine, 'occurrences': data['rengong'].count(OLD)})
assert len(planned_db) == 807
assert sum((x['occurrences'] for x in planned_db)) == 810
con.close()
write_json(EVID / 'database_changes.json', planned_db)
script_changes = []
for path in sorted((ROM / 'Data/StreamingAssets/Script').glob('*.h')):
    raw = path.read_bytes()
    if old8 not in raw:
        continue
    text = raw.decode('utf-8-sig')
    for line_no, line in enumerate(text.splitlines(), 1):
        if OLD not in line:
            continue
        parsed = invocation(line, SCRIPT_CALL) or invocation(line, REWORD_CALL)
        assert parsed is not None, (path.name, line_no)
        _, args = parsed
        body = unquote(args[-1])
        assert body.count(OLD) == line.count(OLD), (path.name, line_no)
        after_line = line.replace(OLD, NEW)
        assert line.count('\\') == after_line.count('\\')
        script_changes.append({'script': path.stem, 'line': line_no, 'occurrences': body.count(OLD), 'before_body': body, 'after_body': body.replace(OLD, NEW)})
    changed = raw.replace(old8, new8)
    assert len(changed) == len(raw)
    path.write_bytes(changed)
assert len(script_changes) == 822
assert sum((row['occurrences'] for row in script_changes)) == 825
script_files = len({row['script'] for row in script_changes})
choice_path = ROM / 'Data/StreamingAssets/Setting/CHOICE.csv'
choice_before = choice_path.read_bytes()
choice_rows = read_csv(choice_before)
choice_changes = []
for row_index, row in enumerate(choice_rows):
    for column, value in enumerate(row):
        if OLD in value:
            assert column in (2, 3, 4, 5), (row_index, column)
            choice_changes.append({'row': row_index, 'column': column, 'before': value, 'after': value.replace(OLD, NEW), 'occurrences': value.count(OLD)})
assert len(choice_changes) == 7 and sum((row['occurrences'] for row in choice_changes)) == 7
choice_path.write_bytes(choice_before.replace(old8, new8))
assert read_csv(choice_path.read_bytes()) == [[c.replace(OLD, NEW) if i in (2, 3, 4, 5) else c for i, c in enumerate(row)] for row in choice_rows]
cache_path = ROM / CACHE_REL
old_env = UnityPy.load(str(BASE / 'romfs' / CACHE_REL))
old_objects = objects(old_env)
cache_env = UnityPy.load(str(cache_path))
cache_before = {}
cache_expected = {}
cache_fields = []
for obj in cache_env.objects:
    if obj.type.name != 'MonoBehaviour':
        continue
    tree = obj.read_typetree()
    before = copy.deepcopy(tree)
    for index, entry in enumerate(tree.get('dataList', [])):
        value = entry.get('text')
        if not isinstance(value, str) or OLD not in value:
            continue
        entry['text'] = value.replace(OLD, NEW)
        cache_fields.append({'path_id': obj.path_id, 'script': tree['m_Name'], 'cache_index': index, 'occurrences': value.count(OLD)})
    if tree != before:
        obj.save_typetree(tree)
        cache_before[obj.path_id] = before
        cache_expected[obj.path_id] = tree
assert len(cache_fields) == 820 and sum((r['occurrences'] for r in cache_fields)) == 823
assert len(cache_expected) == 87
cache_path.write_bytes(cache_env.file.save(packer='original'))
new_env = UnityPy.load(str(cache_path))
new_objects = objects(new_env)
assert old_objects.keys() == new_objects.keys()
for key, obj in new_objects.items():
    if key[1] in cache_expected:
        assert obj.read_typetree() == cache_expected[key[1]], key
    else:
        assert obj.get_raw_data() == old_objects[key].get_raw_data(), key
mapping = json.loads((W / 'build_v011_20261211/cache_map.json').read_text(encoding='utf-8'))
cache_map = {(r['path_id'], r['cache_index']): r for r in mapping}
script_by_key = {(r['script'], r['line']): r for r in script_changes}
for field in cache_fields:
    native = cache_map[field['path_id'], field['cache_index']]
    planned = script_by_key[native['script'], native['line']]
    assert cache_expected[field['path_id']]['dataList'][field['cache_index']]['text'] == planned['after_body']
    assert cache_before[field['path_id']]['dataList'][field['cache_index']]['text'] == planned['before_body']
catalog_before = (BASE / 'romfs' / CATALOG_REL).read_bytes()
catalog = bytearray(catalog_before)
rec, = find_bundle_records(catalog_before, cache_path.name)
old_payload, old_inner = load_unityfs_payload(BASE / 'romfs' / CACHE_REL)
new_payload, new_inner = load_unityfs_payload(cache_path)
assert new_inner == old_inner == 1
assert rec['catalog_bundle_size'] == (BASE / 'romfs' / CACHE_REL).stat().st_size
assert rec['catalog_crc32'] == zlib.crc32(old_payload) & 4294967295
assert rec['hash_bytes_hex'] == hashlib.md5((BASE / 'romfs' / CACHE_REL).read_bytes()).hexdigest()
bundle_crc = zlib.crc32(new_payload) & 4294967295
bundle_hash128 = hashlib.md5(cache_path.read_bytes()).digest()
catalog[rec['hash_data_offset']:rec['hash_data_offset'] + 16] = bundle_hash128
struct.pack_into('<I', catalog, rec['crc_field_offset'], bundle_crc)
struct.pack_into('<I', catalog, rec['bundle_size_field_offset'], cache_path.stat().st_size)
allowed = set(range(rec['hash_data_offset'], rec['hash_data_offset'] + 16)) | set(range(rec['crc_field_offset'], rec['crc_field_offset'] + 4)) | set(range(rec['bundle_size_field_offset'], rec['bundle_size_field_offset'] + 4))
assert len(catalog) == len(catalog_before)
assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(catalog_before, catalog))))
assert parse_catalog_header(bytes(catalog)) == parse_catalog_header(catalog_before)
(ROM / CATALOG_REL).write_bytes(catalog)
readback_rec, = find_bundle_records(bytes(catalog), cache_path.name)
assert readback_rec['catalog_crc32'] == bundle_crc
assert readback_rec['catalog_bundle_size'] == cache_path.stat().st_size
assert readback_rec['hash_bytes_hex'] == bundle_hash128.hex()
font_checks = []
for point in (38, 40):
    path = W / f'build_v011_20261211/fonts/font-{point}.json'
    tree = json.loads(path.read_text(encoding='utf-8'))
    characters = {row['m_Unicode']: row['m_GlyphIndex'] for row in tree['m_CharacterTable']}
    glyphs = {row['m_Index']: row for row in tree['m_GlyphTable']}
    advances = {c: glyphs[characters[ord(c)]]['m_Metrics']['m_HorizontalAdvance'] for c in OLD + NEW}
    assert all((v == float(point) for v in advances.values()))
    font_checks.append({'point': point, 'advances': advances, 'missing': []})
dict_rel = 'Data/StreamingAssets/Setting/DICT.csv'
assert (ROM / dict_rel).read_bytes() == (BASE / 'romfs' / dict_rel).read_bytes()
dictionary = read_csv((ROM / dict_rel).read_bytes())
assert len(dictionary) == 299 and all((len(row) == 5 for row in dictionary))
assert all((len(line) <= 15 for row in dictionary for line in row[2].splitlines()))
assert all((not row[2].startswith('】') for row in dictionary))
source_dict = read_csv((SRC / dict_rel).read_bytes())
assert sum(('【' in r[1] for r in source_dict)) == 81
for row, source in zip(dictionary, source_dict):
    if '【' in source[1]:
        suffix = '【' + source[1].split('【', 1)[1]
        assert row[1].endswith(suffix) and row[4].endswith(suffix)
for rel in ('Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat'):
    assert (ROM / rel).read_bytes() == (BASE / 'romfs' / rel).read_bytes()
allowed_files = {f'Data/StreamingAssets/Script/{s}.h' for s in {r['script'] for r in script_changes}} | {'Data/StreamingAssets/Setting/CHOICE.csv', CACHE_REL, CATALOG_REL}
actual_files = {p.relative_to(ROM).as_posix() for p in ROM.rglob('*') if p.is_file() and p.read_bytes() != (BASE / 'romfs' / p.relative_to(ROM)).read_bytes()}
assert actual_files == allowed_files
for fp in ROM.rglob('*'):
    if not fp.is_file():
        continue
    raw = fp.read_bytes()
    assert old8 not in raw and OLD.encode('utf-16-le') not in raw, fp
for fp in (ROM / 'Data/StreamingAssets/aa/Switch').glob('*.bundle'):
    raw_payload, _ = load_unityfs_payload(fp)
    assert old8 not in raw_payload and OLD.encode('utf-16-le') not in raw_payload, fp
write_json(BUILD / 'terminology_override.json', {'term_before': OLD, 'term_after': NEW, 'reason': 'user requested nickname standardization', 'database': str(DB), 'database_changed_rows': 807, 'database_occurrences': 810, 'patch_scripts_occurrences': 825, 'patch_choices_occurrences': 7, 'cache_occurrences': 823})
write_json(EVID / 'script_changes.json', script_changes)
write_json(EVID / 'choice_changes.json', choice_changes)
write_json(EVID / 'cache_changes.json', cache_fields)
con = sqlite3.connect(DB)
try:
    con.execute('BEGIN IMMEDIATE')
    current = con.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()
    assert current == before_rows, 'database changed during build'
    for row in planned_db:
        cur = con.execute('update artificialtrans set machineTrans=? where id=? and machineTrans=?', (row['after_machineTrans'], row['id'], row['before_machineTrans']))
        assert cur.rowcount == 1, row['id']
    con.commit()
except BaseException:
    con.rollback()
    raise
finally:
    con.close()
con = sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True)
assert con.execute('pragma integrity_check').fetchall() == [('ok',)]
after_rows = con.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()
con.close()
changes_by_id = {row['id']: row for row in planned_db}
assert len(after_rows) == len(before_rows)
for oldrow, row in zip(before_rows, after_rows):
    assert row[0] == oldrow[0] and row[1] == oldrow[1] and (row[3] == oldrow[3])
    assert row[2] == (changes_by_id[row[0]]['after_machineTrans'] if row[0] in changes_by_id else oldrow[2])
    assert OLD not in (row[2] or '')
db_after_sha = sha(DB.read_bytes())
manifest = copy.deepcopy(base_manifest)
manifest['version'] = '0.1.7'
manifest['date'] = '2026-12-12'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'Standardized nickname 阿列克 → 亚历克 in all narrative scripts, choices, and the mirrored scenario cache; glossary titles/wrapping and Chart lookup fixes retained.'
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
manifest['evidence']['terminology_revision'] = {'before': OLD, 'after': NEW, 'database_rows': 807, 'database_occurrences': 810, 'script_fields': 822, 'script_occurrences': 825, 'choice_fields': 7, 'cache_fields': 820, 'cache_occurrences': 823, 'cache_objects': 87, 'remaining_old_term': 0, 'glyph_coverage': font_checks}
catalog_meta = manifest['catalog']
catalog_meta['patch_sha256'] = sha(bytes(catalog))
catalog_meta['changed_byte_count'] = sum((a != b for a, b in zip((SRC / CATALOG_REL).read_bytes(), catalog)))
for bundle in catalog_meta['bundles']:
    if bundle['name'] == cache_path.name:
        bundle.update({'patch_size': cache_path.stat().st_size, 'patch_catalog_crc32': f'0x{bundle_crc:08x}', 'patch_catalog_hash128': bundle_hash128.hex(), 'patch_sha256': sha(cache_path.read_bytes()), 'unityfs_inner_files': new_inner})
records = []
for fp in sorted(ROM.rglob('*')):
    if not fp.is_file():
        continue
    rel = fp.relative_to(ROM).as_posix()
    source_path = SRC / pathlib.PurePosixPath(rel)
    records.append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': 'v0.1.7 nickname standardization' if rel in actual_files else 'v0.1.6 retained payload', 'source_sha256': sha(source_path.read_bytes()), 'patch_sha256': sha(fp.read_bytes()), 'source_bytes': source_path.stat().st_size, 'patch_bytes': fp.stat().st_size})
assert len(records) == 176
manifest['payload_files'] = records
install = PAY / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.7\n\n安装：将 ZIP 内的 atmosphere 文件夹复制到 microSD 卡根目录。运行路径：sd:/atmosphere/contents/{TITLE}/romfs/。需安装更新 Title ID {UPDATE}{_ptp_config.value('text_data_06cd77c682')}", encoding='utf-8')
manifest['support_files'] = [{'path': fp.name, 'bytes': fp.stat().st_size, 'sha256': sha(fp.read_bytes())} for fp in (PAY / 'FONT-LICENSE.txt', install)]
write_json(PAY / 'patch-manifest.json', manifest)
building = ZIP.with_suffix('.building')
with zipfile.ZipFile(building, 'x') as z:
    for fp in (PAY / 'FONT-LICENSE.txt', PAY / 'patch-manifest.json', install):
        z.write(fp, fp.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for fp in sorted(ROM.rglob('*')):
        if not fp.is_file():
            continue
        rel = fp.relative_to(ROM).as_posix()
        arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
        comp = zipfile.ZIP_DEFLATED if fp.suffix.lower() in {'.h', '.csv', '.txt', '.json', '.md'} else zipfile.ZIP_STORED
        z.write(fp, arc, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
with zipfile.ZipFile(building) as z:
    assert z.testzip() is None
    names = z.namelist()
    assert len(names) == len(set(names)) == 179
    assert all((n.startswith(f'atmosphere/contents/{TITLE}/romfs/') or n in {'patch-manifest.json', '安装说明.txt', 'FONT-LICENSE.txt'} for n in names))
    shipped = json.loads(z.read('patch-manifest.json').decode('utf-8'))
    for record in shipped['payload_files']:
        data = z.read(record['path'])
        assert len(data) == record['patch_bytes'] and sha(data) == record['patch_sha256'], record['path']
    for record in shipped['support_files']:
        data = z.read(record['path'])
        assert len(data) == record['bytes'] and sha(data) == record['sha256']
    cache_bytes = z.read(f'atmosphere/contents/{TITLE}/romfs/{CACHE_REL}')
    sealed_cache = objects(UnityPy.load(cache_bytes))
    assert sealed_cache.keys() == new_objects.keys()
    for key in sealed_cache:
        assert sealed_cache[key].get_raw_data() == new_objects[key].get_raw_data()
building.replace(ZIP)
zip_sha = sha(ZIP.read_bytes())
receipt = {'version': '0.1.7', 'zip': str(ZIP), 'zip_sha256': zip_sha, 'zip_bytes': ZIP.stat().st_size, 'members': 179, 'database': str(DB), 'database_backup': str(backup), 'database_before_sha256': db_before_sha, 'database_backup_sha256': backup_sha, 'database_after_sha256': db_after_sha, 'database_rows': 807, 'database_occurrences': 810, 'script_fields': 822, 'script_files': script_files, 'script_occurrences': 825, 'choice_fields': 7, 'cache_fields': 820, 'cache_occurrences': 823, 'cache_objects': 87, 'remaining_old_term': 0, 'runtime_tested': False, 'changed_runtime_files': sorted(actual_files), 'catalog_crc32': f'0x{bundle_crc:08x}', 'catalog_hash128': bundle_hash128.hex()}
write_json(BUILD / 'revision_receipt.json', receipt)
REPORT.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.7 验收\n\n- 补丁：`{ZIP}`\n- SHA-256：`{zip_sha}`\n- Atmosphère 路径：`atmosphere/contents/{TITLE}/romfs/`。需更新 `{UPDATE}{_ptp_config.value('text_data_d2f1642e9b')}{DB}` 的 `machineTrans.rengong` 译文；日文原文及其它列逐条保持一致；SQLite integrity_check 通过。\n- 译库备份：`{backup}`；修改前 SHA-256 `{db_before_sha}`；修改后 SHA-256 `{db_after_sha}{_ptp_config.value('text_data_c9ebed2d67')}", encoding='utf-8')
(BUILD / 'progress.md').write_text(f"{_ptp_config.value('text_data_9bf06c0671')}{zip_sha}`。\n- [ ] 游戏或模拟器运行测试未执行。\n", encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False, indent=2), flush=True)
