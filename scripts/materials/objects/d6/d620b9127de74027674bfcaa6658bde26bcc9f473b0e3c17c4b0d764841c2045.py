"""Verify GHP name-entry glyph colors through the native draw consumer."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import argparse
from pathlib import Path
import struct
import zipfile
from PIL import Image, ImageDraw
from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X1, UC_ARM64_REG_PC, UC_ARM64_REG_LR
from build_ghp_repair import WORK, sha
from build_ghp_native_wrap import NAME_TEXT_CALLS
from bws_ffu_font import read_uf, utf8key
from ghp_native_renderer import Renderer
import verify_ghp_repair as verifier
OUT = WORK / 'repair_v0.2.2'
BASE = WORK / 'repair_v0.2.1'
EXEFS_PREFIX = 'atmosphere/exefs_patches/GHP_zh_022/'

def draw_colors(renderer, glyph_index=0):
    cpu = renderer.cpu
    nodes, = struct.unpack('<Q', cpu.mem_read(renderer.object, 8))
    state = renderer.arena + 2228224
    scene = renderer.arena + 2359296
    if not getattr(renderer, 'name_draw_mapping', False):
        cpu.mem_map(9437184, 262144)
        renderer.name_draw_mapping = True
    cpu.mem_write(9610936, struct.pack('<Q', scene))
    cpu.mem_write(state, bytes(160))
    cpu.mem_write(state + 8, struct.pack('<2Q', renderer.manager + 56, nodes + glyph_index * 80))
    cpu.mem_write(state + 24, struct.pack('<Q', renderer.manager + 17580))
    cpu.mem_write(state + 44, struct.pack('<5f', 1, 1, 1, 1, 1))
    cpu.mem_write(state + 148, struct.pack('<i', -1))
    captured = []

    def capture(cpu, at, size, data):
        if at == 972784:
            vertices = cpu.reg_read(UC_ARM64_REG_X1)
            captured.append([list(struct.unpack('<4f', cpu.mem_read(vertices + offset, 16))) for offset in (16, 96)])
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))
    hooks = [cpu.hook_add(UC_HOOK_CODE, capture, begin=at, end=at) for at in (972784, 993600)]
    try:
        renderer.invoke(1112192, [state])
    finally:
        for hook in hooks:
            cpu.hook_del(hook)
    assert len(captured) == 1
    return captured[0]

def main():
    global OUT, EXEFS_PREFIX
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=OUT)
    parser.add_argument('--exefs-prefix', default=EXEFS_PREFIX)
    args = parser.parse_args()
    OUT, EXEFS_PREFIX = (args.directory.resolve(), args.exefs_prefix)
    summary = json.loads((OUT / 'build_summary.json').read_text('utf-8'))
    verifier.EXEFS_PREFIX = EXEFS_PREFIX
    with zipfile.ZipFile(summary['archive']) as package:
        assert sha(package.read(EXEFS_PREFIX + summary['native']['build_id'] + '.ips')) == summary['native']['ips_sha256']
        image, _ = verifier.ips_image(package.read(EXEFS_PREFIX + summary['native']['build_id'] + '.ips'), EXEFS_PREFIX + summary['native']['build_id'] + '.ips', summary['native'])
    fonts = {name: (OUT / 'fonts' / (name + '.ffu')).read_bytes() for name in ('advfont', 'sysfont')}
    current = Renderer(image, fonts)
    previous = Renderer((BASE / 'native/main.patched.flat').read_bytes(), fonts)
    samples = ('姬乃', '京子', '姓名', '请输入名字', '自定义姓名', '确认', '恢复默认姓名')
    target = [52 / 255, 52 / 255, 68 / 255, 1.0]
    rows = []
    for call in NAME_TEXT_CALLS:
        for text in samples:
            kwargs = dict(font_index=1, font_size=41, spacing=0, call_site=call)
            old = previous.render(text, **kwargs)
            new = current.render(text, **kwargs)
            assert old['lines'] == new['lines'] and new['glyphs'] == len(text)
            assert all((p['color_index'] == -1 and p['color_word'] == 875840767 for p in new['placements']))
            colors = draw_colors(current)
            assert all((abs(actual - value) < 1e-05 for color in colors for actual, value in zip(color, target))), colors
            assert colors[0] == colors[1] and colors[0][3] == 1.0
            rows.append(dict(call=hex(call), text=text, fill=colors[0], outline=colors[1], metrics_unchanged=True))
    for call in (362636, 302916):
        result = current.render('原有系统文字', call_site=call)
        assert all((p['color_index'] == 0 for p in result['placements']))
    font = read_uf(fonts['advfont'])
    preview = Image.new('RGB', (700, 230), '#f5e6ed')
    ImageDraw.Draw(preview).text((12, 8), 'Native FFU glyph/color preview - not a game screenshot', fill='#343444')
    x = 20
    proof = []
    for char in '姬乃 京子':
        width, height, packed = font.glyphs[font.mapping[utf8key(char)]]
        stride = (width + 7) // 8 * 8
        indices = [n for byte in packed for n in (byte >> 4, byte & 15)]
        palette = [font.prefix[8 + 4 * k:12 + 4 * k] for k in range(16)]
        rgba = bytes((component for idx in indices for component in (52, 52, 68, round(max(palette[idx][:3]) * palette[idx][3] / 255))))
        cell = Image.frombytes('RGBA', (stride, height), rgba).crop((0, 0, width, height))
        preview.paste(cell, (x, 45), cell)
        x += width + 10
        if not char.isspace():
            assert sum((idx == 15 for idx in indices)) > 500
            assert palette[0][3] == 0 and palette[15][3] == 255
            proof.append(dict(char=char, solid_fill_pixels=sum((idx == 15 for idx in indices)), width=width, height=height))
    preview.save(OUT / 'name_fill_preview.png')
    report = dict(version=summary['version'], archive_sha256=summary['archive_sha256'], status='native_name_fill_pass', tested_inputs=len(rows), rows=rows, native_draw_consumer='0x10F880', captured_gpu_submission='0xED7F0', gpu_submission_stubbed=True, rgba=summary['native']['name_entry_fill']['new_fill_and_outline_rgba'], original_text_metrics_preserved=True, default_name_fill_pixels=proof, shared_palette_mutated=False, runtime_tested=False)
    (OUT / 'name_fill_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({key: value for key, value in report.items() if key != 'rows'}, ensure_ascii=True, indent=2), flush=True)
if __name__ == '__main__':
    main()
