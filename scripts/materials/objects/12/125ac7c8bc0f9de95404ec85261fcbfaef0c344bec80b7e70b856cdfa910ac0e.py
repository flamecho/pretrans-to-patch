"""Rebuild only the isolated v0.1.2 authenticated install mirror."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_cef921c101 as _ptp_config
import json
import os
import subprocess
from hyakki_intake import WORK, REPORT, progress, save_json, sha256
from hyakki_build_pgd import rebuild, verify

def main():
    root = WORK / 'build_v0_1_2'
    source = WORK / 'iso_extract/DATA0.DNS'
    plain = root / 'replacements/PSP_GAME/USRDIR/DATA/DATA0.cpk'
    target = root / 'replacements/PSP_GAME/INSDIR/DATA0.DNS'
    assert not target.exists()
    original = json.loads((REPORT / 'pgd_rebuild_proof.json').read_text('utf-8'))
    assert original['noop_exact']
    rebuild(source, plain, target, False)
    proof = verify(target, plain)
    independent = root / 'pgd_independent'
    independent.mkdir()
    linked = independent / 'DATA0.v0.1.2.DNS'
    os.link(target, linked)
    result = subprocess.run([_ptp_config.value('input_f228286796'), linked.name], cwd=independent, capture_output=True, check=True)
    (independent / 'decode.log').write_bytes(result.stdout + result.stderr)
    decoded = linked.with_name(linked.name + '.decrypt')
    assert decoded.read_bytes() == plain.read_bytes()
    output = {'status': 'PASS', 'inherited_original_noop_proof': str(REPORT / 'pgd_rebuild_proof.json'), 'inherited_original_noop_proof_sha256': sha256((REPORT / 'pgd_rebuild_proof.json').read_bytes()), 'rebuilt': proof, 'independent_c_decryption_exact': True, 'disc_cpk_and_install_plaintext_identical': True, 'runtime_tested': False}
    save_json(root / 'pgd_rebuild_proof_v0.1.2.json', output)
    save_json(REPORT / 'pgd_rebuild_proof_v0.1.2.json', output)
    eboot = root / 'replacements/PSP_GAME/SYSDIR/EBOOT.BIN'
    eboot.parent.mkdir(parents=True)
    data = (WORK / 'build/replacements/PSP_GAME/SYSDIR/EBOOT.BIN').read_bytes()
    assert sha256(data) == '6011bdb15367958476d5a8b16da9f4a1436de7f2134d24c4dfe5779813797815'
    eboot.write_bytes(data)
    progress(f"v0.1.2安装缓存通过全部{proof['authenticated_blocks']}块认证及独立C解密回读，EBOOT沿用v0.1.1原字节。")
    print(json.dumps({'status': 'PASS', 'dns_sha256': proof['sha256'], 'eboot_reused_exact': True}, indent=2))
if __name__ == '__main__':
    main()
