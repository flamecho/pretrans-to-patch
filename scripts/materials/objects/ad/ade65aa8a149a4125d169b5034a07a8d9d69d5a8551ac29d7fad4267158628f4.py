"""Create the reviewable PSP release and durable audit evidence, no full ISO."""
import _ptp_source_config_af7950bb33 as _ptp_config
from collections import Counter
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from iso_patch_plan import WORK, sha
RELEASE = WORK / 'release/Jewelic_Nightmare_v1.0.0'
OUTPUT = Path(_ptp_config.value('input_de06b6076f'))
REPORT = Path(_ptp_config.value('input_ac382eeefd'))
FONTS = Path(_ptp_config.value('input_c72e68b06c'))

def write(path, text):
    path.write_text(text, encoding='utf-8-sig')

def main():
    identity = json.loads((WORK / 'reports/release_identity.json').read_text('utf-8'))
    resources = json.loads((WORK / 'reports/final_resource_readback.json').read_text('utf-8'))
    application = json.loads((WORK / 'reports/installer_application_proof.json').read_text('utf-8'))
    assert identity['target_sha256'] == application['sha256']
    assert identity['installer_sha256'] == application['installer_sha256']
    assert resources['missing_glyphs'] == 0 and resources['frozen_text_exact']
    write(RELEASE / '使用说明.txt', f"{_ptp_config.value('text_data_f7898eebb9')}{identity['source_bytes']}\nSHA256：{identity['source_sha256']}\n不支持直接将 CHD/CSO/PBP、其他修订版或已打过补丁的 ISO 当作输入。\n输入文件名可以不同，以完整内容校验为准。\n\n三、正确输出\n字节数：{identity['target_bytes']}\nSHA256：{identity['target_sha256']}{_ptp_config.value('text_data_2563c0ce3b')}")
    shutil.copyfile(FONTS / 'LICENSE-SourceHanSerif.txt', RELEASE / '字体许可证_OFL.txt')
    font_meta = json.loads((FONTS / 'FONT_PROVENANCE.json').read_text('utf-8'))
    font_public = {k: font_meta[k] for k in ['official_repository', 'license']}
    font_public['version'] = '2.003R'
    font_public['weight'] = 'Medium'
    font_public['font_sha256'] = sha(FONTS / 'SourceHanSerifSC-Medium.otf')
    write(RELEASE / '来源与验证说明.txt', f"{_ptp_config.value('text_data_3462a69948')}")
    manifest = dict(game='Jewelic Nightmare', platform='PSP', disc_id='ULJM06326', version='1.0.0', release_status='static_verified_awaiting_user_acceptance', runtime_tested=False, source={k: identity[k] for k in ['source_bytes', 'source_sha256']}, target={k: identity[k] for k in ['target_bytes', 'target_sha256']}, delta={k: identity[k] for k in ['delta_bytes', 'delta_sha256']}, resources=resources, font=font_public, translated_image_text=False, translation_source='User supplied unproofread DeepSeek-V4.1-Flash machine translation; direct supplements', installation_method='Hash-locked Windows XOR delta; create a new ISO', files={p.name: dict(bytes=p.stat().st_size, sha256=sha(p)) for p in RELEASE.iterdir() if p.is_file()})
    write(RELEASE / '发布清单.json', json.dumps(manifest, ensure_ascii=False, indent=2))
    hashes = {p.name: sha(p) for p in RELEASE.iterdir() if p.is_file() and p.name != 'SHA256SUMS.txt'}
    write(RELEASE / 'SHA256SUMS.txt', ''.join((f'{digest}  {name}\n' for name, digest in sorted(hashes.items()))))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    target = OUTPUT / '[PSP-JP]Jewelic Nightmare_v1.0.0_简体中文补丁_20261206.zip'
    assert not target.exists()
    with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for p in sorted(RELEASE.iterdir()):
            assert p.is_file()
            archive.write(p, p.name)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist()) == len(set(archive.namelist()))
        assert set(archive.namelist()) == {p.name for p in RELEASE.iterdir()}
        for name in archive.namelist():
            assert hashlib.sha256(archive.read(name)).hexdigest() == sha(RELEASE / name)
    zip_proof = dict(path=str(target), bytes=target.stat().st_size, sha256=sha(target), crc_all_passed=True, exact_member_whitelist=True, all_member_hashes=True, members=[p.name for p in RELEASE.iterdir()], runtime_tested=False)
    (WORK / 'reports/release_zip_proof.json').write_text(json.dumps(zip_proof, ensure_ascii=False, indent=2), encoding='utf-8')
    REPORT.mkdir(parents=True, exist_ok=True)
    evidence = REPORT / '最终核验'
    evidence.mkdir(exist_ok=True)
    selected = ['final_resource_readback.json', 'release_identity.json', 'release_zip_proof.json', 'installer_application_proof.json', 'iso_reference_proof.json', 'iso_patch_plan.json', 'crypto_readback_proof.json', 'native_layout_proof.json', 'name_conversion_proof.json', 'native_release_evidence.txt', 'cpk_rebuild_proof.json', 'script_write_proofs.json', 'table_write_proofs.json', 'elf_write_proof.json', 'full_native_font_proof.json', 'native_raster_v2_proof.json', 'page_path_audit.json', 'donor_intake.json', 'donor_repairs_authored.json']
    for name in selected:
        shutil.copyfile(WORK / 'reports' / name, evidence / name)
    write(REPORT / '补丁交付报告_v1.0.0.md', f"# Jewelic Nightmare PSP 汉化补丁 v1.0.0\n\n状态：静态核验及差分工具应用验证完成，等待用户游戏内验收；runtime_tested=false。\n\n补丁：`{target}`\n\n- 文件大小：{zip_proof['bytes']:,}字节\n- SHA256：`{zip_proof['sha256']}`\n- 原版：ULJM06326，{identity['source_bytes']:,}字节，SHA256 `{identity['source_sha256']}`\n- 正确汉化镜像：{identity['target_bytes']:,}字节，SHA256 `{identity['target_sha256']}{_ptp_config.value('text_data_248a491c11')}")
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat()
    intake_path = WORK / 'reports/project-intake.json'
    intake = json.loads(intake_path.read_text('utf-8'))
    intake.update(phase='RELEASE_PACKAGED_FINAL_APPLICATION_READBACK_PENDING', patch_produced=True, output=str(target), sha256=zip_proof['sha256'], updated_at=stamp)
    intake_path.write_text(json.dumps(intake, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(zip_proof, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
