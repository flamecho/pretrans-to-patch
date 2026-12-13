"""Grayscale white-fill/black-edge coverage quantization and padded bounds checks.

No font codec, palette discovery, rasterizer, fitting or cell growth is supplied.
Call with full padded masks AFTER downsampling and BEFORE cropping the cell.
Requires numpy. The palette order and transparent index come from the reader.
"""
import numpy as np

class QuantizedContourError(ValueError):

    def __init__(self, bounds, cell_box):
        self.bounds = bounds
        self.cell_box = cell_box
        super().__init__(f'visible quantized contour {bounds} exceeds cell {cell_box}')

def _palette(palette):
    colors = np.asarray(palette)
    if colors.ndim != 2 or colors.shape[1] != 4 or (not 1 <= len(colors) <= 256):
        raise ValueError('expected 1..256 RGBA entries')
    if not np.issubdtype(colors.dtype, np.integer) or np.any(colors < 0) or np.any(colors > 255):
        raise ValueError('palette channels must be integers in 0..255')
    return colors.astype(np.uint8)

def quantize_grayscale_masks(fill, edge, palette, transparent_index):
    """Nearest native (premultiplied luminance, alpha) for white fill/black edge.

    fill and edge are equal-shaped 2D uint8 coverage arrays. edge is total outer
    silhouette coverage, including the fill, not an independently composited ring.
    Other outline colors/compositing policies need a different target model.
    """
    fill, edge = (np.asarray(fill), np.asarray(edge))
    if fill.ndim != 2 or fill.shape != edge.shape or fill.dtype != np.uint8 or (edge.dtype != np.uint8):
        raise ValueError('expected matching 2D uint8 coverage masks')
    colors = _palette(palette)
    if np.any(colors[:, 0] != colors[:, 1]) or np.any(colors[:, 1] != colors[:, 2]):
        raise ValueError('this helper supports grayscale palettes only')
    if not isinstance(transparent_index, int) or not 0 <= transparent_index < len(colors):
        raise ValueError('invalid transparent index')
    if colors[transparent_index, 3] != 0:
        raise ValueError('designated transparent entry is opaque')
    a = fill.astype(np.float32) / 255
    alpha = np.maximum(fill, edge).astype(np.float32) / 255
    target = np.stack((a, alpha), axis=-1)
    rgba = colors.astype(np.float32) / 255
    native = np.stack((rgba[:, 0] * rgba[:, 3], rgba[:, 3]), axis=-1)
    result = np.argmin(((target[:, :, None] - native[None, None]) ** 2).sum(axis=-1), axis=2).astype(np.uint8)
    result[alpha == 0] = transparent_index
    return result

def assert_quantized_contour_inside(indices, palette, cell_box):
    """Check EVERY nontransparent native pixel on a padded, uncropped bitmap.

    cell_box is (left, top, right, bottom), in this bitmap's integer pixels.
    Returns full visible bounds in bitmap coordinates, or None for a blank glyph.
    The caller decides whether blank glyphs are allowed and packs only after this.
    """
    values, colors = (np.asarray(indices), _palette(palette))
    if values.ndim != 2 or not np.issubdtype(values.dtype, np.integer):
        raise ValueError('expected 2D integer indices')
    if np.any(values < 0) or np.any(values >= len(colors)):
        raise ValueError('palette index outside native table')
    if len(cell_box) != 4 or any((not isinstance(v, int) for v in cell_box)):
        raise ValueError('expected four integer cell coordinates')
    left, top, right, bottom = cell_box
    if not (0 <= left < right <= values.shape[1] and 0 <= top < bottom <= values.shape[0]):
        raise ValueError('cell outside padded bitmap')
    yy, xx = np.where(colors[values, 3] > 0)
    if not len(xx):
        return None
    bounds = (int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1)
    if bounds[0] < left or bounds[1] < top or bounds[2] > right or (bounds[3] > bottom):
        raise QuantizedContourError(bounds, tuple(cell_box))
    return bounds
