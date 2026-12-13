from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
from pathlib import Path
from fontTools.ttLib import TTFont
WORK = Path(__file__).resolve().parents[1]
CANDIDATES = WORK / 'audit' / 'font_candidates'
ROOT = Path(_ptp_config.value('input_77d4845b06'))
SAMPLE = '彩雪晴明和泉道式神字'
SIMPLIFIED_PROBE = '简体中文测试汉字满'
FONTS = {'Noto Sans SC': CANDIDATES / 'NotoSansSC-Variable.ttf', 'Source Han Serif SC Regular': CANDIDATES / 'SourceHanSerifSC-Regular.otf', 'Source Han Serif SC SemiBold': CANDIDATES / 'SourceHanSerifSC-SemiBold.otf', 'LXGW WenKai Light': ROOT / 'LXGWWenKai-Light.ttf', 'LXGW WenKai Medium': ROOT / 'LXGWWenKai-Medium.ttf', 'LXGW Neo ZhiSong Plus': CANDIDATES / 'LXGWNeoZhiSongPlus.ttf', 'Yozai Light': CANDIDATES / 'Yozai-Light-v0.868.ttf', 'Yozai Medium': CANDIDATES / 'Yozai-Medium-v0.868.ttf', 'Xiaolai': CANDIDATES / 'Xiaolai-v3.126.ttf', 'LXGW Marker Gothic': CANDIDATES / 'LXGW-MarkerGothic-v1.012' / 'LXGWMarkerGothic-Regular.ttf', 'ChillRound M': CANDIDATES / 'ChillRoundM_v1.805' / 'ChillRoundM.ttf', 'ChillRound F Regular': CANDIDATES / 'ChillRoundF_v3.200' / 'ChillRoundFRegular.ttf', 'ChillRound F Bold': CANDIDATES / 'ChillRoundF_v3.200' / 'ChillRoundFBold.ttf', 'GenSenRounded TC Regular': CANDIDATES / 'GenSenRounded2TC-v2.100' / 'GenSenRounded2TC-R.otf', 'GenSenRounded TC Medium': CANDIDATES / 'GenSenRounded2TC-v2.100' / 'GenSenRounded2TC-M.otf', 'ZCOOL XiaoWei': CANDIDATES / 'ZCOOLXiaoWei' / 'ZCOOLXiaoWei-Regular.ttf', 'ZCOOL KuaiLe': CANDIDATES / 'ZCOOLKuaiLe' / 'ZCOOLKuaiLe-Regular.ttf', 'ZCOOL QingKe HuangYou': CANDIDATES / 'ZCOOLQingKeHuangYou' / 'ZCOOLQingKeHuangYou-Regular.ttf', 'Ma Shan Zheng': CANDIDATES / 'MaShanZheng' / 'MaShanZheng-Regular.ttf'}

def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        while (chunk := stream.read(1024 * 1024)):
            digest.update(chunk)
    return digest.hexdigest()

def main() -> None:
    entries = []
    for name, path in FONTS.items():
        if not path.is_file():
            entries.append({'name': name, 'file': str(path), 'status': 'not_downloaded'})
            continue
        font = TTFont(path, lazy=True)
        cmap = font.getBestCmap() or {}
        missing = sorted(set(SAMPLE + SIMPLIFIED_PROBE) - {chr(codepoint) for codepoint in cmap})
        entries.append({'name': name, 'file': str(path), 'bytes': path.stat().st_size, 'sha256': sha256(path), 'cmap_codepoint_count': len(cmap), 'game_sample': SAMPLE, 'game_sample_missing': sorted(set(SAMPLE) - {chr(cp) for cp in cmap}), 'simplified_probe': SIMPLIFIED_PROBE, 'simplified_probe_missing': sorted(set(SIMPLIFIED_PROBE) - {chr(cp) for cp in cmap}), 'missing_any_probe': missing, 'status': 'pass' if not missing else 'missing_probe_glyphs'})
        font.close()
        print(f"{name}: {entries[-1]['status']}", flush=True)
    report = {'sample': SAMPLE, 'simplified_probe': SIMPLIFIED_PROBE, 'candidates': entries}
    output = CANDIDATES / 'glyph_coverage_report.json'
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(str(output), flush=True)
if __name__ == '__main__':
    main()
