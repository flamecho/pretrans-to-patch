"""Read the user's FAN source into an isolated audit copy; never deploy."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_c2377310ae as _ptp_config
from dual_common import *
import base64
import contextlib
import io
import os
import subprocess
source = Path(_ptp_config.value('input_861fb59861'))
sys.path.insert(0, _ptp_config.value('input_ce448638a6'))
import keyflate
work = W / 'fan_original'
work.mkdir(exist_ok=True)
pkg = next(source.glob('*.pkg'))
source_lock = dict(source=str(pkg), bytes=pkg.stat().st_size, sha256=sha(pkg))
save(work / 'source-package-lock.json', source_lock)
alias = work / 'input.pkg'
if alias.exists():
    assert sha(alias) == source_lock['sha256']
else:
    os.link(pkg, alias)
rif = (source / 'work.bin').read_bytes()
assert len(rif) == 512
with contextlib.redirect_stdout(io.StringIO()):
    local_license = base64.b64encode(keyflate.deflate_key(rif)).decode('ascii').rstrip('=')
target = work / 'pkg'
target.mkdir(exist_ok=True)
app = target / 'app/PCSG01049'
original = work / 'original'
if not (app / 'archive.psarc').exists():
    assert not any(target.iterdir()), 'Partial extraction: inspect before retry.'
    log('独立解包FAN原始PKG，核对其原生纹理读取路径和原版字库；原游戏、旧成品和安装目录均只读。')
    result = subprocess.run([_ptp_config.value('input_b3c778396a'), '-x', str(alias), local_license], cwd=target, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert result.returncode == 0, 'PKG extraction failed; inspect isolated files before retry.'
if not (original / 'archive.psarc').exists():
    assert not original.exists(), 'Partial PFS extraction: inspect before retry.'
    result = subprocess.run([_ptp_config.value('input_c29ac1dc0e'), '-i', str(app), '-o', str(original), '-z', local_license, '-f', 'cma.henkaku.xyz'], cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert result.returncode == 0, 'PFS extraction failed; inspect isolated files before retry.'
expected = {'archive.psarc': 'b5ebeb3c550b2ebbbe202dcff3f2b43c2ed496847137b338a118dc332e648241', 'Media/Managed/Assembly-CSharp.dll': '4f7d1038635fb3b289c3f365e3764871af5b169cf830eece5dbc81e011014a36', 'Media/Modules/MonoAssembliesPSP2.suprx': '00c80c3b645c21357703a6eb26b4c34c366bc901fcbf95db052816a23b68d60d', 'eboot.bin': '74ae3e19bb4d47c64bb5571d21f200210125876c6e3e711e39d1d979eaee1f36'}
for rel, digest in expected.items():
    assert sha(original / rel) == digest, rel
assert sha(app / 'eboot.bin') == '2a578c902781d561aa8ea883219542d1e8d2e621740c4d907bfc22e2f70a0f9b'
save(work / 'original-file-locks.json', expected)
save(work / 'eboot-hash-domains.json', dict(pfs_encrypted_sha256=sha(app / 'eboot.bin'), pfs_decrypted_self_sha256=sha(original / 'eboot.bin'), historical_eboot_reference_is_pfs_encrypted=True, source_package_sha256=source_lock['sha256']))
log(_ptp_config.value('text_data_cdfcaf3568'))
print(json.dumps(dict(source=source_lock, original=str(original), matching_locked_files=list(expected), runtime_tested=False, license_or_key_exported=False), ensure_ascii=False, indent=2))
