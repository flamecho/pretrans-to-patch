"""Candidate-only raster settings, calibrated to this build's 38px atlases."""
from functools import lru_cache
import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
from project import ROOT
CELL = 38
PADDING = 10
SUPERSAMPLE = 8
CACHE = ROOT / 'resources/fonts/Tsukikage_Moratorium_candidates_20261206'
CONFIG = [{'resource': 'FONTMARU', 'label': '霞鹜975圆体 SC 400W（微调细）', 'font': str(CACHE / 'LXGW975YuanSC-400W.ttf'), 'size_px': 38, 'origin_x': 0, 'baseline_y': 34, 'alpha_gain': 1.0, 'contour_inset_px': 0.25}, {'resource': 'FONTKIRO', 'label': '悠哉手写体 Medium', 'font': str(CACHE / 'Yozai-Medium.ttf'), 'size_px': 37, 'origin_x': 0, 'baseline_y': 32.5, 'alpha_gain': 1.0}, {'resource': 'FONTMIN', 'label': '思源宋体 SC Light（提白）', 'font': str(CACHE / 'SourceHanSerifSC-Light.otf'), 'size_px': 38, 'origin_x': 0, 'baseline_y': 34, 'alpha_gain': 1.5}]

@lru_cache(maxsize=16)
def vector_font(path, size):
    return ImageFont.truetype(path, round(size * SUPERSAMPLE))

def raster(character, parameters):
    high = SUPERSAMPLE
    side = CELL + 2 * PADDING
    mask = Image.new('L', (side * high, side * high), 0)
    draw = ImageDraw.Draw(mask)
    draw.text((round((PADDING + parameters['origin_x']) * high), round((PADDING + parameters['baseline_y']) * high)), character, font=vector_font(parameters['font'], parameters['size_px']), anchor='ls', fill=255)
    inset = parameters.get('contour_inset_px', 0)
    if inset:
        radius = round(inset * high)
        assert radius / high == inset
        yy, xx = np.ogrid[-radius:radius + 1, -radius:radius + 1]
        footprint = xx * xx + yy * yy <= radius * radius
        mask = Image.fromarray(ndimage.grey_erosion(np.asarray(mask), footprint=footprint, mode='constant', cval=0))
    low = mask.resize((side, side), Image.Resampling.BOX)
    bounds = low.getbbox()
    outside = bool(bounds and (bounds[0] < PADDING or bounds[1] < PADDING or bounds[2] > PADDING + CELL or (bounds[3] > PADDING + CELL)))
    alpha = low.crop((PADDING, PADDING, PADDING + CELL, PADDING + CELL))
    gain = parameters.get('alpha_gain', 1)
    if gain != 1:
        alpha = alpha.point([min(255, round(value * gain)) for value in range(256)])
    tile = Image.new('RGBA', (CELL, CELL), (255, 255, 255, 0))
    tile.putalpha(alpha)
    return (tile, {'ink_box': alpha.getbbox(), 'outside_cell': outside, 'unclipped_ink_box': None if not bounds else [v - PADDING for v in bounds], 'coverage_sum': sum(alpha.get_flattened_data()) / 255, 'opaque_pixels': sum((v == 255 for v in alpha.get_flattened_data())), 'baked_outline_px': 0, 'synthetic_embolden_px': 0, 'contour_inset_px': inset, 'alpha_gain': gain, 'rgb_fill': [255, 255, 255]})
