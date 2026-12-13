raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import sys, pathlib, shutil, csv, io, json, hashlib, zipfile
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
W = pathlib.Path(_ptp_config.value('input_7d13a157d3'))
BASE = W / 'build_v020_20261211' / 'payload'
BUILD = W / 'build_v021_20261211'
PAY = BUILD / 'payload'
SRC = W / 'update'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = pathlib.Path(_ptp_config.value('input_4115b0385c'))
if BUILD.exists():
    raise SystemExit('build exists')
shutil.copytree(BASE, PAY)
p = PAY / 'romfs/Data/StreamingAssets/Setting/DICT.csv'
raw = p.read_bytes()
rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline='')))
orig_rows = [r[:] for r in rows]
changed = 0
max_line = 0
line_counts = []
for r in rows[1:]:
    body = r[2].replace('\r', '').replace('\n', '')
    wrapped = '\n'.join((body[i:i + 15] for i in range(0, len(body), 15)))
    if wrapped != r[2]:
        changed += 1
    r[2] = wrapped
    line_counts.extend((len(line) for line in wrapped.split('\n')))
    max_line = max(max_line, max(line_counts, default=0))
s = io.StringIO(newline='')
csv.writer(s, lineterminator='\r\n').writerows(rows)
p.write_bytes(b'\xef\xbb\xbf' + s.getvalue().encode('utf-8'))
check = list(csv.reader(io.StringIO(p.read_text(encoding='utf-8-sig'), newline='')))
assert check == rows
assert all((len(line) <= 15 for r in rows[1:] for line in r[2].split('\n')))
assert all((''.join(r[2].split('\n')) == ''.join(o[2].split('\n')) for r, o in zip(rows[1:], orig_rows[1:])))
print('DICT_WRAPPED', changed, 'rows', 'max_line', max_line, 'lines', sum((len(r[2].split('\n')) for r in rows[1:])))
mp = PAY / 'patch-manifest.json'
m = json.loads(mp.read_text(encoding='utf-8'))
m['version'] = '0.1.4'
m['date'] = '2026-12-11'
m['runtime_tested'] = False
m['revision_note'] = 'Glossary bodies now use hard line breaks every 15 characters; all prior Chart route-key preservation remains included.'
records = []
for fp in sorted((PAY / 'romfs').rglob('*')):
    if not fp.is_file():
        continue
    rel = fp.relative_to(PAY / 'romfs').as_posix()
    sp = SRC / rel
    records.append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel}', 'source': 'v0.1.4 dictionary 15-character wrapping' if rel == 'Data/StreamingAssets/Setting/DICT.csv' else 'v0.1.3 retained payload', 'source_sha256': hashlib.sha256(sp.read_bytes()).hexdigest(), 'patch_sha256': hashlib.sha256(fp.read_bytes()).hexdigest(), 'source_bytes': sp.stat().st_size, 'patch_bytes': fp.stat().st_size})
m['payload_files'] = records
m['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
m['artifact'] = {'filename': f'{GAME}_简体中文补丁_v0.1.4_20261211_Atmosphere_SD根目录版.zip', 'runtime_tested': False}
inst = PAY / '安装说明.txt'
inst.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.4\n\n安装：将 ZIP 内的 `atmosphere` 文件夹复制到 microSD 卡根目录，运行路径为 `sd:/atmosphere/contents/{TITLE}/romfs/`。需安装 Title ID `{UPDATE}{_ptp_config.value('text_data_96cbc119f6')}", encoding='utf-8')
m['support_files'] = [{'path': fp.name, 'bytes': fp.stat().st_size, 'sha256': hashlib.sha256(fp.read_bytes()).hexdigest()} for fp in [PAY / 'FONT-LICENSE.txt', inst]]
mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
zp = DEST / f'{GAME}_简体中文补丁_v0.1.4_20261211_Atmosphere_SD根目录版.zip'
building = zp.with_suffix('.building')
if zp.exists():
    raise SystemExit('zip exists')
with zipfile.ZipFile(building, 'x') as z:
    for fp in [PAY / 'FONT-LICENSE.txt', mp, inst]:
        z.write(fp, fp.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for fp in sorted((PAY / 'romfs').rglob('*')):
        if not fp.is_file():
            continue
        rel = fp.relative_to(PAY / 'romfs').as_posix()
        arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
        comp = zipfile.ZIP_DEFLATED if fp.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
        z.write(fp, arc, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
building.replace(zp)
with zipfile.ZipFile(zp) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist())) == 179
sha = hashlib.sha256(zp.read_bytes()).hexdigest()
print('ZIP', zp)
print('SHA', sha, 'bytes', zp.stat().st_size, 'members', 179)
report = pathlib.Path(_ptp_config.value('input_b09814cf19')) / f'{GAME}_NS简中补丁验收_v0.1.4.md'
report.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.4 验收\n\n- 补丁：`{zp}`\n- SHA-256：`{sha}`\n- Atmosphère 路径：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_1532792b07')}", encoding='utf-8')
print('REPORT', report)
