from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import sys, pathlib, shutil, json, csv, io, hashlib, zipfile
W = pathlib.Path(_ptp_config.value('input_e03b974036'))
sys.path[:0] = [str(W / 'pydeps'), str(W / 'tools312'), str(W)]
import UnityPy, lz4.block
SRC = W / 'update'
BASE = W / 'build_v018_20261211' / 'payload'
BUILD = W / 'build_v020_20261211'
PAY = BUILD / 'payload'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = pathlib.Path(_ptp_config.value('input_355908e5ea'))
if BUILD.exists():
    raise SystemExit('build already exists')
shutil.copytree(BASE, PAY)
rel = 'Data/sharedassets7.assets'
src_path = SRC / rel
out_path = PAY / 'romfs' / rel
name = 'CgDataBase'
pid = 19
src = UnityPy.load(str(src_path))
out = UnityPy.load(str(out_path))
so = next((o for o in src.objects if o.type.name == 'TextAsset' and o.path_id == pid))
oo = next((o for o in out.objects if o.type.name == 'TextAsset' and o.path_id == pid))
sr = so.read_typetree()
orr = oo.read_typetree()
orig = list(csv.reader(io.StringIO(sr['m_Script'], newline='')))
rows = list(csv.reader(io.StringIO(orr['m_Script'], newline='')))
assert len(orig) == len(rows) == 98 and all((len(a) == len(b) == 6 for a, b in zip(orig, rows)))
changes = 0
for i, (a, b) in enumerate(zip(orig, rows)):
    if b[3] != a[3]:
        assert a[3] in ('モンテベッロ', 'その他')
        b[3] = a[3]
        changes += 1
assert changes == 15
source_text = sr['m_Script']
term = '\r\n' if '\r\n' in source_text else '\n'
stream = io.StringIO(newline='')
csv.writer(stream, lineterminator=term).writerows(rows)
text = stream.getvalue()
if source_text and (not source_text.endswith(('\n', '\r'))) and text.endswith(term):
    text = text[:-len(term)]
orr['m_Script'] = text
oo.save_typetree(orr)
out_path.write_bytes(out.file.save())
check = UnityPy.load(str(out_path))
co = next((o for o in check.objects if o.type.name == 'TextAsset' and o.path_id == pid))
cr = list(csv.reader(io.StringIO(co.read_typetree()['m_Script'], newline='')))
assert cr == orig
mp = PAY / 'patch-manifest.json'
m = json.loads(mp.read_text(encoding='utf-8'))
m['version'] = '0.1.3'
m['date'] = '2026-12-11'
m['runtime_tested'] = False
m['revision_note'] = 'Restored exact route/group keys in SelectDataBase, CgDataBase and ChartDataBase and all seven IL2CPP bare route-name literals. Composite UI strings remain translated.'
records = []
for p in sorted((PAY / 'romfs').rglob('*')):
    if not p.is_file():
        continue
    r = p.relative_to(PAY / 'romfs').as_posix()
    sp = SRC / r
    records.append({'path': f'atmosphere/contents/{TITLE}/romfs/{r}', 'source': 'v0.1.3 lookup-key preservation' if r in {'Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat'} else 'v0.1.0 retained payload', 'source_sha256': hashlib.sha256(sp.read_bytes()).hexdigest(), 'patch_sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'source_bytes': sp.stat().st_size, 'patch_bytes': p.stat().st_size})
m['payload_files'] = records
m['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
m['artifact'] = {'filename': f'{GAME}_简体中文补丁_v0.1.3_20261211_Atmosphere_SD根目录版.zip', 'runtime_tested': False}
inst = PAY / '安装说明.txt'
inst.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.3\n\n安装：将 ZIP 内的 `atmosphere` 文件夹复制到 microSD 卡根目录，运行路径为 `sd:/atmosphere/contents/{TITLE}/romfs/`。需安装 Title ID `{UPDATE}{_ptp_config.value('text_data_3ce1b82893')}", encoding='utf-8')
m['support_files'] = [{'path': p.name, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in [PAY / 'FONT-LICENSE.txt', inst]]
mp.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
zp = DEST / f'{GAME}_简体中文补丁_v0.1.3_20261211_Atmosphere_SD根目录版.zip'
if zp.exists():
    raise SystemExit('zip already exists')
build = zp.with_suffix('.building')
with zipfile.ZipFile(build, 'x') as z:
    for p in [PAY / 'FONT-LICENSE.txt', mp, inst]:
        z.write(p, p.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for p in sorted((PAY / 'romfs').rglob('*')):
        if not p.is_file():
            continue
        r = p.relative_to(PAY / 'romfs').as_posix()
        arc = f'atmosphere/contents/{TITLE}/romfs/{r}'
        c = zipfile.ZIP_DEFLATED if p.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
        z.write(p, arc, compress_type=c, compresslevel=6 if c == zipfile.ZIP_DEFLATED else None)
build.replace(zp)
with zipfile.ZipFile(zp) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist())) == 179
sha = hashlib.sha256(zp.read_bytes()).hexdigest()
print('RESTORED_CG_GROUP_KEYS', changes)
print('ZIP', zp)
print('SHA256', sha, 'bytes', zp.stat().st_size, 'members', 179)
report = pathlib.Path(_ptp_config.value('input_7864f495b5')) / f'{GAME}_NS简中补丁验收_v0.1.3.md'
report.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.3 验收\n\n- 补丁：`{zp}`\n- SHA-256：`{sha}`\n- Atmosphère SD 根目录布局：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_244203ee78')}", encoding='utf-8')
print('REPORT', report)
