import _ptp_source_config_2d6f900037 as _ptp_config
from pathlib import Path
import sys
WORK = Path(__file__).resolve().parent
sys.path[:0] = [str(WORK / 'pydeps'), str(WORK.parent / 'tools')]
from PIL import Image, ImageDraw, ImageFont
from candidate_metrics import FONTS, SHARED
TEXT = '世界生命心音未来少年'
TRIALS = [('GOTHIC1 原版', None, 0, 0), ('思源黑体 Light / 48', FONTS['Sans-Light'], 48, 42), ('思源黑体 Light / 50', FONTS['Sans-Light'], 50, 43), ('GOTHIC2 原版', None, 0, 0), ('寒蝉全圆体 Regular / 50', FONTS['Round-Regular'], 50, 41), ('寒蝉全圆体 Regular / 52', FONTS['Round-Regular'], 52, 42), ('GOTHIC3 原版', None, 0, 0), ('寒蝉全圆体 Bold / 50', FONTS['Round-Bold'], 50, 41), ('MINCHO 原版', None, 0, 0), ('思源宋体 Regular / 48', FONTS['Serif-Regular'], 48, 42), ('MODERN 原版', None, 0, 0), ('寒蝉半圆体 / 48', FONTS['HalfRound'], 48, 40), ('寒蝉半圆体 / 50', FONTS['HalfRound'], 50, 41), ('寒蝉半圆体 / 52', FONTS['HalfRound'], 52, 42)]
if __name__ == '__main__':
    sheet = Image.new('RGB', (1460, 1600), '#202731')
    draw = ImageDraw.Draw(sheet)
    labels = ImageFont.truetype(_ptp_config.value('input_93a534ccb8'), 21)
    for row, (label, path, size, baseline) in enumerate(TRIALS):
        draw.text((20, row * 112 + 12), label, font=labels, fill='white')
        if path:
            font = ImageFont.truetype(str(path), size)
        for index, char in enumerate(TEXT):
            if not path:
                face = label.split()[0]
                alpha = Image.open(WORK / f'font_inspection/original_{face}_{ord(char):04x}.png').crop((1, 1, 49, 49))
            else:
                alpha = Image.new('L', (48, 48))
                ImageDraw.Draw(alpha).text(((48 - size) / 2, baseline), char, font=font, fill=255, anchor='ls')
            mask = alpha.resize((96, 96), Image.Resampling.NEAREST)
            sheet.paste('white', (430 + index * 98, row * 112 + 2, 526 + index * 98, row * 112 + 98), mask)
    sheet.save(WORK / 'font_inspection/candidate_trials.png')
