"""Natural-proportion rounded-stroke raster for the documented grayscale UF subset.

Pillow/numpy required. This does not select font assets/size/advance, grow cells,
modify headers, detect missing cmap entries or establish native color semantics.
The caller owns those checks and independently decodes the written font bytes.
"""
from functools import lru_cache
import math


class GlyphClippingError(ValueError):
    def __init__(self, bounds, cell):
        self.bounds = bounds  # x0,y0,x1,y1 in cell pixels, including meaningful outline.
        self.cell = cell
        super().__init__(f"meaningful glyph ink {bounds} exceeds cell {cell}")


@lru_cache(maxsize=64)
def _font(path, size):
    from PIL import ImageFont
    return ImageFont.truetype(path, size)


def bake_glyph_round(char, font_path, width, height, palette, *,
                     raster_size, baseline, embolden=0.0, outline=0.0,
                     outline_gray=0, outline_alpha=255, edge_softness=0.0,
                     centering="advance", supersample=4, thinning=0.0, x_offset=0.0,
                     fill_softness=0.0, thinning_mode="square"):
    """Bake a single character without stretch or per-character vertical centering.

    centering='advance' uses the TTF's natural advance for proportional Latin;
    'em' uses the raster em, useful when reproducing an approved earlier sample.
    GlyphClippingError.bounds exposes both axes; do not retry width indefinitely
    for a vertical failure. Growing a cell is the title adapter's decision.
    Optional thinning applies equally to fill and outer masks. Circular thinning
    needs scipy; default arguments retain the earlier square-free raster path.
    """
    import numpy as np
    from PIL import Image, ImageDraw, ImageFilter
    if len(char) != 1 or not (0 < width <= 255 and 0 < height <= 255):
        raise ValueError("invalid character or u8 glyph dimensions")
    if centering not in ("advance", "em") or supersample not in (1, 2, 4, 8, 16):
        raise ValueError("unsupported anchor or supersampling")
    if thinning_mode not in ("square", "circle"):
        raise ValueError("unsupported thinning mode")
    if not all(math.isfinite(v) for v in (raster_size, baseline, embolden, outline,
                                         edge_softness, fill_softness, thinning, x_offset)):
        raise ValueError("nonfinite raster settings")
    if raster_size <= 0 or min(embolden, outline, edge_softness, fill_softness, thinning) < 0:
        raise ValueError("invalid raster or stroke size")
    if not (0 <= outline_gray <= 255 and 0 <= outline_alpha <= 255):
        raise ValueError("invalid outline color")
    if (len(palette) != 16 or any(len(c) != 4 or any(not 0 <= v <= 255 for v in c) for c in palette)
            or any(c[0] != c[1] or c[0] != c[2] for c in palette)):
        raise ValueError("expected sixteen grayscale RGBA palette entries")
    transparent = next((i for i, c in enumerate(palette) if c[3] == 0), None)
    if transparent is None or (255,255,255,255) not in [tuple(c) for c in palette]:
        raise ValueError("palette needs transparent and opaque white entries")
    scale = supersample
    font = _font(str(font_path), max(1, round(raster_size*scale)))
    stroke = round((embolden+outline)*scale)
    length = font.getlength(char)/scale if centering == "advance" else raster_size
    x = (width-length)/2 + x_offset
    bbox = font.getbbox(char, anchor="ls", stroke_width=stroke)
    # Ensure the diagnostic canvas itself cannot silently crop outlying ink.
    extent = (x+bbox[0]/scale, baseline+bbox[1]/scale,
              x+bbox[2]/scale, baseline+bbox[3]/scale)
    pad = max(8, math.ceil(max(-extent[0], -extent[1], extent[2]-width,
                               extent[3]-height, 0) + 4*max(edge_softness,fill_softness)) + 2)
    fill = Image.new("L", ((width+2*pad)*scale, (height+2*pad)*scale))
    edge = Image.new("L", fill.size)
    xy = ((pad+x)*scale, (pad+baseline)*scale)
    ImageDraw.Draw(fill).text(xy, char, font=font, anchor="ls", fill=255,
                              stroke_width=round(embolden*scale), stroke_fill=255)
    ImageDraw.Draw(edge).text(xy, char, font=font, anchor="ls", fill=255,
                              stroke_width=stroke, stroke_fill=255)
    if thinning:
        radius = round(thinning*scale)
        if radius:
            if thinning_mode == "square":
                fill = fill.filter(ImageFilter.MinFilter(2*radius+1))
                edge = edge.filter(ImageFilter.MinFilter(2*radius+1))
            else:
                from scipy.ndimage import grey_erosion
                yy, xx = np.ogrid[-radius:radius+1, -radius:radius+1]
                footprint = xx*xx + yy*yy <= radius*radius
                fill = Image.fromarray(grey_erosion(np.asarray(fill), footprint=footprint))
                edge = Image.fromarray(grey_erosion(np.asarray(edge), footprint=footprint))
    if fill_softness:
        fill = fill.filter(ImageFilter.GaussianBlur(fill_softness*scale))
    if edge_softness:
        edge = edge.filter(ImageFilter.GaussianBlur(edge_softness*scale))
    box = (pad*scale, pad*scale, (pad+width)*scale, (pad+height)*scale)
    pixels = np.maximum(np.asarray(edge),np.asarray(fill))
    outside = pixels.copy()
    outside[box[1]:box[3],box[0]:box[2]] = 0
    if outside.max() >= 32:
        yy,xx = np.where(pixels >= 32)
        bounds = (float(xx.min()/scale-pad), float(yy.min()/scale-pad),
                  float((xx.max()+1)/scale-pad), float((yy.max()+1)/scale-pad))
        raise GlyphClippingError(bounds, (width,height))
    a = np.asarray(fill.crop(box).resize((width,height), Image.Resampling.LANCZOS),dtype=np.float32)/255
    b = np.asarray(edge.crop(box).resize((width,height), Image.Resampling.LANCZOS),dtype=np.float32)/255
    outer = np.clip(b-a,0,1)*outline_alpha/255
    alpha = a+outer
    luminance = a+outer*outline_gray/255
    wanted = np.stack((luminance,alpha),axis=-1)
    pal = np.asarray(palette,dtype=np.float32)/255
    colors = np.stack((pal[:,0]*pal[:,3],pal[:,3]),axis=-1)
    costs = ((wanted[:,:,None,:]-colors[None,None,:,:])**2).sum(axis=-1)
    indices = np.argmin(costs,axis=2).astype(np.uint8)
    indices[alpha < .025] = transparent
    stride = (width+7)//8*8
    padded = np.full((height,stride),transparent,dtype=np.uint8)
    padded[:,:width] = indices
    return ((padded[:,::2]<<4) | padded[:,1::2]).tobytes()
