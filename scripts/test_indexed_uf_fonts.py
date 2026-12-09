"""Resource-free codec checks; optionally test the raster with --font path.ttf.

python test_indexed_uf_fonts.py --font /path/to/font.otf
Does not launch a game, use source game data or write output assets.
"""
from pathlib import Path
import argparse
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib.uf_font import Font, read_font, write_font, utf8key
from _lib.indexed_uf import decode_glyph


def fixture():
    header=bytearray(32)
    header[:2]=b"UF"
    header[8:16]=bytes(range(8))
    prefix=bytearray(72)
    palette=[(0,0,0,0)]+[(i*17,i*17,i*17,255) for i in range(1,16)]
    for index,color in enumerate(palette):
        prefix[8+index*4:12+index*4]=bytes(color)
    # Odd width probes nibble order and eight-pixel alignment.
    payload=bytes([0xf1,0x00,0x00,0x00,0x12,0x30,0x00,0x00])
    return Font(bytes(header),bytes(prefix),b"opaque-footer",[(3,2,payload)],
                {utf8key("天"):0})


def codec_checks():
    original=fixture()
    data=write_font(original)
    loaded=read_font(data)
    assert write_font(loaded)==data
    assert loaded.prefix==original.prefix and loaded.footer==original.footer
    assert loaded.header[8:16]==original.header[8:16]
    im=decode_glyph(data,"天")
    assert im.size==(3,2)
    assert im.getpixel((0,0))==(255,255,255,255)
    assert im.getpixel((1,0))==(17,17,17,255)
    assert im.getpixel((2,0))==(0,0,0,0)
    assert im.getpixel((2,1))==(51,51,51,255)
    mutated=bytearray(data)
    entries=struct.unpack_from("<I",data,24)[0]
    struct.pack_into("<I",mutated,entries+4,999)
    try:
        read_font(mutated)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid offset accepted")
    bad=fixture()
    bad.mapping[utf8key("地")]=0
    try:
        write_font(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("mapping alias accepted")


def raster_checks(font_path):
    from _lib.indexed_uf_raster import bake_glyph_round, GlyphClippingError
    from PIL import ImageFont
    palette=[(0,0,0,0)]+[(255,255,255,round(i*255/15)) for i in range(1,16)]
    settings=dict(raster_size=24,baseline=31,embolden=.25,outline=.5,edge_softness=.15)
    payload=bake_glyph_round("j",font_path,40,44,palette,**settings)
    # Grow right/bottom storage only; no change to natural glyph pixels/baseline.
    extended=bake_glyph_round("j",font_path,40,54,palette,**settings)
    def image(raw,h):
        f=fixture()
        p=bytearray(f.prefix)
        for i,c in enumerate(palette):
            p[8+4*i:12+4*i]=bytes(c)
        f.prefix=bytes(p)
        f.mapping={utf8key("j"):0}
        f.glyphs=[(40,h,raw)]
        return decode_glyph(write_font(f),"j")
    a,b=image(payload,44),image(extended,54)
    assert a.getbbox() is not None and b.crop((0,0,40,44)).tobytes()==a.tobytes()
    assert b.crop((0,44,40,54)).getchannel("A").getbbox() is None
    try:
        bake_glyph_round("j",font_path,40,10,palette,**settings)
    except GlyphClippingError as exc:
        assert exc.bounds[3]>10
    else:
        raise AssertionError("vertical clipping accepted")
    # Required glyph coverage is caller-owned; this only probes transparent packing.
    empty=bake_glyph_round(" ",font_path,40,44,palette,**settings)
    assert not any(empty)
    try:
        bake_glyph_round("j",font_path,40,44,[(255,0,0,255)]*16,**settings)
    except ValueError:
        pass
    else:
        raise AssertionError("colored unsupported palette accepted")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font")
    args=parser.parse_args()
    codec_checks()
    if args.font:
        raster_checks(str(Path(args.font).resolve()))
    print("PASS: UF codec, independent nibble readback, malformed input refusal"
          + (", natural raster baseline/height, clipping/palette checks" if args.font else ""))


if __name__=="__main__":
    main()
