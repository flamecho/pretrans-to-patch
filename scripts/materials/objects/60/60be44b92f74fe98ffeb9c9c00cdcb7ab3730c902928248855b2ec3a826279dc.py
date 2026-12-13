"""Bind current final files to completed native CPU evidence without rerunning it."""
import _ptp_source_config_b76081052e as _ptp_config
from datetime import datetime
from pathlib import Path
import hashlib
import json
WORK = Path(_ptp_config.value('input_fad552b589'))
REPORT = Path(_ptp_config.value('input_99959a4aca'))

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def main():
    path = REPORT / 'agent_native/final-native-verification.json'
    cpu = json.loads(path.read_text(encoding='utf-8'))
    assert cpu['status'] == 'PASS_STATIC_NATIVE_AND_ISOLATED_CPU' and (not cpu['runtime_tested'])
    hashes = cpu['input_hashes']
    current = {'resource_build': REPORT / 'resource-build.json', 'data': WORK / 'build/native/DATA.DAT', 'eboot': WORK / 'build/native/EBOOT.BIN', 'elf': WORK / 'build/native/EBOOT.edited.elf', 'font_map': REPORT / 'glyph-map.json', 'messages': WORK / 'build/text/pct_mess.dat', 'ui_layout': REPORT / 'agent_native/translation-ui-layout.json', 'translation_frozen_r3': REPORT / 'translation-frozen.json', 'translation_layout_r3': REPORT / 'translation-layout.json'}
    actual = {key: sha(value) for key, value in current.items()}
    for key, digest in actual.items():
        assert hashes[key] == digest, (key, hashes[key], digest)
    expected_verifier = 'a2cefbf0b692345118061b65ebfb0a58064b59ded914120d9d478f7a887d5347'
    verifier_path = WORK / 'agent_text/verify_final_iso.py'
    assert sha(verifier_path) == expected_verifier
    evidence_path = REPORT / 'agent_text/final-native-r3-readback.json'
    evidence = json.loads(evidence_path.read_text(encoding='utf-8'))
    assert evidence['success'] and evidence['native_cpu_same_resource_hashes_bound']
    assert evidence['native_cpu_report_sha256'] == sha(path)
    assert evidence['data_sha256'] == actual['data']
    result = {'success': True, 'verified_at': datetime.now().astimezone().isoformat(timespec='seconds'), 'native_cpu_report': str(path), 'native_cpu_report_sha256': sha(path), 'bound_final_input_hashes': actual, 'input_paths': {key: str(value) for key, value in current.items()}, 'verifier_script_sha256': expected_verifier, 'independent_native_readback_sha256': sha(evidence_path), 'full_native_cpu_execution_repeated_here': False, 'runtime_tested': False}
    output = REPORT / 'agent_text/final-native-cpu-r3-binding.json'
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
