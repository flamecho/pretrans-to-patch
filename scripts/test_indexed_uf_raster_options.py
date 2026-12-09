"""Opt-in raster regressions; no game data or output files.

Requires --font to a locally licensed font with Latin/digit outlines.
--previous-implementation imports a trusted local helper snapshot to check
byte compatibility; do not supply an untrusted Python file.
"""
import argparse
import importlib.util
from pathlib import Path
import numpy as np
from _lib.uf_font import Font, write_font, utf8key
from _lib.indexed_uf import decode_glyph
from _lib.indexed_uf_raster import bake_glyph_round, GlyphClippingError

PALETTE = [(0, 0, 0, 0)] + [(255, 255, 255, round(i*255/15)) for i in range(1, 16)]


def decoded(raw, w=50, h=50):
    header = bytearray(32)
    header[:2] = b'UF'
    prefix = bytearray(72)
    for i, color in enumerate(PALETTE):
        prefix[8+i*4:12+i*4] = bytes(color)
    return decode_glyph(write_font(Font(bytes(header), bytes(prefix), b'', [(w, h, raw)],
                                       {utf8key('A'): 0})), 'A').getchannel('A')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', type=Path, required=True)
    parser.add_argument('--previous-implementation', type=Path)
    args = parser.parse_args()
    font = str(args.font.resolve())
    settings = dict(raster_size=30, baseline=37, outline=1, supersample=16)
    def bake(char, **kw):
        return bake_glyph_round(char, font, 50, 50, PALETTE, **dict(settings, **kw))
    source = decoded(bake('A'))
    shifted = decoded(bake('A', x_offset=1))
    assert shifted.crop((1, 0, 50, 50)).tobytes() == source.crop((0, 0, 49, 50)).tobytes()
    for mode in ('square', 'circle'):
        thin = decoded(bake('A', thinning=.4, thinning_mode=mode))
        assert np.asarray(thin).sum() < np.asarray(source).sum()
    assert decoded(bake('2', fill_softness=.15, edge_softness=.2)).getbbox()
    a = bake('j')
    b = bake_glyph_round('j', font, 50, 60, PALETTE, **settings)
    assert decoded(b, 50, 60).crop((0, 0, 50, 50)).tobytes() == decoded(a).tobytes()
    try:
        bake('A', x_offset=100)
    except GlyphClippingError as error:
        assert error.bounds[2] > 50
    else:
        raise AssertionError('out-of-cell raster accepted')
    for kw in ({'thinning': -1}, {'fill_softness': -1}, {'x_offset': float('nan')},
               {'thinning_mode': 'unknown'}, {'supersample': 3}):
        try:
            bake('A', **kw)
        except ValueError:
            pass
        else:
            raise AssertionError(('invalid option accepted', kw))
    if args.previous_implementation:
        spec = importlib.util.spec_from_file_location('previous_trusted_raster', args.previous_implementation)
        old = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(old)
        for char in '02AWagjpqy':
            for supersample in (1, 2, 4, 8):
                shared = dict(raster_size=24, baseline=35, outline=.5, edge_softness=.15,
                              supersample=supersample)
                assert bake_glyph_round(char, font, 50, 50, PALETTE, **shared) == old.bake_glyph_round(
                    char, font, 50, 50, PALETTE, **shared), (char, supersample)
    print('PASS: 16x raster, baseline/storage growth, offset, thinning, softness, clipping and default compatibility')


if __name__ == '__main__':
    main()
