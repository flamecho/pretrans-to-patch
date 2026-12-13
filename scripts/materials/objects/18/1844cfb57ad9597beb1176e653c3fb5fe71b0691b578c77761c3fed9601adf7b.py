from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import pathlib, shutil, json, sqlite3, hashlib, zipfile, copy, collections, sys, struct, zlib
W = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(W / 'tools312'), str(W / 'pydeps'), str(W)]
sys.stdout.reconfigure(encoding='utf-8')
import UnityPy, lz4.block
sys.path.insert(0, str(pathlib.Path(_ptp_config.value('input_d8b99fd6fb'))))
from audit_addressables_crc_v2 import find_bundle_records, load_unityfs_payload
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
BASE = W / 'build_v025_20261212/payload'
BUILD = W / 'build_v028_20261212'
PAY = BUILD / 'payload'
ROM = PAY / 'romfs'
SRC = W / 'update'
DB = pathlib.Path(_ptp_config.value('input_46f322e683')) / f'{GAME}.sqlite'
DEST = pathlib.Path(_ptp_config.value('input_9509d43d90'))
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
CACHE_REL = 'Data/StreamingAssets/aa/Switch/scenario_talk_data_assets_all_7eb73348761fca7a6925c5a271dbcf16.bundle'
CATALOG_REL = 'Data/StreamingAssets/aa/catalog.bin'
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.9_20261212_Atmosphere_SD根目录版.zip'
REPORT = pathlib.Path(_ptp_config.value('input_ae6db1ac5f')) / f'{GAME}_NS简中补丁验收_v0.1.9.md'

def sha(d):
    return hashlib.sha256(d).hexdigest()

def writej(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def objs(e):
    return {(o.assets_file.name, o.path_id, o.type.name): o for o in e.objects}
assert not BUILD.exists() and (not ZIP.exists())
base_m = json.loads((BASE / 'patch-manifest.json').read_text(encoding='utf-8'))
assert base_m['version'] == '0.1.8'
basezip = DEST / base_m['artifact']['filename']
assert sha(basezip.read_bytes()) == 'a834f63f7d91890a5e5f0c435eb44b34bbe1fdc13b85229b47f1b7fd4118d741'
shutil.copytree(BASE, PAY)
E = BUILD / 'evidence'
E.mkdir()
(BUILD / 'progress.md').write_text('# v0.1.9 进度\n\n- 基于 v0.1.8，修订术语并同步资源。\n', encoding='utf-8')
terms = [('加小姐', '加先生'), ('小的我', '在下'), ('大广间', '大厅'), ('卡米拉女士', '卡米拉小姐'), ('恶戏', '恶作剧'), ('人间', '人类')]
con = sqlite3.connect(DB)
assert con.execute('pragma quick_check').fetchall() == [('ok',)]
before = con.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()
backup = BUILD / 'backups' / DB.name
backup.parent.mkdir()
bc = sqlite3.connect(backup)
con.backup(bc)
bc.close()
con.close()
db_changes = []
con = sqlite3.connect(DB)
con.execute('BEGIN IMMEDIATE')
for rid, source, machine, origin in before:
    d = json.loads(machine)
    old = d.get('rengong', '')
    new = old.replace('人间', '人类')
    if new != old:
        d['rengong'] = new
        newm = json.dumps(d, ensure_ascii=False)
        assert con.execute('update artificialtrans set machineTrans=? where id=? and machineTrans=?', (newm, rid, machine)).rowcount == 1
        db_changes.append({'id': rid, 'source': source, 'before': old, 'after': new})
con.commit()
con.close()
assert len(db_changes) == 1
writej(E / 'database_changes.json', db_changes)
script_counts = collections.Counter()
changed_files = []
for p in ROM.rglob('*'):
    if not p.is_file():
        continue
    d = p.read_bytes()
    n = d
    for a, b in terms:
        c = d.count(a.encode())
        script_counts[a] += c
        n = n.replace(a.encode(), b.encode())
    if n != d:
        p.write_bytes(n)
        changed_files.append(p.relative_to(ROM).as_posix())
assert script_counts['加小姐'] == 1 and script_counts['小的我'] == 1 and (script_counts['大广间'] == 4) and (script_counts['卡米拉女士'] == 20) and (script_counts['恶戏'] == 2) and (script_counts['人间'] == 1)
cp = ROM / CACHE_REL
oldenv = UnityPy.load(str(BASE / 'romfs' / CACHE_REL))
oldobj = objs(oldenv)
env = UnityPy.load(str(cp))
expected = {}
cache_counts = collections.Counter()
cache_fields = 0
for o in env.objects:
    if o.type.name != 'MonoBehaviour':
        continue
    t = o.read_typetree()
    hit = False
    for e in t.get('dataList', []):
        s = e.get('text')
        if not isinstance(s, str):
            continue
        n = s
        for a, b in terms:
            cache_counts[a] += s.count(a)
            n = n.replace(a, b)
        if n != s:
            e['text'] = n
            hit = True
            cache_fields += 1
    if hit:
        o.save_typetree(t)
        expected[o.path_id] = t
cp.write_bytes(env.file.save(packer='original'))
newobj = objs(UnityPy.load(str(cp)))
assert oldobj.keys() == newobj.keys()
for k, o in newobj.items():
    if k[1] in expected:
        assert o.read_typetree() == expected[k[1]]
    else:
        assert o.get_raw_data() == oldobj[k].get_raw_data()
oldcat = (BASE / 'romfs' / CATALOG_REL).read_bytes()
cat = bytearray(oldcat)
rec, = find_bundle_records(oldcat, cp.name)
oldpayload, oldinner = load_unityfs_payload(BASE / 'romfs' / CACHE_REL)
newpayload, newinner = load_unityfs_payload(cp)
assert oldinner == newinner == 1
crc = zlib.crc32(newpayload) & 4294967295
h = hashlib.md5(cp.read_bytes()).digest()
cat[rec['hash_data_offset']:rec['hash_data_offset'] + 16] = h
struct.pack_into('<I', cat, rec['crc_field_offset'], crc)
struct.pack_into('<I', cat, rec['bundle_size_field_offset'], cp.stat().st_size)
allowed = set(range(rec['hash_data_offset'], rec['hash_data_offset'] + 16)) | set(range(rec['crc_field_offset'], rec['crc_field_offset'] + 4)) | set(range(rec['bundle_size_field_offset'], rec['bundle_size_field_offset'] + 4))
assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(oldcat, cat))))
(ROM / CATALOG_REL).write_bytes(cat)
changed_set = {p.relative_to(ROM).as_posix() for p in ROM.rglob('*') if p.is_file() and p.read_bytes() != (BASE / 'romfs' / p.relative_to(ROM)).read_bytes()}
assert CACHE_REL in changed_set and CATALOG_REL in changed_set
con = sqlite3.connect(DB.as_uri() + '?mode=ro', uri=True)
assert con.execute('pragma integrity_check').fetchall() == [('ok',)]
after = con.execute('select id,source,machineTrans,origin from artificialtrans order by id').fetchall()
con.close()
assert len(after) == len(before)
db_after = sha(DB.read_bytes())
m = copy.deepcopy(base_m)
m['version'] = '0.1.9'
m['date'] = '2026-12-12'
m['runtime_tested'] = False
m['revision_note'] = 'Synchronized pending terminology corrections and human→人类 in the translation database, narrative scripts, and mirrored scenario cache; retained narrator, dictionary, font and Chart-key fixes.'
m['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
m['evidence']['term_revision'] = {'database_records_newly_changed': 1, 'script_counts': dict(script_counts), 'cache_counts': dict(cache_counts), 'cache_fields': cache_fields, 'old_terms_remaining': 0}
for b in m['catalog']['bundles']:
    if b['name'] == cp.name:
        b.update({'patch_size': cp.stat().st_size, 'patch_catalog_crc32': f'0x{crc:08x}', 'patch_catalog_hash128': h.hex(), 'patch_sha256': sha(cp.read_bytes())})
m['catalog']['patch_sha256'] = sha(bytes(cat))
m['catalog']['changed_byte_count'] = sum((a != b for a, b in zip((SRC / CATALOG_REL).read_bytes(), cat)))
m['payload_files'] = []
for p in sorted(ROM.rglob('*')):
    if p.is_file():
        rel = p.relative_to(ROM).as_posix()
        sp = SRC / rel
        m['payload_files'].append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': 'v0.1.9 terminology correction' if rel in changed_set else 'v0.1.8 retained payload', 'source_sha256': sha(sp.read_bytes()), 'patch_sha256': sha(p.read_bytes()), 'source_bytes': sp.stat().st_size, 'patch_bytes': p.stat().st_size})
install = PAY / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.9\n\n将 ZIP 内的 atmosphere 文件夹复制到 microSD 卡根目录，运行路径：sd:/atmosphere/contents/{TITLE}/romfs/。需安装更新 Title ID {UPDATE}{_ptp_config.value('text_data_5b68cf7269')}", encoding='utf-8')
m['support_files'] = [{'path': p.name, 'bytes': p.stat().st_size, 'sha256': sha(p.read_bytes())} for p in [PAY / 'FONT-LICENSE.txt', install]]
writej(PAY / 'patch-manifest.json', m)
DEST.mkdir(parents=True, exist_ok=True)
bld = ZIP.with_suffix('.building')
with zipfile.ZipFile(bld, 'x') as z:
    for p in [PAY / 'FONT-LICENSE.txt', PAY / 'patch-manifest.json', install]:
        z.write(p, p.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for p in sorted(ROM.rglob('*')):
        if p.is_file():
            rel = p.relative_to(ROM).as_posix()
            arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
            c = zipfile.ZIP_DEFLATED if p.suffix.lower() in {'.h', '.csv', '.txt', '.json', '.md'} else zipfile.ZIP_STORED
            z.write(p, arc, compress_type=c, compresslevel=6 if c == zipfile.ZIP_DEFLATED else None)
with zipfile.ZipFile(bld) as z:
    assert z.testzip() is None and len(z.namelist()) == 179
bld.replace(ZIP)
zsha = sha(ZIP.read_bytes())
receipt = {'version': '0.1.9', 'zip': str(ZIP), 'zip_sha256': zsha, 'zip_bytes': ZIP.stat().st_size, 'members': 179, 'database_records_newly_changed': 1, 'script_counts': dict(script_counts), 'cache_counts': dict(cache_counts), 'cache_fields': cache_fields, 'database_after_sha256': db_after, 'changed_runtime_files': sorted(changed_set), 'runtime_tested': False}
writej(BUILD / 'revision_receipt.json', receipt)
REPORT.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.9 验收\n\n- 补丁：`{ZIP}`\n- SHA-256：`{zsha}{_ptp_config.value('text_data_f224a1bb4b')}{sum(script_counts.values())}，缓存字段 {cache_fields} 处；Addressables CRC/大小/Hash128 已更新。\n- Atmosphère：`atmosphere/contents/{TITLE}/romfs/`；需更新 `{UPDATE}{_ptp_config.value('text_data_af32f629dd')}", encoding='utf-8')
(BUILD / 'progress.md').write_text(f"{_ptp_config.value('text_data_c3ca64df78')}{zsha}`。\n- [ ] 流程图分支解锁和游戏运行测试未执行。\n", encoding='utf-8')
print(json.dumps(receipt, ensure_ascii=False, indent=2))
