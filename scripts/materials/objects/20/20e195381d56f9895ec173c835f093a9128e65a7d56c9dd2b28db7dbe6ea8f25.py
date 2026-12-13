"""Publish only the verified candidate, keeping all old releases intact."""
import _ptp_source_config_040fbff805 as _ptp_config
import shutil
from project import *

def main():
    build = load(WORK / 'release_build.json')
    verification = load(WORK / 'release_verification.json')
    candidate, destination = (Path(build['candidate']), Path(build['destination']))
    assert verification['status'] == 'PASS'
    assert file_sha(candidate) == verification['sha256'] == build['sha256']
    intake = load(WORK / 'intake.json')
    assert file_sha(SOURCE) == intake['source']['sha256']
    assert file_sha(BASELINE) == intake['baseline']['sha256']
    assert file_sha(DATABASE) == intake['database']['sha256']
    assert not destination.exists(), 'Never replace an existing release'
    destination.parent.mkdir(parents=True, exist_ok=True)
    with candidate.open('rb') as src, destination.open('xb') as dst:
        shutil.copyfileobj(src, dst, 4 * 1024 * 1024)
    assert file_sha(destination) == verification['sha256']
    verification['verified_candidate'] = verification['archive']
    verification['archive'] = str(destination)
    verification['published_copy_hash_matches_verified_bytes'] = True
    verification['acceptance'] = 'awaiting user runtime acceptance; no cleanup authorized'
    save(REPORT / '最终压缩包独立校验.json', verification)
    save(REPORT / '交付清单.json', verification)
    layout_review = load(REPORT / '软换行语义复核.json')
    report = f"{_ptp_config.value('text_data_84c8c259a6')}{destination}`\n- 大小：{destination.stat().st_size:,} 字节（约 {destination.stat().st_size / 1024 / 1024:.2f} MiB）。\n- SHA-256：`{verification['sha256']}`。\n- Switch Title ID：{TITLE}{_ptp_config.value('text_data_35169466a2')}"
    (REPORT / '交付报告.md').write_text(report, 'utf-8')
    save(WORK / 'delivery.json', verification)
    progress(f"制作完成并交付至NS目录：{destination.name}；{destination.stat().st_size:,}字节，SHA-256 {verification['sha256']}。静态校验通过，待用户实机验收；未清理临时文件。")
    print(str(destination))
if __name__ == '__main__':
    main()
