import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
from datetime import datetime
from collections import Counter
import hashlib
import json
WORK = Path(__file__).resolve().parent
REPORT = Path(_ptp_config.value('input_c46fa786de'))

def main():
    now = datetime.now().astimezone().isoformat(timespec='seconds')
    intake = json.loads((REPORT / 'source-intake.json').read_text(encoding='utf-8'))
    translations = json.loads((REPORT / 'translation-intake.json').read_text(encoding='utf-8'))
    evidence_path = REPORT / '字体预览/font-preview-evidence-v2.json'
    evidence = json.loads(evidence_path.read_text(encoding='utf-8'))
    preview = REPORT / '字体预览/原版_思源黑体_十字实际字库对比_v2.png'
    state = {'time': now, 'stage': 'awaiting_requested_font_preview_confirmation', 'work': str(WORK), 'source_iso': intake['iso'], 'disc_id': 'ULJM06204', 'source_app_ver': '01.00', 'source_disc_version': '1.01', 'translation_status': dict(Counter((x['status'] for x in translations))), 'donor_provenance': 'Archive README says DeepSeek-V4.1-Flash unproofread machine translation; not relabelled human translation.', 'font_preview': {'path': str(preview), 'sha256': hashlib.sha256(preview.read_bytes()).hexdigest(), 'evidence': str(evidence_path), 'recommended': 'B: Source Han Sans SC Medium 500', 'current_required_chars': 2438, 'missing_cmap_chars': 0}, 'patch_produced': False, 'runtime_tested': False, 'next': ["Obtain user's requested preview confirmation before full font bake or patch production.", 'Trace native default-name replacement before restoring the 442 donor name markers.', 'Translate and classify 214 shared text entries, preserving @-controls and printf placeholders.', 'Trace font lookup, atlas capacity, display widths and actual page/row limits in this build.', 'Freeze wording, insert semantic soft wraps, build a native PSP delta and independently read it back.'], 'cautions': ["Historical report's 06200/339 speaker figures are not the actual present build's ID/table count.", 'PAK member offsets and typed-table row/field offsets are self-relative.', 'The filename-index delta of 10 is strongly proven for RIFF members but is not proof for every early metadata entry.', 'Shared text includes character biographies and menu/system prompts, not only nameplates.', 'Initial cmap coverage is not proof of final native glyph lookup/storage capacity; rerun after supplements.', 'v1 preview was superseded by v2; v2 retains full sample glyphs including Latin descenders.', 'Original white-alpha native glyph TX has no baked black outline. Runtime edge/color behavior remains to be traced.']}
    (REPORT / '当前状态.json').write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    text = f"# Solomon's Ring ～地の章～ PSP 汉化检查点\n\n更新时间：{now}\n\n- 当前阶段：已准备原生字库十字预览，等待用户按要求确认；没有制作或发布补丁。\n- 工作区：`{WORK}`。原版 ISO 和译库保持只读，未启动游戏或模拟器。\n- 实际版本：`ULJM06204`，APP_VER `01.00`、DISC_VERSION `1.01`；源 SHA256 `{intake['iso']['sha256']}{_ptp_config.value('text_data_67f31cf405')}{preview}{_ptp_config.value('text_data_5f2c797e9b')}"
    (REPORT / '阶段报告_字体待确认.md').write_text(text, encoding='utf-8')
    note = f"\n- {now}{_ptp_config.value('text_data_b4e5e350bf')}{REPORT / '当前状态.json'}\n"
    for path in (REPORT / '进度.md', Path(_ptp_config.value('input_9fa882e202'))):
        with path.open('a', encoding='utf-8') as stream:
            stream.write(note)
    print(json.dumps(state['font_preview'], ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
