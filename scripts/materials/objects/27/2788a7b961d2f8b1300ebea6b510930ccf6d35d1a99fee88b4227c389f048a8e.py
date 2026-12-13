"""Write durable v0.3.1 delivery evidence while retaining all work files."""
import _ptp_source_config_b55e1740dd as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
WORK = Path(__file__).resolve().parent
OUT = WORK / 'spacing0_v031_20261205'
DEST = Path(_ptp_config.value('input_ffc5a0a483'))

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    final = json.loads((OUT / 'final_verification.json').read_text(encoding='utf-8'))
    assert final['status'] == 'PASS'
    patch = Path(final['archive'])
    assert sha(patch.read_bytes()) == final['sha256']
    DEST.mkdir(exist_ok=True)
    files = ('spacing_change_manifest.json', 'native_layout_verification.json', 'native_layout_failures.json', 'short_final_rows.json', 'release_record.json', 'final_verification.json', 'layout_verify.log', 'package_build.log', 'package_verify.log')
    for name in files:
        target = DEST / name
        assert not target.exists(), target
        shutil.copy2(OUT / name, target)
        assert target.read_bytes() == (OUT / name).read_bytes()
    comparison = WORK / 'body_spacing_preview_20261205/正文十字_字距6与0对比.png'
    shutil.copy2(comparison, DEST / comparison.name)
    with zipfile.ZipFile(DEST / '本作修订源码.zip', 'x', zipfile.ZIP_DEFLATED) as z:
        for name in ('apply_spacing_zero.py', 'verify_spacing_zero.py', 'package_spacing_zero.py', 'verify_spacing_package.py', 'preview_body_spacing.py', 'preview_body_spacing_tight.py', 'record_spacing_release.py'):
            z.write(WORK / name, name)
    counts = final['full_native_layout']['counts']
    report = f"# Glass Heart Princess NS v0.3.1 字距修订\n\n日期：2026年12月5日。用户回复“可以”批准字距6→0的十字对比，尚未进行最终游戏内验收。`runtime_tested: false`。\n\n## 成品\n\n- 补丁：`{patch}`\n- 大小：{final['bytes']:,}字节。\n- SHA-256：`{final['sha256']}{_ptp_config.value('text_data_82a3af094a')}{counts['body']:,}例、回看{counts['log']:,}例、全屏{counts['novel']:,}{_ptp_config.value('text_data_6edcdc313c')}{final['full_native_layout']['short_final_rows']}{_ptp_config.value('input_4568c7f087')}"
    (DEST / '交付报告.md').write_text(report, encoding='utf-8', newline='\n')
    print(json.dumps({'report': str(DEST / '交付报告.md'), 'patch': str(patch), 'sha256': final['sha256'], 'work_preserved': True}, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
