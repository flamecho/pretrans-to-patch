"""Archive revision-two evidence and progress without touching any release."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from datetime import datetime
import hashlib
import json
from pathlib import Path
import shutil
WORK = Path(__file__).resolve().parent
ROOT = WORK.parent
SOURCE = WORK / 'font_preview_v2'
DEST = ROOT / '解析报告/猛獣たちとお姫様_20261205_字体预览/v2'

def main():
    proof = json.loads((SOURCE / 'preview_proof.json').read_text('utf-8'))
    native = json.loads((SOURCE / 'native_preview_check.json').read_text('utf-8'))
    intake = json.loads((WORK / 'intake.json').read_text('utf-8'))
    assert proof['sample_count'] == 10 and proof['revision'] == 2
    assert native['status'] == 'native_sample_lookup_and_positions_pass'
    assert proof['approved'] is False and native['runtime_tested'] is False
    assert hashlib.sha256(Path(intake['release']).read_bytes()).hexdigest() == intake['release_sha256']
    DEST.mkdir(exist_ok=True)
    files = [SOURCE / '字体十字对照_v2.png', SOURCE / 'preview_proof.json', SOURCE / 'native_preview_check.json', SOURCE / 'advfont.ffu', SOURCE / 'advfont2.ffu', SOURCE / 'sysfont.ffu', WORK / 'build_font_preview_v2.py', WORK / 'preview_raster.py', WORK / 'native_preview_check.py']
    manifest = {}
    for path in files:
        destination = DEST / path.name
        shutil.copyfile(path, destination)
        assert path.read_bytes() == destination.read_bytes()
        manifest[destination.name] = hashlib.sha256(destination.read_bytes()).hexdigest()
    (DEST / 'SHA256.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    text = _ptp_config.value('text_data_c7a5759f99')
    (DEST / '调整记录.md').write_text(text, encoding='utf-8')
    stage = DEST.parent / '阶段报告.md'
    previous = stage.read_text('utf-8')
    marker = '\n## 最新预览 v2（待确认）\n'
    if marker not in previous:
        stage.write_text(previous + marker + _ptp_config.value('text_data_4f63e61da9'), encoding='utf-8')
    stamp = datetime.now().astimezone().isoformat(timespec='seconds')
    with Path(_ptp_config.value('input_b89554277b')).open('a', encoding='utf-8') as stream:
        stream.write(f"\n- {stamp}{_ptp_config.value('text_data_8d57bb8257')}{DEST}。等待确认；原补丁SHA256不变，runtime_tested=false。\n")
    print(DEST / '字体十字对照_v2.png')
if __name__ == '__main__':
    main()
