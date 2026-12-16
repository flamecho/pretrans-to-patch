"""Build new manual Vita3K packages; never writes the live title directory."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

WORK = Path(__file__).resolve().parent
sys.path.insert(0, str(WORK / 'pydeps'))
sys.path.insert(0, r'INPUT_PATH')
from verify_patch_zip import verify as verify_zip
from verify_vita3k_dump_header import verify as verify_dump

OUT = Path(r'INPUT_PATH')
REPORT = Path(r'INPUT_PATH')
APP = Path(r'INPUT_PATH')
ROOT = WORK / 'vita3k_v012_20261205'
OLD = OUT / '[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.1_Vita3K手动覆盖_静态验证版_20261205.zip'
if not OLD.exists():
    OLD = WORK / 'candidates/Vita3K_v0_1_1_启动失败' / OLD.name
OLD_ZIP_SHA = 'a9e9412d6c92c4e45356cacb1ca8f3fdaa1645a25fbf378f181cb85a59e437e8'
HASHES = {
    'data.cpk': '1cd8ac263c6c6632383b3c84c63b06b7871619de79a420a9025d3cb89cc26ac2',
    'eboot.bin': 'b0667ad595e78d6494cb8ff031f88964fcd07deb4ba20afcfd8387efcb9eac8d',
    'zhfont.otf': '91d0c32d0eeb1d8ef09abeeca910089ee10ba4ad7074a549818c6d2657c15262',
}
OLD_EBOOT_SHA = 'e63f5fdbdbdd2df61b52a8ae71036f358cd849c10079c6c33eeff9aa47b8a961'


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')


def make_archive(stage, output, summary):
    assert not output.exists()
    files = [{'path': p.relative_to(stage).as_posix(), 'size': p.stat().st_size, 'sha256': sha(p)}
             for p in sorted(stage.rglob('*')) if p.is_file()]
    manifest = dict(summary, files=files)
    dump(stage / 'manifest.json', manifest)
    with zipfile.ZipFile(output, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(stage.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(stage).as_posix())
    generic = verify_zip(output, 'manifest.json', [])
    with zipfile.ZipFile(output) as z:
        expected = set(summary['runtime_file_whitelist'])
        assert {n for n in z.namelist() if n.startswith('app/')} == expected
        assert not any(n.endswith(('.py', '.ps1', '.bat', '.cmd')) for n in z.namelist())
        assert not any(n.startswith(('patch/', 'rePatch/')) for n in z.namelist())
        readback = ROOT / (stage.name + '_readback_eboot.bin')
        readback.write_bytes(z.read('app/PCSG00745/eboot.bin'))
    assert sha(readback) == HASHES['eboot.bin']
    native = verify_dump(readback)
    result = dict(status='PASS_STATIC_TARGETED_CRASH_PATH', archive=str(output),
                  archive_bytes=output.stat().st_size, archive_sha256=sha(output),
                  zip=generic, targeted_native_verification=native,
                  frozen_text_and_font_payload_unchanged=True,
                  prior_text_records_verified=25199,
                  prior_text_validation_reused_by_exact_payload_hash=True,
                  runtime_tested=False, bootability_verified=False, installed=False)
    dump(output.with_suffix('.验收.json'), result)
    output.with_suffix('.sha256.txt').write_text(result['archive_sha256'] + '  ' + output.name + '\n', 'utf-8')
    dump(ROOT / (stage.name + '_verification.json'), result)
    print(json.dumps({k: result[k] for k in ['archive', 'archive_bytes', 'archive_sha256', 'runtime_tested']}, ensure_ascii=False), flush=True)
    return result


def main():
    assert not ROOT.exists()
    assert sha(OLD) == OLD_ZIP_SHA
    assert sha(WORK / 'native_v0_1_2/eboot.bin') == HASHES['eboot.bin']
    native = verify_dump(WORK / 'native_v0_1_2/eboot.bin')
    live_before = {name: sha(APP / name) for name in HASHES}
    assert live_before == dict(HASHES, **{'eboot.bin': OLD_EBOOT_SHA})
    ROOT.mkdir()
    small = ROOT / 'eboot_fix'
    full = ROOT / 'full_overlay'
    for stage in [small, full]:
        runtime = stage / 'app/PCSG00745'
        runtime.mkdir(parents=True)
        shutil.copyfile(WORK / 'native_v0_1_2/eboot.bin', runtime / 'eboot.bin')
        docs = stage / '说明与许可'
        docs.mkdir()
        dump(docs / '启动崩溃定位与封装回读.json', native)
        (docs / '本次修正说明.txt').write_text('''v0.1.2 修正 Vita3K 启动阶段 ELF 调试导出路径读取到残留密文的问题。
旧 EBOOT 在 SELF header_length=0x1000 之后保留了原零售文件的密文前缀；加载段表和解压检查本身可通过，调试导出却会在该前缀中把随机数据当作程序头。
首段被误读的复制长度为0x9047CFD7，超过实际首段0x1003C4；结合故障指令的末尾32字节读取，可精确对应日志地址0x51147CFB7。
新版只修正容器0x1000..0x10DF共224字节，填入与内嵌ELF相同的头和程序表；压缩段、解码后的程序、汉化文本、字号和字体均逐字节保持。
隔离CPU检查已验证旧版越界、新版所有导出复制均在界内，ZIP中的EBOOT再次独立回读通过。
没有启动游戏或模拟器。此处修正的是已定位的首次启动崩溃路径；后续启动、字体渲染和游戏流程仍需用户复测。
''', 'utf-8')

    retained = ['译库原许可_CC-BY-NC-ND-4.0.txt', '译库原始说明.txt', '字体许可_OFL-1.1.txt',
                '系统奖杯中文参考_未应用.json', '已确认的十字字体预览.png', '字体来源.json',
                '字库最终覆盖与样字一致性.json', '排版依据.txt']
    with zipfile.ZipFile(OLD) as old:
        old_manifest = json.loads(old.read('manifest.json'))
        old_hashes = {r['path']: r['sha256'] for r in old_manifest['files']}
        assert old_hashes['app/PCSG00745/eboot.bin'] == OLD_EBOOT_SHA
        for name in ['data.cpk', 'zhfont.otf']:
            rel = 'app/PCSG00745/' + name
            assert old_hashes[rel] == HASHES[name]
            with old.open(rel) as a, (full / rel).open('xb') as b:
                shutil.copyfileobj(a, b, 8 * 1024 * 1024)
            assert sha(full / rel) == HASHES[name]
        for name in retained:
            (full / '说明与许可' / name).write_bytes(old.read('说明与许可/' + name))

    common = {
        'title': 'スカーレッドライダーゼクス Rev', 'title_id': 'PCSG00745', 'version': '0.1.2',
        'deployment': 'Vita3K manual app overlay', 'copy_destination': str(APP.parent.parent),
        'exact_installed_app_directory': str(APP), 'runtime_tested': False, 'bootability_verified': False,
        'source_base_version': 'APP_VER01.00 / VERSION01.01',
        'source_original_eboot_sha256': '853df7212792b7c4d8a62d77c34503ee4a4c6eb89dce06c8176f96264c1a0651',
        'source_original_cpk_sha256': '599b2dadf48c714818b9a54015ed0dc5b5e53da390b11dc8b510459897fde47c',
        'previous_v011_eboot_sha256': OLD_EBOOT_SHA,
        'unchanged_text_cpk_sha256': HASHES['data.cpk'], 'unchanged_font_sha256': HASHES['zhfont.otf'],
        'prior_v011_zip_sha256': OLD_ZIP_SHA, 'translated_records': 25199,
        'font_required_characters': 2864, 'font_missing_characters': [],
        'donor_prose_fully_proofread': False, 'image_text_excluded': True,
        'signed_system_trophy_metadata_unchanged': True,
        'known_limits': ['Known dump-reader crash fixed statically; no runtime launch verification.',
                         'Native font allocations, rasterizer and game routes remain runtime unverified.',
                         'Image text excluded; independently signed system trophy metadata kept original.',
                         'Donor database explicitly identifies unproofread machine translation.'],
    }
    small_info = dict(common, package_kind='v0.1.1 to v0.1.2 eboot-only repair',
                      required_prior_install='v0.1.1 translated data.cpk and zhfont.otf matching hashes in this manifest',
                      runtime_file_whitelist=['app/PCSG00745/eboot.bin'])
    full_info = dict(common, package_kind='complete changed-file overlay',
                     runtime_file_whitelist=['app/PCSG00745/' + n for n in HASHES])
    small_readme = f'''《スカーレッドライダーゼクス Rev》v0.1.2 Vita3K 启动修正小包

适用于已安装v0.1.1汉化、点击启动立即崩溃的PCSG00745。
本包只替换eboot.bin；原汉化data.cpk和zhfont.otf继续使用。

1. 退出Vita3K。
2. 将现有eboot.bin复制到游戏目录以外备份，保留原文件名。
3. 将本包 app/PCSG00745/eboot.bin 复制到以下位置，覆盖同名文件：
{APP / 'eboot.bin'}
4. 重新打开Vita3K，启动本作复测；如仍失败，保留新日志以继续定位。

新eboot.bin大小647536字节。
SHA-256：{HASHES['eboot.bin']}
旧v0.1.1 EBOOT SHA-256：{OLD_EBOOT_SHA}

本包不是完整游戏，也不通过Vita3K安装器安装。“说明与许可”和manifest.json无需复制。
恢复本次修正时，退出Vita3K，复制你刚备份的eboot.bin回原位置；旧v0.1.1仍有已记录的启动崩溃风险。
本任务未自动修改安装目录、配置、存档或系统字体，也未自行启动模拟器。
已完成封装、ZIP回读及针对原崩溃路径的隔离CPU检查；实际启动和画面仍待复测。
'''
    full_readme = f'''《スカーレッドライダーゼクス Rev》简体中文v0.1.2 Vita3K手动覆盖包

适用PCSG00745，APP_VER01.00 / VERSION01.01；可从匹配的原版或本次v0.1.1覆盖。
本版修正v0.1.1在Vita3K启动导出程序时读取错误长度导致立即崩溃的问题。
如你已经装好v0.1.1，只需使用同版本的“启动修正小包”替换一个eboot.bin即可。

安装：
1. 退出Vita3K，先将游戏目录内data.cpk、eboot.bin及已有zhfont.otf复制到游戏目录以外备份。
2. 仅将ZIP内app/PCSG00745中的三个文件复制到以下游戏目录，覆盖同名文件：
{APP}
也可将app文件夹合并到：{APP.parent.parent}
最终三个文件须直接位于PCSG00745下。不要多套一层文件夹。
本包采用手动复制，不通过Vita3K安装器安装；说明与许可和manifest.json无需复制。

恢复：退出Vita3K，把事先备份的同名文件复制回去；若原先没有zhfont.otf，移走本次新增的该文件。
保留存档及其他游戏文件。若恢复到v0.1.1，其已知启动问题会一并恢复。

汉化内容：25,199条文本，406个脚本；思源宋体简体中文Regular、原字号，最终2,864个所需字符无缺字。
译文、软换行、姓名控制码和字体与v0.1.1完全一致，仅EBOOT封装中的224字节改变。
图片文字和独立签名的系统奖杯资料保留原文。译库原说明为机翻未校对，未声称全篇人工润色。
保留随包原译库许可和字体许可；本地整理不代表已获得对外发布改编译文的许可。

验证：封装和ZIP独立回读通过；针对本次错误导出长度的隔离CPU检查通过。
没有由本任务启动游戏或模拟器，实际启动、字体渲染、峰值内存及路线流程仍待用户复测。
不需要改动系统字库、模拟器配置或存档。全部替换文件SHA-256见manifest.json。
'''
    (small / '使用说明.txt').write_text(small_readme, 'utf-8')
    (full / '使用说明.txt').write_text(full_readme, 'utf-8')

    # New-change deployment check: simulate only the changed executable, with
    # independent backup retention and exact restoration, wholly in this task.
    scratch = ROOT / 'deployment_check'
    scratch.mkdir()
    shutil.copyfile(APP / 'eboot.bin', scratch / 'backup_eboot.bin')
    shutil.copyfile(WORK / 'native_v0_1_2/eboot.bin', scratch / 'active_eboot.bin')
    assert sha(scratch / 'active_eboot.bin') == HASHES['eboot.bin']
    shutil.copyfile(scratch / 'backup_eboot.bin', scratch / 'active_eboot.bin')
    assert sha(scratch / 'active_eboot.bin') == OLD_EBOOT_SHA
    results = []
    for stage, label, info in [(small, '启动修正小包', small_info), (full, 'Vita3K手动覆盖', full_info)]:
        path = OUT / f'[PSV-JP]スカーレッドライダーゼクス Rev_v0.1.2_{label}_待复测_20261205.zip'
        result = make_archive(stage, path, info)
        result['isolated_eboot_backup_overwrite_restore_passed'] = True
        results.append(result)
    live_after = {name: sha(APP / name) for name in HASHES}
    assert live_after == live_before
    delivery = {'status': 'KNOWN_CRASH_PATH_FIXED_STATIC_RUNTIME_PENDING', 'version': '0.1.2',
                'artifacts': results, 'live_files_unchanged': live_after == live_before,
                'live_eboot_still_v011_requires_manual_replacement': True,
                'runtime_tested': False, 'bootability_verified': False,
                'prior_failed_zip_preserved_at': str(OLD)}
    dump(ROOT / 'delivery.json', delivery)
    dump(REPORT / 'Vita3K_v0.1.2_启动修正交付.json', delivery)
    for p in [Path(__file__), WORK / 'build_native.py', WORK / 'verify_vita3k_dump_header.py']:
        shutil.copyfile(p, REPORT / '本作构建与检查源码' / p.name)
    shutil.copyfile(WORK / 'native_v0_1_2/dump_reader_verification.json',
                    REPORT / '启动故障_20261205/v0.1.2_导出路径隔离复核.json')
    print('DONE: both new packages verified; live files unchanged.', flush=True)


if __name__ == '__main__':
    main()
