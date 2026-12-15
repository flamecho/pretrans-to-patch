from pathlib import Path
import sys
import json
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps')]
from fontTools.ttLib import TTFont
from PIL import ImageFont
SHARED = WORK.parent / 'resources/fonts'
FONTS = {'Sans-Light': SHARED / 'source-han-sans/SourceHanSansSC-Light.otf', 'Sans-Regular': SHARED / 'source-han-sans/SourceHanSansSC-Regular.otf', 'Round-Regular': SHARED / 'chill-round-v3.200/ChillRoundFRegular.otf', 'Round-Bold': SHARED / 'chill-round-v3.200/ChillRoundFBold.otf', 'Serif-Regular': SHARED / 'source-han-serif/SourceHanSerifSC-Regular.otf', 'Round-VF': SHARED / 'TYB_MAIN_ChillRound_official_20261204/ChillRoundF.ttf', 'HalfRound': SHARED / 'Yamiiro_NS_candidates_20261205/ChillRoundM.ttf'}
if __name__ == '__main__':
    result = {}
    for key, path in FONTS.items():
        with TTFont(path) as font:
            axes = [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in font['fvar'].axes] if 'fvar' in font else []
            info = {'path': str(path), 'weight': font['OS/2'].usWeightClass, 'axes': axes, 'version': font['name'].getDebugName(5), 'cmap': len(font.getBestCmap()), 'metrics': {}}
        for size in (48, 49, 50, 51, 52):
            f = ImageFont.truetype(str(path), size)
            info['metrics'][size] = {c: {'bbox': f.getbbox(c, anchor='ls'), 'advance': f.getlength(c)} for c in '世界生命心音未来少年，。！？gAj'}
        result[key] = info
        print(key, info['weight'], info['axes'], info['version'])
        print(json.dumps(info['metrics'][50], ensure_ascii=False))
    (WORK / 'font_research/candidate_metrics.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
