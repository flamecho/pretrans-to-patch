from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv, io, json, hashlib, pathlib, zipfile, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
W = pathlib.Path(_ptp_config.value('input_4c57c55bc6'))
BUILD = W / 'build_v022_20261211'
PAY = BUILD / 'payload'
BASE = W / 'build_v021_20261211' / 'payload'
SRC = W / 'update'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = pathlib.Path(_ptp_config.value('input_861179fd33'))
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.5_20261211_Atmosphere_SD根目录版.zip'
REPORT = pathlib.Path(_ptp_config.value('input_8689fd2f2e')) / f'{GAME}_NS简中补丁验收_v0.1.5.md'
README = pathlib.Path(_ptp_config.value('input_3606cd5b38'))

def read_csv(path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))

def write_csv(path, rows):
    buf = io.StringIO(newline='')
    csv.writer(buf, lineterminator='\r\n').writerows(rows)
    path.write_bytes(b'\xef\xbb\xbf' + buf.getvalue().encode('utf-8'))

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def read_csv_from_bytes(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')))
assert BUILD.exists() and PAY.exists() and ZIP.exists()
source_rows = read_csv(SRC / 'Data/StreamingAssets/Setting/DICT.csv')
base_rows = read_csv(BASE / 'romfs/Data/StreamingAssets/Setting/DICT.csv')
rows = read_csv(PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv')
assert len(source_rows) == len(base_rows) == len(rows) == 299
assert all((len(r) == 5 for r in source_rows + base_rows + rows))
assert [r[0] for r in source_rows] == [r[0] for r in base_rows] == [r[0] for r in rows]
for source, old, current in zip(source_rows, base_rows, rows):
    assert current[0] == old[0] == source[0]
    assert current[2:] == old[2:]
    if '【' in source[1]:
        suffix = '【' + source[1].split('【', 1)[1]
        assert current[1] == old[1].split('【', 1)[0] + suffix
    else:
        assert current[1] == old[1]
    assert ''.join(current[2].splitlines()) == ''.join(old[2].splitlines())
wrapped_entries = 0
for row in rows:
    body = ''.join(row[2].splitlines())
    wrapped = '\n'.join((body[i:i + 15] for i in range(0, len(body), 15)))
    if wrapped != row[2]:
        wrapped_entries += 1
    row[2] = wrapped
write_csv(PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv', rows)
check = read_csv(PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv')
assert check == rows
assert max((len(line) for row in check for line in row[2].splitlines())) <= 15
assert all((''.join(row[2].splitlines()) == ''.join(old[2].splitlines()) for row, old in zip(check, base_rows)))
assert all((max(map(len, row[2].splitlines()), default=0) <= 15 for row in check))
for rel in ['Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat']:
    assert sha256((BASE / 'romfs' / rel).read_bytes()) == sha256((PAY / 'romfs' / rel).read_bytes()), rel
manifest_path = PAY / 'patch-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
manifest['version'] = '0.1.5'
manifest['date'] = '2026-12-11'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'Restored all complete glossary title suffixes 【编号】 from the original dictionary and wrapped every one of its 299 body records to at most 15 characters; retained the verified Chart route-key fix.'
records = []
for fp in sorted((PAY / 'romfs').rglob('*')):
    if not fp.is_file():
        continue
    rel = fp.relative_to(PAY / 'romfs').as_posix()
    source_path = SRC / pathlib.PurePosixPath(rel)
    kind = 'v0.1.5 glossary title suffix restoration and 15-character wrapping' if rel == 'Data/StreamingAssets/Setting/DICT.csv' else 'v0.1.3 retained payload'
    records.append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': kind, 'source_sha256': sha256(source_path.read_bytes()), 'patch_sha256': sha256(fp.read_bytes()), 'source_bytes': source_path.stat().st_size, 'patch_bytes': fp.stat().st_size})
manifest['payload_files'] = records
manifest['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
install = PAY / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.5\n\n安装：将 ZIP 内的 `atmosphere` 文件夹复制到 microSD 卡根目录，运行路径为 `sd:/atmosphere/contents/{TITLE}/romfs/`。需安装 Title ID `{UPDATE}{_ptp_config.value('text_data_98c834d753')}", encoding='utf-8')
manifest['support_files'] = [{'path': fp.name, 'bytes': fp.stat().st_size, 'sha256': sha256(fp.read_bytes())} for fp in [PAY / 'FONT-LICENSE.txt', install]]
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
building = ZIP.with_suffix('.building')
if building.exists():
    raise SystemExit(f'stale building archive exists: {building}')
with zipfile.ZipFile(building, 'x') as z:
    for fp in [PAY / 'FONT-LICENSE.txt', manifest_path, install]:
        z.write(fp, fp.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for fp in sorted((PAY / 'romfs').rglob('*')):
        if not fp.is_file():
            continue
        rel = fp.relative_to(PAY / 'romfs').as_posix()
        arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
        comp = zipfile.ZIP_DEFLATED if fp.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
        z.write(fp, arc, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
with zipfile.ZipFile(building, 'r') as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist())) == 179
    shipped = read_csv_from_bytes(z.read(f'atmosphere/contents/{TITLE}/romfs/Data/StreamingAssets/Setting/DICT.csv'))
    assert shipped == check
    shipped_manifest = json.loads(z.read('patch-manifest.json').decode('utf-8'))
    assert shipped_manifest['version'] == '0.1.5'
    for rec in shipped_manifest['payload_files']:
        data = z.read(rec['path'])
        assert len(data) == rec['patch_bytes'] and sha256(data) == rec['patch_sha256']
building.replace(ZIP)
zip_sha = sha256(ZIP.read_bytes())
REPORT.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.5 验收\n\n- 补丁：`{ZIP}`\n- SHA-256：`{zip_sha}`\n- Atmosphère SD 根目录路径：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_63f09626e7')}{max((len(line) for row in check for line in row[2].splitlines()))}{_ptp_config.value('text_data_1299927194')}", encoding='utf-8')
progress = BUILD / 'progress.md'
progress.write_text(f"# v0.1.5 构建进度 · {GAME}{_ptp_config.value('text_data_25438ae994')}{zip_sha}`。\n- [ ] 游戏或模拟器运行测试未执行。\n", encoding='utf-8')
notes = README.read_text(encoding='utf-8')
notes = notes.replace('298 entries', '299 entries').replace('The 298 glossary bodies', 'All 299 glossary bodies')
notes = notes.replace('43a9fa5fb2ebca582ecab7072c98975d5c3711afb80386a16f4247405a1e540a', zip_sha)
notes = notes.replace("- The 299 glossary bodies retain v0.1.4's maximum 15-character line wrapping;\n  removing inserted line breaks restores every body exactly.", '- All 299 glossary bodies use maximum 15-character line wrapping; removing\n  inserted line breaks restores every body exactly. The CSV has no header row,\n  so the first entry `0100` must also be wrapped.')
README.write_text(notes, encoding='utf-8', newline='\n')
print(f'TITLE_SUFFIXES=81; DICT_ENTRIES=299; WRAPPED_ENTRIES={wrapped_entries}; MAX_LINE=15')
print(f'ZIP={ZIP}\nSHA256={zip_sha}\nBYTES={ZIP.stat().st_size}; MEMBERS=179')
print(f'REPORT={REPORT}\nPROGRESS={progress}\nCASE={README}')
