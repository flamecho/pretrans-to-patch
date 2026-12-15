"""Record a durable preview checkpoint, keeping all existing releases untouched."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
DEST = ROOT / '解析报告/猛獣たちとお姫様_20261205_字体预览'

def main():
    DEST.mkdir(exist_ok=True)
    preview = WORK / 'font_preview_v1'
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    proof = json.loads((preview / 'preview_proof.json').read_text('utf-8'))
    cpu = json.loads((preview / 'native_preview_check.json').read_text('utf-8'))
    assert proof['approved'] is False and proof['sample_count'] == 10
    assert all((not p['missing'] for p in proof['profiles']))
    assert hashlib.sha256(Path(intake['release']).read_bytes()).hexdigest() == intake['release_sha256']
    sources = [WORK / 'intake.json', WORK / 'source_verification.json', WORK / 'translation_audit.json', WORK / 'font_analysis/original_fonts.json', preview / 'preview_proof.json', preview / 'native_preview_check.json', preview / '字体十字对照.png', ROOT / 'resources/fonts/BeastsPrincesses_candidates_20261205/来源与授权.json']
    manifest = {}
    for source in sources:
        target = DEST / source.name
        shutil.copyfile(source, target)
        assert target.read_bytes() == source.read_bytes()
        manifest[target.name] = hashlib.sha256(target.read_bytes()).hexdigest()
    (DEST / 'checkpoint_sha256.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = f"{_ptp_config.value('input_35f846ef97')}{cpu['build_id']}`。\n- 修改基线：`{intake['release']}`。\n- 基线 ZIP SHA-256：`{intake['release_sha256']}`。已通过 ZIP CRC，内含三份 CPK 和一份 Beasts_zh_024 IPS。\n- 译库：`{intake['translation_archive']}`，41,009 行。附带说明为 DeepSeek-V4.1-Flash 未校对机器翻译；字段名 rengong 不代表人工校对。保留原来源及授权。\n- 工作区：`{WORK}{_ptp_config.value('input_66f20c8a9d')}{proof['sample']}{_ptp_config.value('input_fc647c5215')}"
    (DEST / '阶段报告.md').write_text(report, encoding='utf-8')
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_39cf34061c')).open('a', encoding='utf-8') as f:
        f.write(f"\n- {stamp}：《猛獣たちとお姫様》十字字体对照已完成并归档到{DEST}{_ptp_config.value('text_data_6c9b9da0c5')}")
    print(DEST / '阶段报告.md')
if __name__ == '__main__':
    main()
