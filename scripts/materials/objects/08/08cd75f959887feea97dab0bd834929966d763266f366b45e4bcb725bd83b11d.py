"""Package version-locked native patch payloads with provenance and licenses."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_ddac50ad89 as _ptp_config
import shutil
import zipfile
from project import *
from cpk_stream_repack import file_sha
VERSION = '1.0.1'
OUTPUT = Path(_ptp_config.value('input_30dc4540cc'))
ARCHIVE = OUTPUT / Path(load(WORK / 'intake.json')['release']).name.replace('_v1.0.0_', '_v1.0.1_').replace('_20261124.zip', '_20261205.zip')
EXEFS = 'atmosphere/exefs_patches/Beasts_zh_101_20261205/'
DURABLE = ROOT / '解析报告/猛獣たちとお姫様_补译字体排版_20261205'

def main():
    assert not ARCHIVE.exists(), ARCHIVE
    source = load(WORK / 'intake.json')
    assert file_sha(Path(source['release'])) == source['release_sha256']
    proofs = load(WORK / 'candidate_v2/cpk_proof.json')
    payloads = {PREFIX + name: WORK / 'candidate_v2/payload' / PREFIX / name for name in proofs}
    payloads[EXEFS + BUILD_ID + '.ips'] = WORK / 'native_v101' / (BUILD_ID + '.ips')
    assert len(payloads) == 4
    manifest = {name: file_sha(path) for name, path in payloads.items()}
    native = load(WORK / 'native_v101/proof.json')
    layout = load(WORK / 'layout/proof.json')
    report = _ptp_config.value('text_mapping_3d7b0978ce')
    readme = f"猛獣たちとお姫様 for Nintendo Switch 简体中文补丁 v{VERSION}\n适用游戏：日版 v1.0.0（内部版本0）\nTitle ID：{TITLE}\nBuild ID：{BUILD_ID}{_ptp_config.value('text_data_f4193755c4')}"
    scope = _ptp_config.value('text_data_4e5735ca5f')
    provenance = _ptp_config.value('text_mapping_21fbdfd239')
    documents = _ptp_config.value('text_mapping_de486b7463')
    for label, file in (('思源宋体', 'source-han-serif_LICENSE.txt'), ('思源黑体', 'source-han-sans_LICENSE.txt'), ('寒蝉全圆体', 'ChillRound_LICENSE.txt')):
        documents['licenses/' + label + '_OFL.txt'] = (ROOT / 'resources/fonts/BeastsPrincesses_candidates_20261205' / file).read_bytes()
    checksums = {**manifest, **{n: sha(b) for n, b in documents.items()}}
    documents['SHA256SUMS.txt'] = ''.join((f'{digest}  {name}\n' for name, digest in sorted(checksums.items()))).encode()
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, path in payloads.items():
            z.write(path, name)
        for name, data in documents.items():
            z.writestr(name, data)
    save(WORK / 'release_pending.json', {'archive': str(ARCHIVE), 'sha256': file_sha(ARCHIVE), 'bytes': ARCHIVE.stat().st_size, 'payloads': manifest, 'status': 'awaiting_final_independent_verification', 'runtime_tested': False})
    progress('新版发行包已写入指定NS目录，正在最终压缩包独立回读；尚未标记制作完成。旧版、原始输入和工作区保留。')
if __name__ == '__main__':
    main()
