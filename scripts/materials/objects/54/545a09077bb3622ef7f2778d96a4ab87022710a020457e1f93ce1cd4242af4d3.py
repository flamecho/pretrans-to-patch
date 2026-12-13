"""Deliver only a fully checked sealed patch archive, retaining all inputs/history."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
import argparse
import hashlib
import json
import shutil
import sys
import zipfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resume_intake import WORK, REPORT, save, progress
DELIVERY = Path(_ptp_config.value('input_2833992977'))

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sealed-report', type=Path, required=True)
    args = parser.parse_args()
    sealed = read(args.sealed_report)
    assert sealed['status'] == 'PASS_PATCH_ONLY_SEALED_APPLICATION'
    assert sealed['three_layouts_passed'] and sealed['eight_negative_cases_rejected']
    assert sealed['runtime_tested'] is False and sealed['game_launched'] is False
    assert sealed['ready_for_owner_delivery']
    native = read(REPORT / 'agent_native/final-native-verification.json')
    independent = read(REPORT / 'agent_text/final-native-r3-readback.json')
    wording = read(REPORT / 'final-wording-layout-audit.json')
    font = read(REPORT / 'font-build.json')
    orthography = read(REPORT / 'final-simplified-orthography-audit.json')
    assert native['status'] == 'PASS_STATIC_NATIVE_AND_ISOLATED_CPU'
    assert independent['success'] and independent['native_cpu_report_present']
    assert independent['data_sha256'] == sha(WORK / 'build/native/DATA.DAT')
    assert independent['eboot_sha256'] == sha(WORK / 'build/native/EBOOT.BIN')
    assert wording['revision'] == 'r3' and wording['flattened_text_exact']
    assert wording['frozen_sha256'] == sha(REPORT / 'translation-frozen.json')
    assert wording['layout_sha256'] == sha(REPORT / 'translation-layout.json')
    assert not font['cmap_missing'] and (not orthography['remaining_candidates'])
    assert native['archive']['all_offsets_2048_aligned']
    assert native['archive']['raw_bytes_outside_declared_writes_exact']
    assert native['elf']['decrypted_readback_exact']
    assert native['names_and_layout']['body_cases'] == 10238
    assert native['names_and_layout']['dynamic_occurrences'] == 631
    intake = read(REPORT / 'source-intake.json')
    assert sha(intake['iso']['path']) == intake['iso']['sha256']
    assert sha(intake['donor']['path']) == intake['donor']['sha256']
    source = Path(sealed['archive'])
    assert source.is_file() and source.stat().st_size == sealed['bytes'] and (sha(source) == sealed['sha256'])
    with zipfile.ZipFile(source) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        assert len(names) == len(set(names)) and all(('/' not in n and '\\' not in n for n in names))
        assert not any((Path(n).suffix.lower() in ('.iso', '.cso', '.bin', '.dat', '.elf') for n in names))
        public = json.loads(archive.read('release_manifest.json'))
        assert public['disc_id'] == 'ULJM06203' and public['runtime_tested'] is False
        assert public['installer_sha256'] == sealed['exe_sha256']
        targets = {r['path'].upper(): r['target_sha256'] for r in public['changed_files']}
        assert targets['/PSP_GAME/USRDIR/DATA.DAT'] == independent['data_sha256']
        assert targets['/PSP_GAME/SYSDIR/EBOOT.BIN'] == independent['eboot_sha256']
    DELIVERY.mkdir(exist_ok=True)
    target = DELIVERY / 'Solomon_Ring_Water_PSP_简体中文补丁_20261207.zip'
    if target.exists():
        target = DELIVERY / (target.stem + '_' + datetime.now().strftime('%H%M%S') + '.zip')
    with source.open('rb') as before, target.open('xb') as after:
        shutil.copyfileobj(before, after, 8 << 20)
    assert sha(target) == sealed['sha256']
    checksum = target.with_name(target.name + '.sha256')
    with checksum.open('x', encoding='utf-8') as stream:
        stream.write(f"{sealed['sha256']}  {target.name}\n")
    final = {**sealed, 'archive': str(target), 'candidate_archive': str(source), 'delivered_at': datetime.now().astimezone().isoformat(timespec='seconds'), 'disc_id': 'ULJM06203', 'nonempty_messages': 10238, 'message_slots': 10239, 'visible_ui_rows': 209, 'dynamic_name_occurrences': 631, 'font': 'Source Han Sans SC Medium 500; same accepted Earth/Wind/Fire glyphs', 'font_repertoire': font['repertoire'], 'font_missing_glyphs': 0, 'layout_flat_text_identical': True, 'full_human_proofread': False, 'original_iso_and_database_preserved': True, 'cleanup_performed': False, 'final_native_report_sha256': sha(REPORT / 'agent_native/final-native-verification.json'), 'final_wording_sha256': wording['frozen_sha256'], 'final_layout_sha256': wording['layout_sha256']}
    save('最终交付.json', final)
    state = read(REPORT / '当前状态.json')
    state.update(phase='delivered_static_and_packaged_application_verified', patch_produced=True, release_built=True, release_path=str(target), user_accepted=False, runtime_tested=False, final_release=final, next='User runtime acceptance; no game/emulator/hardware launched by agent')
    save('当前状态.json', state)
    text = f"# Solomon's Ring 水之章 PSP 简体中文补丁交付\n\n## 成品与使用\n\n- 成品：`{target}`\n- 大小：{final['bytes']:,} 字节；SHA256：`{final['sha256']}{_ptp_config.value('text_data_e623ba048c')}{font['repertoire']}{_ptp_config.value('text_data_9001c6720d')}"
    (REPORT / '最终交付说明.md').write_text(text, encoding='utf-8')
    progress(f"水之章补丁完成并复制到指定PSP目录：{target}；{final['bytes']}字节，SHA256 {final['sha256']}。最终包实际EXE三布局/8反例、原生与全文回读通过；runtime_tested=false，原盘/译库/前三部成品保留，未清理。")
    print(json.dumps(final, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
