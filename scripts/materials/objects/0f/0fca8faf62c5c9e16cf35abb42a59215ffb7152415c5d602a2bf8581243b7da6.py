"""Preserve the font-approval checkpoint without producing a patch."""
import _ptp_source_config_2e42e111e8 as _ptp_config
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import shutil
WORK = Path(__file__).resolve().parent
DEST = Path(_ptp_config.value('input_d0dea88f2b'))

def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(part)
    return h.hexdigest()

def main():
    assert not DEST.exists(), 'Inspect any existing checkpoint instead of replacing it'
    DEST.mkdir()
    samples = DEST / '字体样本'
    samples.mkdir()
    manifest = json.loads((WORK / 'previews/font_approval_v1/font_approval_manifest.json').read_text('utf-8'))
    output = []
    labels = {'msgfont.ffu': '正文', 'sysfont.ffu': '系统', 'utf_msgfont.ffu': 'UTF'}
    for row in manifest:
        image = Path(row['preview_png'])
        sample = Path(row['sample_ffu'])
        assert sha(image) == row['preview_sha256'] and sha(sample) == row['sample_ffu_sha256']
        dest_image = DEST / ('字体对比_' + labels[row['member']] + '.png')
        dest_sample = samples / sample.name
        shutil.copy2(image, dest_image)
        shutil.copy2(sample, dest_sample)
        assert sha(dest_image) == sha(image) and sha(dest_sample) == sha(sample)
        output.append(dict(row, durable_preview_png=str(dest_image), durable_sample_ffu=str(dest_sample)))
    for source in [WORK / 'source_verification.json', WORK / 'reports/carrier_summary.json', WORK / 'reports/original_fonts.json', WORK / 'reports/candidate_cmap_preflight.json', Path(_ptp_config.value('input_b6fc25b43f'))]:
        shutil.copy2(source, DEST / source.name)
        assert sha(source) == sha(DEST / source.name)
    donor = json.loads((WORK / 'reports/donor_intake.json').read_text('utf-8'))
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    checkpoint = {'status': 'AWAITING_FONT_APPROVAL', 'recorded': stamp, 'runtime_tested': False, 'font_preview_approved': False, 'patch_produced': False, 'work': str(WORK), 'samples': output, 'donor_rows': donor['rows'], 'donor_provenance': donor['documents'], 'next_steps': ["Wait for user's approval of actual ten-character comparisons", 'Audit all script/native/table display surfaces and dynamic names/voice keys', 'Review database candidates and directly translate missing fields', 'Freeze wording, verify native width and soft-break-only layout', 'Build a versioned Atmosphere patch and independently read back final ZIP']}
    (DEST / '字体确认检查点.json').write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    text = f"# 戦場の円舞曲 NS 补译排版进度\n\n时间：{stamp}。状态：**等待用户确认十字字体预览；未制作新补丁**。\n\n- 工作区：`{WORK}{_ptp_config.value('input_65aad8e9d7')}"
    (DEST / '进度与字体预览.md').write_text(text, encoding='utf-8')
    (WORK / 'preview_checkpoint.json').write_text(json.dumps({'status': checkpoint['status'], 'report': str(DEST / '进度与字体预览.md'), 'checkpoint': str(DEST / '字体确认检查点.json')}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'status': checkpoint['status'], 'report': str(DEST / '进度与字体预览.md'), 'images': [row['durable_preview_png'] for row in output]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
