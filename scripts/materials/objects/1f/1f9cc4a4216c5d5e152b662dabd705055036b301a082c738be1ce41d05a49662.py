from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_1756fec972 as _ptp_config
import csv, io, json, hashlib, shutil, struct, zipfile, zlib, sys
from pathlib import Path, PurePosixPath
W = Path(_ptp_config.value('input_03d9a68e0d'))
sys.path[:0] = [str(W / 'pydeps'), str(W / 'tools312'), str(W)]
import UnityPy
from native_evidence import Metadata
SOURCE = W / 'update'
BASE = W / 'build_v016_20261211' / 'payload'
BUILD = W / 'build_v017_20261211'
PAYLOAD = BUILD / 'payload'
DEST = Path(_ptp_config.value('input_02e0cc77d0'))
GAME = '[NS-JP]薄桜鬼異聞 ベレジンスキーの魔女'
TITLE = '01007FF023A0E000'
UPDATE = '01007FF023A0E800'
if BUILD.exists():
    raise SystemExit(f'already exists: {BUILD}')
shutil.copytree(BASE, PAYLOAD)
route_by_source = _ptp_config.value('route_by_source_92dbd93bc4')

def patch_asset(rel, name, column):
    src = SOURCE / rel
    out = PAYLOAD / 'romfs' / rel
    senv = UnityPy.load(str(src))
    oenv = UnityPy.load(str(out))
    so = next((o for o in senv.objects if o.type.name == 'TextAsset' and o.read().m_Name == name))
    oo = next((o for o in oenv.objects if o.type.name == 'TextAsset' and o.read().m_Name == name))
    sr = so.read_typetree()
    orr = oo.read_typetree()
    src_text = sr['m_Script']
    out_text = orr['m_Script']
    src_rows = list(csv.reader(io.StringIO(src_text, newline='')))
    out_rows = list(csv.reader(io.StringIO(out_text, newline='')))
    assert len(src_rows) == len(out_rows) and all((len(a) == len(b) for a, b in zip(src_rows, out_rows)))
    changed = 0
    for i, (a, b) in enumerate(zip(src_rows, out_rows)):
        original = a[column]
        if original in route_by_source and b[column] != original:
            b[column] = original
            changed += 1
    term = '\r\n' if '\r\n' in src_text else '\n'
    stream = io.StringIO(newline='')
    csv.writer(stream, lineterminator=term).writerows(out_rows)
    text = stream.getvalue()
    if src_text and (not src_text.endswith(('\n', '\r'))) and text.endswith(term):
        text = text[:-len(term)]
    orr['m_Script'] = text
    oo.save_typetree(orr)
    packed = oenv.file.save()
    out.write_bytes(packed)
    return (changed, src_text, out_text, text)
for rel, name, col in [('Data/sharedassets6.assets', 'SelectDataBase', 1), ('Data/sharedassets7.assets', 'CgDataBase', 3), ('Data/sharedassets16.assets', 'ChartDataBase', 1)]:
    n, _, _, _ = patch_asset(rel, name, col)
    print('patched route keys', rel, name, n)
meta_rel = Path('Data/Managed/Metadata/global-metadata.dat')
src_meta = SOURCE / meta_rel
base_meta = PAYLOAD / 'romfs' / meta_rel
src_raw = src_meta.read_bytes()
base_raw = base_meta.read_bytes()
src_md = Metadata(src_meta)
base_md = Metadata(base_meta)
restore = {16381: 'ザビーネ', 16415: 'ジョナス', 16493: 'マエル', 16543: 'ラファエル', 16620: '共通'}
for i, v in restore.items():
    assert src_md.literals[i] == v, (i, src_md.literals[i], v)
    assert base_md.literals[i] != v, (i, base_md.literals[i])
literal_table, literal_table_size, literal_count = struct.unpack_from('<III', base_raw, 8)
blob_off, blob_size, third = struct.unpack_from('<III', base_raw, 20)
assert literal_count == len(base_md.literals) + 1
translated = list(base_md.literals)
for i, v in restore.items():
    translated[i] = v
chunks = [t.encode('utf-8') for t in translated]
ends = [0]
for c in chunks:
    ends.append(ends[-1] + len(c))
pool = b''.join(chunks)
final = bytearray(base_raw)
final[literal_table:literal_table + literal_table_size] = struct.pack(f'<{literal_count}I', *ends)
new_blob = (len(final) + 15) // 16 * 16
final.extend(b'\x00' * (new_blob - len(final)))
final.extend(pool)
struct.pack_into('<III', final, 20, new_blob, len(pool), third)
base_meta.write_bytes(final)
check = Metadata(base_meta)
assert check.literals == translated
print('restored metadata route literals', restore, 'bytes', len(base_raw), '->', len(final))
manifest_path = PAYLOAD / 'patch-manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
manifest['version'] = '0.1.1'
manifest['date'] = '2026-12-11'
manifest['runtime_tested'] = False
manifest['revision_note'] = 'Chart route identifiers restored in SelectDataBase, CgDataBase, ChartDataBase and five IL2CPP literals; Chinese display translations remain in composite UI strings.'
rows = []
for p in sorted((PAYLOAD / 'romfs').rglob('*')):
    if not p.is_file():
        continue
    rel = p.relative_to(PAYLOAD / 'romfs').as_posix()
    sd = f'atmosphere/contents/{TITLE}/romfs/{rel}'
    old = SOURCE / rel
    rows.append({'path': sd, 'source': 'chart route key restoration' if rel in {'Data/sharedassets6.assets', 'Data/sharedassets7.assets', 'Data/sharedassets16.assets', 'Data/Managed/Metadata/global-metadata.dat'} else 'v0.1.0 retained payload', 'source_sha256': hashlib.sha256(old.read_bytes()).hexdigest(), 'patch_sha256': hashlib.sha256(p.read_bytes()).hexdigest(), 'source_bytes': old.stat().st_size, 'patch_bytes': p.stat().st_size})
manifest['payload_files'] = rows
manifest['installation_layout'] = {'copy_to': 'SD card root', 'runtime_root': f'atmosphere/contents/{TITLE}', 'romfs_root': f'atmosphere/contents/{TITLE}/romfs', 'program_title_id': TITLE, 'requires_update_title_id': UPDATE, 'requires_update_cnmt_version': 65536}
manifest['artifact'] = {'filename': f'{GAME}_简体中文补丁_v0.1.1_20261211_Atmosphere_SD根目录版.zip', 'runtime_tested': False}
install = PAYLOAD / '安装说明.txt'
install.write_text(f"《薄樱鬼异闻 贝列津斯基的魔女》Nintendo Switch 简体中文补丁 v0.1.1\n\n适用版本：日版 Nintendo Switch，程序 Title ID `{TITLE}`，需安装与之配套的更新内容（CNMT 版本 65536）。\n\n安装（Atmosphère）：将 ZIP 内的 `atmosphere` 文件夹整体复制到 microSD 卡根目录。补丁将安装到 `sd:/atmosphere/contents/{TITLE}/romfs/`。使用 Eden/Ryujinx 时，将 ZIP 内的 `atmosphere/contents/{TITLE}{_ptp_config.value('text_data_fec0b3be16')}", encoding='utf-8')
manifest['support_files'] = []
for p in [PAYLOAD / 'FONT-LICENSE.txt', install]:
    manifest['support_files'].append({'path': p.name, 'bytes': p.stat().st_size, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
zip_path = DEST / f'{GAME}_简体中文补丁_v0.1.1_20261211_Atmosphere_SD根目录版.zip'
if zip_path.exists():
    raise SystemExit(f'zip exists: {zip_path}')
DEST.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(zip_path.with_suffix('.building'), 'x') as z:
    for src in [PAYLOAD / 'FONT-LICENSE.txt', PAYLOAD / 'patch-manifest.json', PAYLOAD / '安装说明.txt']:
        z.write(src, src.name, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    for p in sorted((PAYLOAD / 'romfs').rglob('*')):
        if p.is_file():
            rel = p.relative_to(PAYLOAD / 'romfs').as_posix()
            arc = f'atmosphere/contents/{TITLE}/romfs/{rel}'
            comp = zipfile.ZIP_DEFLATED if p.suffix.lower() in {'.txt', '.json', '.csv', '.h', '.md'} else zipfile.ZIP_STORED
            z.write(p, arc, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)
zip_path.with_suffix('.building').replace(zip_path)
with zipfile.ZipFile(zip_path) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == len(set(z.namelist()))
    for n in z.namelist():
        assert PurePosixPath(n).is_absolute() is False and '..' not in PurePosixPath(n).parts
print('ZIP', zip_path, 'bytes', zip_path.stat().st_size, 'sha256', hashlib.sha256(zip_path.read_bytes()).hexdigest(), 'members', len(zipfile.ZipFile(zip_path).namelist()))
report = Path(_ptp_config.value('input_e31ca1ee09')) / f'{GAME}_NS简中补丁验收_v0.1.1.md'
report.write_text(f"# {GAME} Nintendo Switch 简体中文补丁 v0.1.1 验收\n\n- 补丁：`{zip_path}`\n- SHA-256：`{hashlib.sha256(zip_path.read_bytes()).hexdigest()}`\n- 目标运行路径：`atmosphere/contents/{TITLE}{_ptp_config.value('text_data_7e283ddd3f')}", encoding='utf-8')
print('REPORT', report)
