"""Versioned v1.0.2 font/soft-wrap correction; preserve existing releases."""
import _ptp_source_config_af7950bb33 as _ptp_config
import zipfile
from project import *
from cpk_stream_repack import file_sha
VERSION = '1.0.2'
OUTPUT = Path(_ptp_config.value('input_b430d1edf1'))
ARCHIVE = OUTPUT / '[NS-JP]猛獣たちとお姫様_v1.0.2_简体中文补丁_霞鹜文楷_20261205.zip'
EXEFS = 'atmosphere/exefs_patches/Beasts_zh_102_20261205/'
DURABLE = ROOT / '解析报告/猛獣たちとお姫様_数字字库及语义换行修正_20261205_v102'

def main():
    assert not ARCHIVE.exists(), ARCHIVE
    intake = load(WORK / 'intake.json')
    assert file_sha(Path(intake['release'])) == intake['release_sha256']
    cpkproof = load(WORK / 'candidate_v102/cpk_proof.json')
    payloads = {PREFIX + n: WORK / 'candidate_v102/payload' / PREFIX / n for n in cpkproof}
    payloads[EXEFS + BUILD_ID + '.ips'] = WORK / 'native_v101' / (BUILD_ID + '.ips')
    assert len(payloads) == 4
    manifest = {n: file_sha(p) for n, p in payloads.items()}
    native = load(WORK / 'native_v101/proof.json')
    report = _ptp_config.value('text_mapping_f8c4f682df')
    readme = f"猛獣たちとお姫様 for Nintendo Switch 简体中文补丁 v{VERSION}\n适用游戏：日版 v1.0.0（内部版本0）\nTitle ID：{TITLE}\nBuild ID：{BUILD_ID}{_ptp_config.value('text_data_b602f25e45')}"
    documents = {}
    with zipfile.ZipFile(intake['release']) as z:
        for name in z.namelist():
            if name.startswith('licenses/') or name in ('docs/字体来源与授权.json', 'docs/范围说明.md', 'docs/来源说明.json'):
                documents[name] = z.read(name)
        documents['docs/继承v101补译记录.json'] = z.read('docs/本轮补译记录.json')
    documents['安装说明.txt'] = readme.encode('utf-8')
    documents['docs/制作报告.json'] = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    documents['docs/数字字库修正对比.png'] = (WORK / 'previews/digits_before_after.png').read_bytes()
    documents['docs/软换行检查.json'] = (WORK / 'layout/semantic_audit.json').read_bytes()
    documents['docs/版本继承.json'] = (json.dumps({'current_version': VERSION, 'baseline_archive': intake['release'], 'baseline_sha256': intake['release_sha256'], 'translation_wording_changes': 0, 'ips_sha256': file_sha(payloads[EXEFS + BUILD_ID + '.ips']), 'previous_digit_visual_validation': 'invalidated', 'runtime_tested': False}, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    checksums = {**manifest, **{n: sha(b) for n, b in documents.items()}}
    documents['SHA256SUMS.txt'] = ''.join((f'{digest}  {name}\n' for name, digest in sorted(checksums.items()))).encode('utf-8')
    with zipfile.ZipFile(ARCHIVE, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for name, path in payloads.items():
            z.write(path, name)
        for name, data in documents.items():
            z.writestr(name, data)
    save(WORK / 'release_pending.json', {'archive': str(ARCHIVE), 'sha256': file_sha(ARCHIVE), 'bytes': ARCHIVE.stat().st_size, 'payloads': manifest, 'status': 'awaiting_final_independent_verification', 'runtime_tested': False})
    progress('v1.0.2候选包已另存指定NS目录，旧成品保持原样；接下来从压缩包独立读取验证，尚未标记完成。')
if __name__ == '__main__':
    main()
