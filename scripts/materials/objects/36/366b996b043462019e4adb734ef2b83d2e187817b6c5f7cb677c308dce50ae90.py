from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv, io, json, hashlib, pathlib, shutil, zipfile, sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
W = pathlib.Path(_ptp_config.value('input_44c8615989'))
BASE = W / 'build_v022_20261211' / 'payload'
BUILD = W / 'build_v023_20261212'
PAY = BUILD / 'payload'
SRC = W / 'update'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = pathlib.Path(_ptp_config.value('input_2fbc7ea6ee'))
ZIP = DEST / f'{GAME}_简体中文补丁_v0.1.6_20261212_Atmosphere_SD根目录版.zip'
REPORT = pathlib.Path(_ptp_config.value('input_f4a797bd07')) / f'{GAME}_NS简中补丁验收_v0.1.6.md'
README = pathlib.Path(_ptp_config.value('input_a3af79e77d'))

def read_csv(path):
    with path.open('r', encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))

def read_csv_bytes(data):
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'), newline='')))

def write_csv(path, rows):
    buf = io.StringIO(newline='')
    csv.writer(buf, lineterminator='\r\n').writerows(rows)
    path.write_bytes(b'\xef\xbb\xbf' + buf.getvalue().encode('utf-8'))

def sha(data):
    return hashlib.sha256(data).hexdigest()
if BUILD.exists() or ZIP.exists() or ZIP.with_suffix('.building').exists():
    raise SystemExit('build or release path already exists')
shutil.copytree(BASE, PAY)
source_rows = read_csv(SRC / 'Data/StreamingAssets/Setting/DICT.csv')
old_rows = read_csv(BASE / 'romfs/Data/StreamingAssets/Setting/DICT.csv')
rows = read_csv(PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv')
assert len(source_rows) == len(old_rows) == len(rows) == 299
assert all((len(r) == 5 for r in source_rows + old_rows + rows))
assert [r[0] for r in source_rows] == [r[0] for r in old_rows] == [r[0] for r in rows]
source_by_id = {r[0]: r for r in source_rows}
old_by_id = {r[0]: r for r in old_rows}
with_suffix = {r[0] for r in source_rows if '【' in r[1]}
leading_delimiters = {r[0] for r in rows if r[2].startswith('】')}
assert len(with_suffix) == 81
assert leading_delimiters == with_suffix, (len(leading_delimiters), len(with_suffix), with_suffix - leading_delimiters, leading_delimiters - with_suffix)
for row in rows:
    original = old_by_id[row[0]]
    source = source_by_id[row[0]]
    assert row[1] == original[1]
    if row[0] in with_suffix:
        suffix = '【' + source[1].split('【', 1)[1]
        assert suffix.endswith('】') and row[1].endswith(suffix)
        list_prefix = row[1].split('【', 1)[0]
        detail_prefix = row[4].split('【', 1)[0]
        assert detail_prefix == list_prefix, (row[0], detail_prefix, list_prefix)
        row[4] = detail_prefix + suffix
        body = ''.join(row[2].splitlines())
        assert body.startswith('】')
        body = body[1:]
    else:
        body = ''.join(row[2].splitlines())
    assert body == ''.join(original[2].splitlines())[1:] if row[0] in with_suffix else body == ''.join(original[2].splitlines())
    row[2] = '\n'.join((body[i:i + 15] for i in range(0, len(body), 15)))
out_dict = PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv'
write_csv(out_dict, rows)
check = read_csv(out_dict)
assert check == rows
assert len(check) == 299
assert not any((row[2].startswith('】') for row in check))
assert max((len(line) for row in check for line in row[2].splitlines())) == 15
for row in check:
    source = source_by_id[row[0]]
    old = old_by_id[row[0]]
    assert max(map(len, row[2].splitlines()), default=0) <= 15
    if row[0] in with_suffix:
        suffix = '【' + source[1].split('【', 1)[1]
        assert row[1] == old[1]
        assert row[1].endswith(suffix) and row[4].endswith(suffix)
        assert row[1].count('【') == row[1].count('】') == 1
        assert row[4].count('【') == row[4].count('】') == 1
        assert row[4] == old[4].split('【', 1)[0] + suffix
        assert ''.join(row[2].splitlines()) == ''.join(old[2].splitlines())[1:]
    else:
        assert row[1] == old[1]
        assert ''.join(row[2].splitlines()) == ''.join(old[2].splitlines())
for rel in ['Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat']:
    assert sha((BASE / 'romfs' / rel).read_bytes()) == sha((PAY / 'romfs' / rel).read_bytes()), rel
manifest_path = PAY / 'patch-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
manifest['version'] = '0.1.6'
manifest['date'] = '2026-12-12'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'Completed both glossary list and detail titles with full 【编号】 suffixes, moved 81 stray closing brackets out of body prefixes, and wrapped all 299 bodies to at most 15 characters. Chart route-key preservation retained.'
records = []
for fp in sorted((PAY / 'romfs').rglob('*')):
    if not fp.is_file():
        continue
    rel = fp.relative_to(PAY / 'romfs').as_posix()
    source_path = SRC / pathlib.PurePosixPath(rel)
    source_kind = 'v0.1.6 glossary bracket relocation and 15-character wrapping' if rel == 'Data/StreamingAssets/Setting/DICT.csv' else 'v0.1.3 retained payload'
    records.append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': source_kind, 'source_sha256': sha(source_path.read_bytes()), 'patch_sha256': sha(fp.read_bytes()), 'source_bytes': source_path.stat().st_size, 'patch_bytes': fp.stat().st_size})
manifest['payload_files'] = records
manifest['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
manifest['artifact'] = {'filename': ZIP.name, 'runtime_tested': False}
install = PAY / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.6\n\n安装：将 ZIP 内的 `atmosphere` 文件夹复制到 microSD 卡根目录，运行路径为 `sd:/atmosphere/contents/{TITLE}/romfs/`。需安装 Title ID `{UPDATE}{_ptp_config.value('text_data_c673a5347a')}", encoding='utf-8')
manifest['support_files'] = [{'path': fp.name, 'bytes': fp.stat().st_size, 'sha256': sha(fp.read_bytes())} for fp in [PAY / 'FONT-LICENSE.txt', install]]
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
DEST.mkdir(parents=True, exist_ok=True)
building = ZIP.with_suffix('.building')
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
    names = z.namelist()
    assert len(names) == len(set(names)) == 179
    shipped = read_csv_bytes(z.read(f'atmosphere/contents/{TITLE}/romfs/Data/StreamingAssets/Setting/DICT.csv'))
    assert shipped == check
    shipped_manifest = json.loads(z.read('patch-manifest.json').decode('utf-8'))
    assert shipped_manifest['version'] == '0.1.6'
    for rec in shipped_manifest['payload_files']:
        data = z.read(rec['path'])
        assert len(data) == rec['patch_bytes'] and sha(data) == rec['patch_sha256'], rec['path']
building.replace(ZIP)
zip_sha = sha(ZIP.read_bytes())
REPORT = pathlib.Path(_ptp_config.value('input_f4a797bd07')) / f'{GAME}_NS简中补丁验收_v0.1.6.md'
REPORT.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.6 验收\n\n- 补丁：`{ZIP}`\n- SHA-256：`{zip_sha}`\n- Atmosphère SD 根目录路径：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_68390bfa40')}", encoding='utf-8')
progress = BUILD / 'progress.md'
progress.write_text(f"# v0.1.6 构建进度 · {GAME}{_ptp_config.value('text_data_68cf492af9')}{zip_sha}`。\n- [ ] 游戏或模拟器运行测试未执行。\n", encoding='utf-8')
notes = README.read_text(encoding='utf-8')
notes = notes.replace(_ptp_config.value('original_text_f2d2fbab44'), _ptp_config.value('replacement_text_465f451464'))
notes = notes.replace('2fed9896b2b1b31071d69645ecd7dce3e3fad011bb8a4be9f953e177b9410dc8', zip_sha)
needle = "- v0.1.5 restores each full suffix using the source dictionary's original\n  numbering and retains the translated title prefix and wrapped body.\n"
replacement = needle + '- v0.1.5 should not be used: it retained a duplicate `】` at the beginning of\n  81 descriptions and left the independent detail-title column incomplete.\n  v0.1.6 fixes the list and detail titles together and removes those stray\n  description prefixes.\n'
assert needle in notes
notes = notes.replace(needle, replacement)
start = notes.index('## Dictionary title correction · 2026-12-11')
notes = notes[:start] + f'## Dictionary title and body correction · 2026-12-12\n\n- The `【number】` suffix is part of both glossary title fields. v0.1.6 keeps\n  all 81 complete suffixes in the list and detail titles and removes duplicate\n  leading `】` characters from the corresponding description fields.\n- All 299 descriptions use maximum 15-character lines. Entry `0100` is included.\n- v0.1.6 package SHA-256: `{zip_sha}`.\n- Static package verification passed; game/emulator runtime testing remains\n  unperformed.\n'
README.write_text(notes, encoding='utf-8', newline='\n')
print(f'DICT_ENTRIES=299; AFFECTED_FIELDS={len(leading_delimiters)}; MAX_LINE=15')
print(f'ZIP={ZIP}\nSHA256={zip_sha}\nBYTES={ZIP.stat().st_size}; MEMBERS=179')
print(f'REPORT={REPORT}\nPROGRESS={progress}\nCASE={README}')
