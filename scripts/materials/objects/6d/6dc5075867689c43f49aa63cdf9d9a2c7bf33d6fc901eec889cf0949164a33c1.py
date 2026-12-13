"""Write an auditable handoff for the new-emulator startup diagnosis."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json
import shutil
from project import WORK, DURABLE, log, save, sha

def main():
    diagnostic = DURABLE / 'Vita3K启动排查_20261205'
    installed = Path(_ptp_config.value('input_6a7e809b40'))
    snapshot = diagnostic / '本轮排查源码与紧凑报告'
    snapshot.mkdir(exist_ok=True)
    sources = [WORK / 'install_original_layout_probe_20261205.py', WORK / 'decode_original_native_modules_20261205.py', WORK / 'audit_methodptr_ownership_20261205.py', WORK / 'diagnostic_aot_v67_20261205/build_original_layout_strings.py', WORK / 'diagnostic_aot_v67_20261205/original_layout_candidate.json', WORK / 'diagnostic_aot_v67_20261205/inspect_actual_aot.py', WORK / 'diagnostic_aot_v67_20261205/actual_v67_tables.json', WORK / 'diagnostic_aot_v67_20261205/build_fixed_layout_native_long_strings.py', WORK / 'diagnostic_aot_v67_20261205/native_long_strings_candidate/prototype_manifest.json', WORK / 'diagnostic_resource_audit_20261205/audit_resources.py', WORK / 'diagnostic_resource_audit_20261205/resource_carrier_audit.json', WORK / 'diagnostic_resource_audit_20261205/build_yamanote_module_fself.py', WORK / 'diagnostic_native_source_20261205/decode_readback.json']
    records = []
    for source in sources:
        assert source.is_file(), source
        destination = snapshot / source.name
        if destination.exists():
            assert sha(destination) == sha(source), 'Do not overwrite different archived evidence.'
        else:
            shutil.copyfile(source, destination)
        assert sha(source) == sha(destination)
        records.append({'source': str(source), 'archived': str(destination), 'bytes': source.stat().st_size, 'sha256': sha(source)})
    current = {name: sha(installed / name) for name in ['Media/Managed/Assembly-CSharp.dll', 'archive.psarc', 'Media/Modules/MonoAssembliesPSP2.suprx', 'eboot.bin']}
    assert current['Media/Managed/Assembly-CSharp.dll'] == '3f8f53c2fa0a8f569348a16e6a8d1c89426b8d69fe9deaba24de1249601cca1f'
    assert current['archive.psarc'] == 'cb98ecca4bc70b95332873d1b7d062f4c59783fc2423e145764342baaf42b9ab'
    save(diagnostic / '新模拟器排查阶段性归档.json', {'at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'status': 'single_dll_original_layout_probe_installed_waiting_for_user_runtime_result', 'installed_hashes': current, 'archived_evidence': records, 'original_release_preserved': True, 'runtime_tested': False, 'further_native_candidates_installed': False})
    (diagnostic / '新模拟器排查结论_待启动复测.md').write_text(_ptp_config.value('input_fafd8b0fa3'), encoding='utf-8')
    log(_ptp_config.value('text_data_47eaf85d7c'))
    print(str(diagnostic / '新模拟器排查结论_待启动复测.md'))
if __name__ == '__main__':
    main()
