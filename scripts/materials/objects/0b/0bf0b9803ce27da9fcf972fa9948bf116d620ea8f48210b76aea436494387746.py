"""Rebuild both original GHP FFU faces and execute their native consumers."""
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import hashlib
from pathlib import Path
import struct
import unicodedata
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_X2, UC_ARM64_REG_X3, UC_ARM64_REG_LR, UC_ARM64_REG_SP
from bws_ffu_font import UF, read_uf, write_uf, utf8key, glyph, coverage_palette
from repair_ffu_headers import verify_native
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_3c247e0054')
FONT = ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'

def native_font_proof(blob, required):
    font = read_uf(blob)
    proof = verify_native(WORK, blob, 'ghp')
    native = (WORK / 'main.flat').read_bytes()
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(0, len(native) + 65535 & ~65535)
    cpu.mem_write(0, native)
    base, state, scratch = (268435456, 536870912, 805306368)
    cpu.mem_map(base, len(blob) + 65535 & ~65535)
    cpu.mem_write(base, blob)
    cpu.mem_map(state, 262144)
    cpu.mem_map(scratch, 65536)
    cpu.reg_write(UC_ARM64_REG_X0, state)
    cpu.reg_write(UC_ARM64_REG_X1, base)
    cpu.reg_write(UC_ARM64_REG_SP, scratch + 61440)
    cpu.reg_write(UC_ARM64_REG_LR, scratch)
    cpu.emu_start(1429536, scratch, count=2000000)
    assert cpu.reg_read(UC_ARM64_REG_X0) == 0
    assert cpu.mem_read(state + 8, 1) == b'\x01'
    for char in sorted(required):
        cpu.mem_write(scratch + 4096, char.encode('utf-8') + b'\x00' * 8)
        cpu.reg_write(UC_ARM64_REG_X0, state)
        cpu.reg_write(UC_ARM64_REG_X1, scratch + 4096)
        cpu.reg_write(UC_ARM64_REG_X2, scratch + 8192)
        cpu.reg_write(UC_ARM64_REG_LR, scratch)
        cpu.emu_start(1432364, scratch, count=1000)
        code, size = struct.unpack('<II', cpu.mem_read(scratch + 8192, 8))
        assert code == utf8key(char) and size == len(char.encode('utf-8'))
        cpu.reg_write(UC_ARM64_REG_X0, state)
        cpu.reg_write(UC_ARM64_REG_X1, code)
        cpu.reg_write(UC_ARM64_REG_X2, scratch + 8192)
        cpu.reg_write(UC_ARM64_REG_X3, scratch + 8196)
        cpu.reg_write(UC_ARM64_REG_LR, scratch)
        cpu.emu_start(1435680, scratch, count=30000)
        assert cpu.reg_read(UC_ARM64_REG_X0) == 1, repr(char)
        dims = struct.unpack('<II', cpu.mem_read(scratch + 8192, 8))
        assert dims == font.glyphs[font.mapping[code]][:2], (char, dims)
    proof.update(native_initializer='0x15D020', native_decoder='0x15DB2C', native_glyph_size='0x15E820', required_native_decodes=len(required))
    return proof

def build_font(source, required, label):
    old = read_uf(source)
    assert old.header[12] == 1 and write_uf(old) == source
    sizes = {99: (77, 82), 33: (26, 26), 34: (26, 26)}
    faces = {h: ImageFont.truetype(str(FONT), s) for h, (s, _) in sizes.items()}
    with TTFont(FONT) as ft:
        cmap = ft.getBestCmap()
    out = UF(old.header, old.prefix, old.footer, list(old.glyphs), dict(old.mapping))
    counts = Counter()
    retained = []
    rendered_indices = set()
    for code, index in old.mapping.items():
        try:
            char = code.to_bytes((code.bit_length() + 7) // 8 or 1, 'big').decode('utf-8')
        except UnicodeError:
            continue
        if len(char) != 1 or index in rendered_indices:
            continue
        height = old.glyphs[index][1]
        category = unicodedata.category(char)
        if ord(char) not in cmap or category in ('Cc', 'Cf') or category.startswith('M'):
            retained.append(char)
            continue
        out.glyphs[index] = glyph(faces[height], char, height, sizes[height][1], palette=old.prefix)
        rendered_indices.add(index)
        counts['replaced_existing'] += 1
    default_height = 99 if label == 'advfont' else 33
    for char in sorted(required):
        assert ord(char) in cmap, ('WenKai missing', repr(char))
        code = utf8key(char)
        index = out.mapping.get(code)
        height = out.glyphs[index][1] if index is not None else default_height
        cell = glyph(faces[height], char, height, sizes[height][1], palette=old.prefix)
        if index is None:
            out.mapping[code] = len(out.glyphs)
            out.glyphs.append(cell)
            counts['added'] += 1
        else:
            out.glyphs[index] = cell
    packed = write_uf(out)
    check = read_uf(packed)
    assert check.glyphs == out.glyphs and check.mapping == out.mapping
    assert check.prefix == old.prefix and check.footer == old.footer
    assert all((check.mapping[k] == v for k, v in old.mapping.items()))
    proof = native_font_proof(packed, required)
    info = dict(counts, original_glyphs=len(old.glyphs), glyphs=len(out.glyphs), source_encoding='UTF-8', output_encoding='UTF-8', required=len(required), sizes={str(h): {'font_size': s, 'baseline': b} for h, (s, b) in sizes.items() if any((cell[1] == h for cell in out.glyphs))}, retained_special_characters=sorted(set(retained)), source_sha256=hashlib.sha256(source).hexdigest(), sha256=hashlib.sha256(packed).hexdigest(), native=proof)
    return (packed, out, info)

def preview(fonts, destination):
    lines = ['姬乃京子，。！？「中文对白」', '皋月 真之介 天马 幸斗 彼方 凱', '0123456789 Aa Ａａ ＋－×／']
    image = Image.new('RGB', (1500, 600), '#20252b')
    draw = ImageDraw.Draw(image)
    y = 15
    for label, font in fonts.items():
        draw.text((10, y), label, fill='white')
        y += 25
        for line in lines:
            x = 20
            for char in line:
                if utf8key(char) not in font.mapping:
                    continue
                w, h, pixels = font.glyphs[font.mapping[utf8key(char)]]
                stride = (w + 7) // 8 * 8
                palette = [tuple(font.prefix[8 + 4 * i:12 + 4 * i]) for i in range(16)]
                rgba = bytearray()
                for byte in pixels:
                    for idx in (byte >> 4, byte & 15):
                        blue, green, red, alpha = palette[idx]
                        rgba.extend((red, green, blue, alpha))
                cell = Image.frombytes('RGBA', (stride, h), bytes(rgba)).crop((0, 0, w, h))
                image.paste(cell, (x, y), cell)
                x += w + 4
            y += 105 if label == 'advfont' else 38
    destination.parent.mkdir(parents=True, exist_ok=True)
    if y > image.height:
        expanded = Image.new('RGB', (image.width, y + 10), '#20252b')
        expanded.paste(image, (0, 0))
        image = expanded
    image.save(destination)
