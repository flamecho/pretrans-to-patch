from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import sys, pathlib, shutil, json, struct, hashlib, zipfile
from pathlib import PurePosixPath
W = pathlib.Path(_ptp_config.value('input_6be377e819'))
sys.path[:0] = [str(W / 'pydeps'), str(W / 'tools312'), str(W)]
import lz4.block
from native_evidence import Metadata
SRC = W / 'update'
BASE = W / 'build_v017_20261211' / 'payload'
BUILD = W / 'build_v018_20261211'
PAY = BUILD / 'payload'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
DEST = pathlib.Path(_ptp_config.value('input_9d27b5db32'))
if BUILD.exists():
    assert PAY.is_dir()
else:
    shutil.copytree(BASE, PAY)
rel = pathlib.Path('romfs/Data/Managed/Metadata/global-metadata.dat')
source = SRC / 'Data/Managed/Metadata/global-metadata.dat'
out = PAY / rel
src_md = Metadata(source)
base_raw = out.read_bytes()
base_md = Metadata(out)
restore = {16311: 'アレクサンドル', 16381: 'ザビーネ', 16415: 'ジョナス', 16493: 'マエル', 16543: 'ラファエル', 16620: '共通', 16668: '大団円'}
for i, v in restore.items():
    assert src_md.literals[i] == v
lt, lts, count = struct.unpack_from('<III', base_raw, 8)
bo, bs, third = struct.unpack_from('<III', base_raw, 20)
assert count == len(base_md.literals) + 1
vals = list(base_md.literals)
for i, v in restore.items():
    vals[i] = v
chunks = [v.encode('utf-8') for v in vals]
ends = [0]
for c in chunks:
    ends.append(ends[-1] + len(c))
pool = b''.join(chunks)
final = bytearray(base_raw)
final[lt:lt + lts] = struct.pack(f'<{count}I', *ends)
newbo = (len(final) + 15) // 16 * 16
final.extend(b'\x00' * (newbo - len(final)))
final.extend(pool)
struct.pack_into('<III', final, 20, newbo, len(pool), third)
out.write_bytes(final)
assert Metadata(out).literals == vals
manifest_path = PAY / 'patch-manifest.json'
m = json.loads(manifest_path.read_text(encoding='utf-8'))
m['version'] = '0.1.2'
m['date'] = '2026-12-11'
m['runtime_tested'] = False
m['revision_note'] = 'Chart route identifiers restored in all seven route-bearing tables/literals; Chinese composite UI text remains translated.'
rows = []
for p in sorted((PAY / 'romfs').rglob('*')):
    if not p.is_file():
        continue
    rel2 = p.relative_to(PAY / 'romfs').as_posix()
    sourcep = SRC / rel2
    rows.append({'path': f'atmosphere/contents/{TITLE}/romfs/{rel2}', 'source': 'chart route key restoration' if rel2 in {'Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat'} else 'v0.1.1 retained payload', 'source_sha256': hashlib.sha256(sourcep.read_bytes()).hexdigest(), 'patch_sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'source_bytes': sourcep.stat().st_size, 'patch_bytes': p.stat().st_size})
m['payload_files'] = rows
m['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
m['artifact'] = {'filename': f'{GAME}_简体中文补丁_v0.1.2_20261211_Atmosphere_SD根目录版.zip', 'runtime_tested': False}
inst = PAY / '安装说明.txt'
inst.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.2\n\n安装：将 ZIP 内的 `atmosphere` 文件夹复制到 microSD 卡根目录，运行路径为 `sd:/atmosphere/contents/{TITLE}/romfs/`。需安装 Title ID `{UPDATE}{_ptp_config.value('text_data_a83130cd31')}", encoding='utf-8')
m['support_files'] = []
for p in [PAY / 'FONT-LICENSE.txt', inst]:
    m['support_files'].append({'path': p.name, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
manifest_path.write_text(json.dumps(m, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
zip_path = DEST / f'{GAME}_简体中文补丁_v0.1.2_20261211_Atmosphere_SD根目录版.zip'
building = zip_path.with_suffix('.building')
with zipfile.ZipFile(building, 'x') as z:
    for p in [PAY / 'FONT-LICENSE.txt', PAY / 'patch-manifest.json', PAY / '安装说明.txt']:
        z.write(p, p.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for p in sorted((PAY / 'romfs').rglob('*')):
        if p.is_file():
            r = p.relative_to(PAY / 'romfs').as_posix()
            arc = f'atmosphere/contents/{TITLE}/romfs/{r}'
            c = zipfile.ZIP_DEFLATED if p.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
            z.write(p, arc, compress_type=c, compresslevel=6 if c == zipfile.ZIP_DEFLATED else None)
building.replace(zip_path)
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    names = z.namelist()
    assert len(names) == len(set(names))
sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
report = pathlib.Path(_ptp_config.value('input_05843c6a9c')) / f'{GAME}_NS简中补丁验收_v0.1.2.md'
report.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.2 验收\n\n- 补丁：`{zip_path}`\n- SHA-256：`{sha}`\n- 运行路径：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_9a72214c4b')}", encoding='utf-8')
print('ZIP', zip_path, 'SHA', sha, 'members', len(names))
print('REPORT', report)
