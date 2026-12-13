from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import sys, pathlib, json, re, csv, io, shutil, sqlite3, hashlib, zipfile, struct, zlib, copy, collections
W = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(W / 'tools312'), str(W / 'pydeps'), str(W)]
sys.stdout.reconfigure(encoding='utf-8', errors='strict')
import lz4.block, UnityPy
CASE_ROOT = pathlib.Path(_ptp_config.value('input_ec3b19582b'))
sys.path.insert(0, str(CASE_ROOT / 'sins-of-kaleido-ns-20261205/sources'))
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload, parse_catalog_header
from extract_project import invocation, unquote, SCRIPT_CALL
from PIL import ImageFont
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
BASE = W / 'build_v024_20261212/payload'
BUILD = W / 'build_v025_20261212'
PAY = BUILD / 'payload'
ROM = PAY / 'romfs'
SRC = W / 'update'
REVIEW = W / 'review_v025_narrator_20261212'
DB = pathlib.Path(_ptp_config.value('input_8b608d0e27')) / f'{GAME}.sqlite'
DEST = pathlib.Path(_ptp_config.value('input_0b96372dbe'))
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.8_20261212_Atmosphere_SD根目录版.zip'
REPORT = pathlib.Path(_ptp_config.value('input_193d8799ae')) / f'{GAME}_NS简中补丁验收_v0.1.8.md'
DETAIL = pathlib.Path(_ptp_config.value('input_193d8799ae')) / f'{GAME}_旁白人称校对_v0.1.8.md'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
CACHE_REL = 'Data/StreamingAssets/aa/Switch/scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle'
CATALOG_REL = 'Data/StreamingAssets/aa/catalog.bin'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write_json(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def read_csv(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')))

def objects(env):
    result = {}
    for obj in env.objects:
        key = (obj.assets_file.name, obj.path_id, obj.type.name)
        assert key not in result
        result[key] = obj
    return result

def dbrows(c):
    return c.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()

def flat(s):
    return re.sub('\\\\[\u3000 ]?', '', s)
fixes = json.loads((REVIEW / 'approved_corrections.json').read_text(encoding='utf-8'))
assert len(fixes) == 38 and sum((len(f['native_records']) for f in fixes)) == 40
assert not BUILD.exists() and (not ZIP.exists()) and (not ZIP.with_suffix('.building').exists())
manifest = json.loads((BASE / 'patch-manifest.json').read_text(encoding='utf-8'))
assert manifest['version'] == '0.1.7'
basezip = DEST / manifest['artifact']['filename']
assert sha(basezip.read_bytes()) == '8cd182a1c38ddf86f020470c175ddd9ee42d5c3abbd173bfc7313ff7a3f83a16'
shutil.copytree(BASE, PAY)
EVID = BUILD / 'evidence'
EVID.mkdir()
shutil.copy2(REVIEW / 'approved_corrections.json', BUILD / 'narrator_overrides.json')
shutil.copy2(REVIEW / '旁白人称校对明细.md', EVID / '旁白人称校对明细.md')
(BUILD / 'progress.md').write_text('# v0.1.8 进度\n\n- 已继承 v0.1.7；旁白校对 38 条译库记录已确认，正在写回。\n', encoding='utf-8')
db_before_sha = sha(DB.read_bytes())
con = sqlite3.connect(DB)
assert con.execute('pragma quick_check').fetchall() == [('ok',)]
before_rows = dbrows(con)
assert len(before_rows) == 28526
backup = BUILD / 'backups' / DB.name
backup.parent.mkdir()
bc = sqlite3.connect(backup)
con.backup(bc)
bc.close()
bc = sqlite3.connect(backup.as_uri() + '?mode=ro', uri=True)
assert dbrows(bc) == before_rows and bc.execute('pragma quick_check').fetchall() == [('ok',)]
bc.close()
con.close()
backup_sha = sha(backup.read_bytes())
before_by_id = {r[0]: r for r in before_rows}
db_changes = []
for f in fixes:
    rid = f['database_id']
    row = before_by_id[rid]
    assert row[1] == f['database_source']
    tr = json.loads(row[2])
    assert tr['rengong'] == f['before_translation'], rid
    expected = copy.deepcopy(tr)
    expected['rengong'] = f['after_translation']
    machine = json.dumps(expected, ensure_ascii=False)
    db_changes.append({'id': rid, 'before_machineTrans': row[2], 'after_machineTrans': machine, 'category': f['category'], 'reason': f['reason']})
write_json(EVID / 'database_changes.json', db_changes)
by_script = collections.defaultdict(list)
planned = {}
for f in fixes:
    for record in f['native_records']:
        key = (record['script'], record['line'])
        assert key not in planned
        planned[key] = record
        by_script[record['script']].append(record)
script_changes = []
for script, records in by_script.items():
    path = ROM / 'Data/StreamingAssets/Script' / f'{script}.h'
    raw = path.read_bytes()
    text = raw.decode('utf-8-sig')
    lines = text.splitlines(keepends=True)
    for rec in records:
        index = rec['line'] - 1
        line = lines[index]
        call = invocation(line, SCRIPT_CALL)
        assert call is not None
        _, args = call
        assert unquote(args[-1]) == rec['before_body']
        quoted = '"' + rec['before_body'] + '"'
        assert line.count(quoted) == 1
        assert '"' not in rec['after_body']
        replacement = line.replace(quoted, '"' + rec['after_body'] + '"', 1)
        assert invocation(replacement, SCRIPT_CALL)[1][:-1] == args[:-1]
        assert re.findall('[&$\\\\]', rec['before_body']) == re.findall('[&$\\\\]', rec['after_body'])
        lines[index] = replacement
        script_changes.append(rec)
    out = (b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + ''.join(lines).encode('utf-8')
    path.write_bytes(out)
    check = path.read_text(encoding='utf-8-sig').splitlines()
    for rec in records:
        assert unquote(invocation(check[rec['line'] - 1], SCRIPT_CALL)[1][-1]) == rec['after_body']
    assert len(check) == len(text.splitlines())
assert len(script_changes) == 40
mapping = json.loads((W / 'build_v011_20261211/cache_map.json').read_text(encoding='utf-8'))
map_by_key = {(r['script'], r['line']): r for r in mapping}
cachepath = ROM / CACHE_REL
original_env = UnityPy.load(str(BASE / 'romfs' / CACHE_REL))
orig_objects = objects(original_env)
env = UnityPy.load(str(cachepath))
by_object = collections.defaultdict(list)
for key, rec in planned.items():
    m = map_by_key[key]
    by_object[m['path_id']].append((m, rec))
expected_objects = {}
cache_changes = []
for obj in env.objects:
    if obj.path_id not in by_object:
        continue
    tree = obj.read_typetree()
    for m, rec in by_object[obj.path_id]:
        entry = tree['dataList'][m['cache_index']]
        assert entry['text'] == rec['before_body'], (m, entry['text'])
        entry['text'] = rec['after_body']
        cache_changes.append({'path_id': obj.path_id, 'cache_index': m['cache_index'], 'script': rec['script'], 'line': rec['line']})
    obj.save_typetree(tree)
    expected_objects[obj.path_id] = tree
assert len(cache_changes) == 40
cachepath.write_bytes(env.file.save(packer='original'))
parsed = objects(UnityPy.load(str(cachepath)))
assert parsed.keys() == orig_objects.keys()
for key, obj in parsed.items():
    if key[1] in expected_objects:
        assert obj.read_typetree() == expected_objects[key[1]], key
    else:
        assert obj.get_raw_data() == orig_objects[key].get_raw_data(), key
oldcat = (BASE / 'romfs' / CATALOG_REL).read_bytes()
newcat = bytearray(oldcat)
rec, = find_bundle_records(oldcat, cachepath.name)
oldpayload, oldinner = load_unityfs_payload(BASE / 'romfs' / CACHE_REL)
newpayload, newinner = load_unityfs_payload(cachepath)
assert oldinner == newinner == 1
assert rec['catalog_crc32'] == zlib.crc32(oldpayload) & 4294967295
assert rec['catalog_bundle_size'] == (BASE / 'romfs' / CACHE_REL).stat().st_size
assert rec['hash_bytes_hex'] == hashlib.md5((BASE / 'romfs' / CACHE_REL).read_bytes()).hexdigest()
crc = zlib.crc32(newpayload) & 4294967295
hash128 = hashlib.md5(cachepath.read_bytes()).digest()
newcat[rec['hash_data_offset']:rec['hash_data_offset'] + 16] = hash128
struct.pack_into('<I', newcat, rec['crc_field_offset'], crc)
struct.pack_into('<I', newcat, rec['bundle_size_field_offset'], cachepath.stat().st_size)
allowed = set(range(rec['hash_data_offset'], rec['hash_data_offset'] + 16)) | set(range(rec['crc_field_offset'], rec['crc_field_offset'] + 4)) | set(range(rec['bundle_size_field_offset'], rec['bundle_size_field_offset'] + 4))
assert len(newcat) == len(oldcat) and all((a == b or i in allowed for i, (a, b) in enumerate(zip(oldcat, newcat))))
assert parse_catalog_header(bytes(newcat)) == parse_catalog_header(oldcat)
(ROM / CATALOG_REL).write_bytes(newcat)
rr, = find_bundle_records(bytes(newcat), cachepath.name)
assert rr['catalog_crc32'] == crc and rr['catalog_bundle_size'] == cachepath.stat().st_size and (rr['hash_bytes_hex'] == hash128.hex())
required = {ord(c) for f in fixes for r in f['native_records'] for c in r['after_body'] if not c.isspace() and c not in '$\\'}
font_checks = []
for point in (38, 40):
    tr = json.loads((W / f'build_v011_20261211/fonts/font-{point}.json').read_text(encoding='utf-8'))
    cp = {r['m_Unicode'] for r in tr['m_CharacterTable']}
    missing = sorted(required - cp)
    assert not missing, missing
    font_checks.append({'point': point, 'required_characters': len(required), 'missing': missing})
font = ImageFont.truetype(_ptp_config.value('input_a6952d15c1'), 45)

def width(text):
    text = re.sub('\\$([^$]*)\\$', '\\1', text).replace('&', '国国国国国')
    return font.getlength(text) - max(0, len(text) - 1) * 45 * 0.028
layout = []
for f in fixes:
    for r in f['native_records']:
        widths = [round(width(t), 2) for t in r['after_body'].split('\\')]
        assert max(widths) <= 1150 and len(widths) <= 3
        layout.append({'script': r['script'], 'line': r['line'], 'widths': widths, 'maxwidth': 1150.0, 'soft_breaks_retained': True})
write_json(EVID / 'layout_checks.json', layout)
write_json(EVID / 'glyph_checks.json', font_checks)
for rel in ('Data/StreamingAssets/Setting/DICT.csv', 'Data/StreamingAssets/Setting/CHOICE.csv', 'Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat'):
    assert (ROM / rel).read_bytes() == (BASE / 'romfs' / rel).read_bytes(), rel
dictionary = read_csv((ROM / 'Data/StreamingAssets/Setting/DICT.csv').read_bytes())
assert len(dictionary) == 299
assert all((len(line) <= 15 for row in dictionary for line in row[2].splitlines()))
assert not any((row[2].startswith('】') for row in dictionary))
assert sum(('【' in row[1] for row in dictionary)) == 81
for row in dictionary:
    if '【' in row[1]:
        assert row[1] == row[4] and row[1].endswith('】')
allowed_files = {f'Data/StreamingAssets/Script/{script}.h' for script in by_script} | {CACHE_REL, CATALOG_REL}
changed_files = {p.relative_to(ROM).as_posix() for p in ROM.rglob('*') if p.is_file() and p.read_bytes() != (BASE / 'romfs' / p.relative_to(ROM)).read_bytes()}
assert changed_files == allowed_files
for p in ROM.rglob('*'):
    if p.is_file():
        assert '阿列克'.encode() not in p.read_bytes() and '阿列克'.encode('utf-16-le') not in p.read_bytes(), p
for p in (ROM / 'Data/StreamingAssets/aa/Switch').glob('*.bundle'):
    payload, _ = load_unityfs_payload(p)
    assert '阿列克'.encode() not in payload and '阿列克'.encode('utf-16-le') not in payload, p
c = sqlite3.connect(DB)
try:
    c.execute('BEGIN IMMEDIATE')
    assert dbrows(c) == before_rows, 'database changed while building'
    for change in db_changes:
        cur = c.execute('update artificialtrans set machineTrans=? where id=? and machineTrans=?', (change['after_machineTrans'], change['id'], change['before_machineTrans']))
        assert cur.rowcount == 1, change['id']
    c.commit()
except BaseException:
    c.rollback()
    raise
finally:
    c.close()
c = sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True)
assert c.execute('pragma integrity_check').fetchall() == [('ok',)]
after_rows = dbrows(c)
c.close()
byid = {r['id']: r for r in db_changes}
for old, row in zip(before_rows, after_rows):
    assert row[0] == old[0] and row[1] == old[1] and (row[3] == old[3])
    assert row[2] == (byid[row[0]]['after_machineTrans'] if row[0] in byid else old[2])
    assert '阿列克' not in (row[2] or '')
db_after_sha = sha(DB.read_bytes())
manifest = copy.deepcopy(manifest)
manifest['version'] = '0.1.8'
manifest['date'] = '2026-12-12'
manifest['runtime_tested'] = False
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
manifest['revision_note'] = 'Reviewed narration against Japanese and adjacent dialogue: 38 database records, 40 native messages corrected for narrator self-reference, narrative address and character pronouns; scripts and mirrored cache updated together.'
counts = dict(collections.Counter((f['category'] for f in fixes)))
manifest['evidence']['narrator_revision'] = {'database_records': 38, 'native_messages': 40, 'categories': counts, 'cache_objects': len(expected_objects), 'scope': 'Narrative-person audit; not a full literary proofreading of all dialogue', 'glyph_checks': font_checks, 'layout_pending': 0, 'runtime_tested': False}
cm = manifest['catalog']
cm['patch_sha256'] = sha(bytes(newcat))
cm['changed_byte_count'] = sum((a != b for a, b in zip((SRC / CATALOG_REL).read_bytes(), newcat)))
for bundle in cm['bundles']:
    if bundle['name'] == cachepath.name:
        bundle.update({'patch_size': cachepath.stat().st_size, 'patch_catalog_crc32': f'0x{crc:08x}', 'patch_catalog_hash128': hash128.hex(), 'patch_sha256': sha(cachepath.read_bytes()), 'unityfs_inner_files': newinner})
manifest['payload_files'] = []
for p in sorted(ROM.rglob('*')):
    if not p.is_file():
        continue
    rel = p.relative_to(ROM).as_posix()
    sp = SRC / pathlib.PurePosixPath(rel)
    manifest['payload_files'].append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': 'v0.1.8 narrator person review' if rel in changed_files else 'v0.1.7 retained payload', 'source_sha256': sha(sp.read_bytes()), 'patch_sha256': sha(p.read_bytes()), 'source_bytes': sp.stat().st_size, 'patch_bytes': p.stat().st_size})
assert len(manifest['payload_files']) == 176
install = PAY / '安装说明.txt'
install.write_text(f"{_ptp_config.value('text_data_8bc33cf158')}{TITLE}/romfs/。需安装更新 Title ID {UPDATE}{_ptp_config.value('text_data_339a790814')}", encoding='utf-8')
manifest['support_files'] = [{'path': p.name, 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in (PAY / 'FONT-LICENSE.txt', install)]
write_json(PAY / 'patch-manifest.json', manifest)
building = ZIP.with_suffix('.building')
with zipfile.ZipFile(building, 'x') as z:
    for p in (PAY / 'FONT-LICENSE.txt', PAY / 'patch-manifest.json', install):
        z.write(p, p.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for p in sorted(ROM.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(ROM).as_posix()
        arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
        comp = zipfile.ZIP_DEFLATED if p.suffix.lower() in {'.h', '.csv', '.txt', '.json', '.md'} else zipfile.ZIP_STORED
        z.write(p, arc, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
with zipfile.ZipFile(building) as z:
    assert z.testzip() is None
    names = z.namelist()
    assert len(names) == len(set(names)) == 179
    shipped = json.loads(z.read('patch-manifest.json').decode('utf-8'))
    assert shipped['version'] == '0.1.8'
    assert {r['path'] for r in shipped['payload_files']} | {r['path'] for r in shipped['support_files']} | {'patch-manifest.json'} == set(names)
    for r in shipped['payload_files']:
        raw = z.read(r['path'])
        assert len(raw) == r['patch_bytes'] and sha(raw) == r['patch_sha256']
    for r in shipped['support_files']:
        raw = z.read(r['path'])
        assert len(raw) == r['bytes'] and sha(raw) == r['sha256']
    cache = objects(UnityPy.load(z.read(f'atmosphere/contents/{TITLE}/romfs/{CACHE_REL}')))
    assert cache.keys() == parsed.keys()
    for key in cache:
        assert cache[key].get_raw_data() == parsed[key].get_raw_data()
building.replace(ZIP)
zip_sha = sha(ZIP.read_bytes())
receipt = {'version': '0.1.8', 'zip': str(ZIP), 'zip_sha256': zip_sha, 'zip_bytes': ZIP.stat().st_size, 'members': 179, 'database': str(DB), 'database_backup': str(backup), 'database_before_sha256': db_before_sha, 'database_backup_sha256': backup_sha, 'database_after_sha256': db_after_sha, 'database_records_changed': 38, 'native_messages_changed': 40, 'script_files_changed': len(by_script), 'cache_objects_changed': len(expected_objects), 'categories': counts, 'max_measured_line_width': max((max(r['widths']) for r in layout)), 'runtime_tested': False, 'changed_runtime_files': sorted(changed_files)}
write_json(BUILD / 'revision_receipt.json', receipt)
write_json(EVID / 'cache_changes.json', cache_changes)
shutil.copy2(REVIEW / '旁白人称校对明细.md', DETAIL)
REPORT.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.8 验收\n\n- 补丁：`{ZIP}`\n- SHA-256：`{zip_sha}`\n- Atmosphère 路径：`atmosphere/contents/{TITLE}/romfs/`；需更新 `{UPDATE}{_ptp_config.value('text_data_f4ccda7814')}{len(expected_objects)}{_ptp_config.value('text_data_f90a4f6dd8')}{backup}`。\n- 译库 SHA-256：修改前 `{db_before_sha}`；备份 `{backup_sha}`；修改后 `{db_after_sha}`。\n- 字体与排版：现有 38/40 号原生字库覆盖修订文字，原软换行与控制码保留；修订行最大测量宽度 {receipt['max_measured_line_width']}{_ptp_config.value('text_data_5f67fd3f03')}{DETAIL}`。\n- 运行测试：未启动游戏或模拟器。\n", encoding='utf-8')
(BUILD / 'progress.md').write_text(f"{_ptp_config.value('text_data_234160d01b')}{len(by_script)} 本剧情脚本并同步 {len(expected_objects)}{_ptp_config.value('text_data_486ef67000')}{zip_sha}`。\n- [ ] 游戏或模拟器运行测试未执行。\n", encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False, indent=2), flush=True)
