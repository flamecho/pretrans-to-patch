"""Adapt previously inspected UI/dependency checks to Fire, with explicit guards."""
import _ptp_source_config_b76081052e as _ptp_config
from pathlib import Path
import hashlib
import json
from resume_intake import WORK, REPORT, save, progress

def main():
    wind = Path(_ptp_config.value('input_f8d5574759'))
    references = []
    p = wind / 'verify_release_wind.py'
    code = p.read_text(encoding='utf-8')
    assert 'SOL OMON' not in code and 'SOLOMON_WIND_LAYOUT_CHECK' in code
    references.append({'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    code = code.replace('patcher_app_wind', 'patcher_app_fire').replace('Solomon_Ring_Wind_SC_Patcher', 'Solomon_Ring_Fire_SC_Patcher')
    code = code.replace('风之章', '火之章').replace('SOLOMON_WIND_LAYOUT_CHECK', 'SOLOMON_FIRE_LAYOUT_CHECK')
    code = code.replace('SC-WIND-LAYOUT-FIXTURE', 'SC-FIRE-LAYOUT-FIXTURE').replace('wind_delta_patcher', 'fire_delta_patcher')
    code = code.replace('"forbidden_strings": ["ULJM06204",', '"forbidden_strings": ["ULJM06202", "风之章", "ULJM06204",')
    (WORK / 'verify_release_fire.py').write_text(code, encoding='utf-8')
    p = wind / 'final_font_evidence.py'
    code = p.read_text(encoding='utf-8')
    references.append({'path': str(p), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()})
    assert 'common/02.bin' in code and 'common/01.bin' in code
    code = code.replace('"common/02.bin"', '"font-original/main.tx"')
    code = code.replace('(WORK / "common/01.bin").read_bytes().decode("cp932").replace("\\n", "").rstrip("\\0")', '(WORK / "font-original/glyph-list.txt").read_text(encoding="utf-8")')
    assert 'common/01.bin' not in code
    code = code.replace('from font_codec import scalar_cell, palette', _ptp_config.value('input_b5c6da9ea8'))
    code = code.replace('风之章', '火之章')
    (WORK / 'final_font_evidence_fire.py').write_text(code, encoding='utf-8')
    save('release-check-source-provenance.json', references)
    progress('补丁工具打包检查已按火之章独立适配：实际GUI/嵌入载荷/不同布局ISO/拒绝覆盖及字体最终回读预览，依赖预检通过。等待原生资源完成后执行。')
if __name__ == '__main__':
    main()
