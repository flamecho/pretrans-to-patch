from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv, io, json, hashlib, pathlib, shutil, zipfile, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
W = pathlib.Path(_ptp_config.value('input_70bb2c337d'))
BASE_BUILD = W / 'build_v021_20261211'
BUILD = W / 'build_v022_20261211'
PAY = BUILD / 'payload'
SRC = W / 'update'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = pathlib.Path(_ptp_config.value('input_103230e8b2'))
REPORT_DIR = pathlib.Path(_ptp_config.value('input_02c8203bd0'))
REPORT = REPORT_DIR / f'{GAME}_NS简中补丁验收_v0.1.5.md'
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.5_20261211_Atmosphere_SD根目录版.zip'
if BUILD.exists():
    raise SystemExit(f'build already exists: {BUILD}')
if ZIP.exists() or ZIP.with_suffix('.building').exists():
    raise SystemExit(f'artifact path already exists: {ZIP}')
shutil.copytree(BASE_BUILD, BUILD)
src_dict = SRC / 'Data/StreamingAssets/Setting/DICT.csv'
out_dict = PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv'

def read_csv(path: pathlib.Path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))
source_rows = read_csv(src_dict)
rows = read_csv(out_dict)
assert len(source_rows) == len(rows) == 299
assert all((len(r) == 5 for r in source_rows + rows))
assert [r[0] for r in source_rows] == [r[0] for r in rows]
restored = 0
for source, translated in zip(source_rows, rows):
    src_title = source[1]
    if '【' not in src_title:
        continue
    prefix, suffix = src_title.split('【', 1)
    suffix = '【' + suffix
    assert suffix.endswith('】') and suffix.count('【') == 1 and (suffix.count('】') == 1), (source[0], src_title)
    translated_prefix = translated[1].split('【', 1)[0]
    translated[1] = translated_prefix + suffix
    restored += 1
assert restored == 81, restored
buf = io.StringIO(newline='')
csv.writer(buf, lineterminator='\r\n').writerows(rows)
out_dict.write_bytes(b'\xef\xbb\xbf' + buf.getvalue().encode('utf-8'))
check = read_csv(out_dict)
assert check == rows
for source, translated in zip(source_rows, check):
    if '【' in source[1]:
        suffix = '【' + source[1].split('【', 1)[1]
        assert translated[1].endswith(suffix), (source[0], source[1], translated[1])
        assert translated[1].count('【') == translated[1].count('】') == 1
    assert ''.join(translated[2].splitlines()) == ''.join(read_csv(BASE_BUILD / 'payload/romfs/Data/StreamingAssets/Setting/DICT.csv')[[r[0] for r in read_csv(BASE_BUILD / 'payload/romfs/Data/StreamingAssets/Setting/DICT.csv')].index(translated[0])][2].splitlines())
max_line = max((len(line) for row in check[1:] for line in row[2].splitlines()))
assert max_line <= 15, max_line
wrapped_rows = sum(('\n' in row[2] or '\r' in row[2] for row in check[1:]))
assert len(check) == 299
for rel in ['Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat']:
    old = BASE_BUILD / 'payload/romfs' / rel
    new = PAY / 'romfs' / rel
    assert hashlib.sha256(old.read_bytes()).digest() == hashlib.sha256(new.read_bytes()).digest(), rel
manifest_path = PAY / 'patch-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
manifest['version'] = '0.1.5'
manifest['date'] = '2026-12-11'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'Restored complete glossary title suffixes 【编号】 from the original dictionary; retained v0.1.4 15-character glossary wrapping and the verified v0.1.3 Chart route-key fix.'
records = []
for fp in sorted((PAY / 'romfs').rglob('*')):
    if not fp.is_file():
        continue
    rel = fp.relative_to(PAY / 'romfs').as_posix()
    source_path = SRC / pathlib.PurePosixPath(rel)
    source_kind = 'v0.1.5 glossary title suffix restoration; v0.1.4 15-character wrapping' if rel == 'Data/StreamingAssets/Setting/DICT.csv' else 'v0.1.3 retained payload'
    records.append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': source_kind, 'source_sha256': hashlib.sha256(source_path.read_bytes()).hexdigest(), 'patch_sha256': hashlib.sha256(fp.read_bytes()).hexdigest(), 'source_bytes': source_path.stat().st_size, 'patch_bytes': fp.stat().st_size})
manifest['payload_files'] = records
manifest['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
install_path = PAY / '安装说明.txt'
install_path.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.5\n\n安装：将 ZIP 内的 `atmosphere` 文件夹复制到 microSD 卡根目录，运行路径为 `sd:/atmosphere/contents/{TITLE}/romfs/`。需安装 Title ID `{UPDATE}{_ptp_config.value('text_data_9705f01f1f')}", encoding='utf-8')
manifest['support_files'] = [{'path': fp.name, 'bytes': fp.stat().st_size, 'sha256': hashlib.sha256(fp.read_bytes()).hexdigest()} for fp in [PAY / 'FONT-LICENSE.txt', install_path]]
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
DEST.mkdir(parents=True, exist_ok=True)
building = ZIP.with_suffix('.building')
with zipfile.ZipFile(building, 'x') as z:
    for fp in [PAY / 'FONT-LICENSE.txt', manifest_path, install_path]:
        z.write(fp, fp.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for fp in sorted((PAY / 'romfs').rglob('*')):
        if not fp.is_file():
            continue
        rel = fp.relative_to(PAY / 'romfs').as_posix()
        arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
        comp = zipfile.ZIP_DEFLATED if fp.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
        z.write(fp, arc, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
building.replace(ZIP)
with zipfile.ZipFile(ZIP, 'r') as z:
    assert z.testzip() is None
    names = z.namelist()
    assert len(names) == len(set(names)) == 179, len(names)
    assert 'atmosphere/contents/01007FF023A0E000/romfs/Data/StreamingAssets/Setting/DICT.csv' in names
    assert all((name.startswith('atmosphere/contents/01007FF023A0E000/romfs/') or name in {'patch-manifest.json', '安装说明.txt', 'FONT-LICENSE.txt'} for name in names))
    shipped_dict = list(csv.reader(io.StringIO(z.read('atmosphere/contents/01007FF023A0E000/romfs/Data/StreamingAssets/Setting/DICT.csv').decode('utf-8-sig'), newline='')))
    assert shipped_dict == check
    shipped_manifest = json.loads(z.read('patch-manifest.json').decode('utf-8'))
    assert shipped_manifest['version'] == '0.1.5'
    for rec in shipped_manifest['payload_files']:
        data = z.read(rec['path'])
        assert hashlib.sha256(data).hexdigest() == rec['patch_sha256'], rec['path']
        assert len(data) == rec['patch_bytes'], rec['path']
sha = hashlib.sha256(ZIP.read_bytes()).hexdigest()
REPORT_DIR.mkdir(parents=True, exist_ok=True)
REPORT.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.5 验收\n\n- 补丁：`{ZIP}`\n- SHA-256：`{sha}`\n- Atmosphère SD 根目录路径：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_9172819cb6')}{max_line}{_ptp_config.value('text_data_7b8d815f04')}", encoding='utf-8')
progress = BUILD / 'progress.md'
progress.write_text(f"# v0.1.5 构建进度 · {GAME}{_ptp_config.value('text_data_c4a3bc45e2')}{sha}`。\n- [ ] 游戏或模拟器运行测试未执行。\n", encoding='utf-8')
print(f'DICT_TITLE_SUFFIXES_RESTORED={restored}')
print(f'DICT_ENTRIES={len(check) - 1}; WRAPPED_ENTRIES={wrapped_rows}; MAX_LINE={max_line}')
print(f'ZIP={ZIP}')
print(f'SHA256={sha}')
print(f'ZIP_BYTES={ZIP.stat().st_size}; MEMBERS=179')
print(f'REPORT={REPORT}')
print(f'PROGRESS={progress}')
