"""Authenticate revised resources, construct a local ISO, build updated GUI."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
ROOT = Path(__file__).resolve().parent.parent
OLD = Path(_ptp_config.value('input_05a63eda8a'))
SOURCE = Path(_ptp_config.value('input_e4bdb49a9f'))
PYTHON = sys.executable
sys.path.insert(0, str(ROOT / 'sources'))
sys.path.insert(0, str(OLD / 'sources'))
sys.path.insert(0, str(OLD / 'adapters'))
sys.path.insert(0, str(OLD / 'gui_tool_v130'))
from intake_and_audit import progress, sha
from verify_pgd import verify
from iso_reader import inventory, member_hash
from cpk import CPK
from jewelic_uf import read_font, palette, decode_record
from layout_and_write import ENC

def run(command, timeout=600):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    try:
        log = result.stdout.decode('utf-8')
    except UnicodeDecodeError:
        log = result.stdout.decode('mbcs', errors='replace')
    assert result.returncode == 0, log
    return log

def preview(cpk):
    from PIL import Image, ImageDraw, ImageFont
    font = read_font(cpk.raw(next((row for row in cpk.entries if row['name'] == 'system/380'))))
    colors = palette(font)
    rows = list(map(json.loads, (ROOT / 'reports/reviewed_wrap_plan.jsonl').read_text('utf-8').splitlines()))
    item = next((row for row in rows if row['id'] == 'script/101:127bc,12808'))
    panel = Image.new('RGB', (1440, 650), '#f3f4f6')
    draw = ImageDraw.Draw(panel)
    label = ImageFont.truetype(_ptp_config.value('input_14b3f24e92'), 24)
    for y, title, parts in [(48, '调整前', item['baseline_rows']), (342, '调整后', item['rows'])]:
        draw.text((30, y - 36), title, font=label, fill='#202d3c')
        box = Image.new('RGBA', (480, 78), '#252e58')
        for index, line in enumerate(parts):
            x = 32
            for char in line:
                code = int.from_bytes(ENC[char], 'big')
                record = font.records[font.mapping[code]]
                glyph = Image.new('RGBA', record[:2])
                glyph.putdata([colors[value] for value in decode_record(record)])
                box.alpha_composite(glyph, (x, 12 + index * 22))
                x += record[0]
        panel.paste(box.convert('RGB').resize((1440, 234), Image.Resampling.NEAREST), (0, y))
    draw.text((30, 607), '原字库字形排版示意；非游戏运行截图。译文、字库与字号未改。', font=label, fill='#35445a')
    panel.save(ROOT / 'reports/软换行_前后对比.png')

def main():
    proof = json.loads((ROOT / 'reports/cpk_rebuild_proof.json').read_text('utf-8'))
    assert sha(ROOT / 'build/INSTALL.rebuilt.cpk') == proof['sha256']
    cpk = CPK(str(ROOT / 'build/INSTALL.rebuilt.cpk'))
    old = CPK(str(OLD / 'build/INSTALL.rebuilt.cpk'))
    changed = {row['member'] for row in json.loads((ROOT / 'reports/script_revision_proof.json').read_text('utf-8'))['scripts']}
    assert len(cpk.entries) == len(old.entries) == 1765
    protected = []
    for before, after in zip(old.entries, cpk.entries):
        assert before['name'] == after['name'] and before['id'] == after['id']
        if before['name'] not in changed:
            assert old._read(before['offset'], before['FileSize']) == cpk._read(after['offset'], after['FileSize'])
            protected.append(before['name'])
        else:
            assert cpk.raw(after) == (ROOT / 'build/members' / after['name']).read_bytes()
    assert all((name in protected for name in ('system/380',)))
    preview(cpk)
    encrypted = ROOT / 'build/INSTALL.wrap101.DNS'
    assert not encrypted.exists()
    print(run([str(OLD / 'adapters/encrypt_pgd_local.exe'), str(OLD / 'original/INSTALL.DNS'), str(ROOT / 'build/INSTALL.rebuilt.cpk'), str(encrypted)]), flush=True)
    crypto = verify(encrypted, ROOT / 'build/INSTALL.rebuilt.cpk')
    (ROOT / 'reports/crypto_readback_proof.json').write_text(json.dumps(crypto, indent=2), encoding='utf-8')
    progress(f'新CPK已独立回读1765成员：109个软换行脚本更新，其余{len(protected)}个成员原压缩字节完全相同（含字库、语音和其他资源）。新INSTALL的全部PGD认证及解密明文匹配通过，开始生成本地参考ISO和新版可视化工具。')
    assert sha(SOURCE) == '2b054d315ede52fb1ae58f571fdabe751ab1283adc90ad4a1b31c25fd3e9fcdf'
    original_mtime = SOURCE.stat().st_mtime_ns
    iso = inventory(SOURCE)
    assert len(iso['views']) == 1
    baseline = json.loads((ROOT / 'baseline/published_file_manifest.json').read_text('utf-8'))
    replacements = {'PSP_GAME/SYSDIR/EBOOT.BIN': OLD / 'build/EBOOT.v100.BIN', 'PSP_GAME/USRDIR/DATA/JIS2UCS.BIN': OLD / 'build/iso_members/data/jis2ucs.bin', 'PSP_GAME/USRDIR/DATA/UCS2JIS.BIN': OLD / 'build/iso_members/data/ucs2jis.bin', 'PSP_GAME/INSDIR/INSTALL.DNS': encrypted}
    for row in baseline['files']:
        if row['path'] in replacements and (not row['path'].endswith('INSTALL.DNS')):
            assert sha(replacements[row['path']]) == row['target_sha256']
    install = iso['files']['PSP_GAME/INSDIR/INSTALL.DNS']
    start = install['lba'] * 2048
    assert all((row['lba'] * 2048 + row['size'] <= start for name, row in iso['files'].items() if name != 'PSP_GAME/INSDIR/INSTALL.DNS'))
    final_size = max(SOURCE.stat().st_size, (start + encrypted.stat().st_size + 2047) // 2048 * 2048)
    target = ROOT / 'build/reference_wrap_v101.iso'
    assert not target.exists()
    shutil.copyfile(SOURCE, target)
    with target.open('r+b') as stream:
        stream.truncate(final_size)
        for name, path in replacements.items():
            stream.seek(iso['files'][name]['lba'] * 2048)
            with path.open('rb') as source:
                shutil.copyfileobj(source, stream, 4 * 1024 * 1024)
        for view in iso['views']:
            stream.seek(view['files']['PSP_GAME/INSDIR/INSTALL.DNS']['record'] + 10)
            n = encrypted.stat().st_size
            stream.write(struct.pack('<I', n) + struct.pack('>I', n))
            stream.seek(view['descriptor'] + 80)
            stream.write(struct.pack('<I', final_size // 2048) + struct.pack('>I', final_size // 2048))
    source_dir = ROOT / 'gui_source'
    source_dir.mkdir(exist_ok=False)
    files = ['gui_main.c', 'patch_core.c', 'patch_core.h', 'iso_core.inc', 'app.manifest', 'app.rc.in', 'build.ps1', 'gui_harness.py', 'iso_reader.py', 'iso_verify.py', 'make_manifest.py', 'make_test_iso.py']
    for name in files:
        shutil.copyfile(OLD / 'gui_tool_v130' / name, source_dir / name)
    print(run([PYTHON, '-X', 'utf8', str(source_dir / 'make_manifest.py'), '--source', str(SOURCE), '--target', str(target), '--directory', str(source_dir)]), flush=True)
    manifest = json.loads((source_dir / 'file_manifest.json').read_text('utf-8'))
    for row, before in zip(manifest['files'], baseline['files']):
        assert row['path'] == before['path'] and row['source_sha256'] == before['source_sha256']
        if row['path'] != 'PSP_GAME/INSDIR/INSTALL.DNS':
            assert row['target_sha256'] == before['target_sha256']
    core = (source_dir / 'patch_core.c').read_text('utf-8')
    old_banner = '汉化补丁 v1.0.0；可视化工具 v1.3.0'
    assert core.count(old_banner) == 1
    (source_dir / 'patch_core.c').write_text(core.replace(old_banner, '汉化补丁 v1.0.1；可视化工具 v1.4.0'), encoding='utf-8')
    resource = (source_dir / 'app.rc.in').read_text('utf-8').replace('1,3,0,0', '1,4,0,0').replace('1.3.0', '1.4.0').replace('1.0.0', '1.0.1')
    (source_dir / 'app.rc.in').write_text(resource, encoding='utf-8')
    build = (source_dir / 'build.ps1').read_text('utf-8-sig')
    build = build.replace(baseline['payload_sha256'], manifest['payload_sha256'])
    build = build.replace(str(baseline['payload_bytes']), str(manifest['payload_bytes'])).replace('v1.3.0', 'v1.4.0')
    (source_dir / 'build.ps1').write_text(build, encoding='utf-8-sig')
    harness = (source_dir / 'gui_harness.py').read_text('utf-8')
    harness = harness.replace(baseline['payload_sha256'], manifest['payload_sha256'])
    harness = harness.replace(str(baseline['payload_bytes']), str(manifest['payload_bytes']))
    (source_dir / 'gui_harness.py').write_text(harness, encoding='utf-8')
    log = run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(source_dir / 'build.ps1'), '-Toolchain', _ptp_config.value('input_ae566a8c2a'), '-PatchPath', str(source_dir / 'file_payload.jnfiles'), '-OutputDirectory', str(ROOT / 'gui_build')])
    (ROOT / 'reports/build_log.txt').write_text(log, encoding='utf-8')
    assert SOURCE.stat().st_mtime_ns == original_mtime
    report = dict(reference_iso=str(target), reference_sha256=sha(target), reference_bytes=target.stat().st_size, encrypted_INSTALL_sha256=sha(encrypted), target_file_count=26, only_INSTALL_changed_from_previous_patch=True, cpk_untouched_packed_members=len(protected), source_mtime_preserved=True, gui_exe=str(ROOT / 'gui_build/Jewelic_Nightmare_SC_Patcher.exe'), gui_exe_sha256=sha(ROOT / 'gui_build/Jewelic_Nightmare_SC_Patcher.exe'), payload_sha256=manifest['payload_sha256'], payload_bytes=manifest['payload_bytes'], gui_layout_and_core_algorithm_unchanged=True, runtime_tested=False)
    (ROOT / 'reports/build_identity.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    progress(_ptp_config.value('text_data_400c7d5f15'))
    print(json.dumps(report, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
