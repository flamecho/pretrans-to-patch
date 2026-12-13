"""B5: thicken the solid part of B4's outline within its safe native envelope.

Only well-supported existing antialias edge texels become opaque. The B4 tip
taper, fill indices, transparent pixels, native dimensions and palette are frozen.
This changes effective solid-edge coverage, not nominal vector stroke radius.
"""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import hashlib, json, sys
W = Path(__file__).parent
sys.path[:0] = [str(W), _ptp_config.value('input_7803d6e2b4')]
from PIL import Image, ImageDraw, ImageFont
from garnet_font import Font, palette_from_pair
from native_font_check import check
from build_b_outline_preview_v3 import native_line, statistics
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
SAMPLE = '世界時間主名前私心愛'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    paths = [W / 'font_original.uf', W / 'font_samples_v4/B4_Medium_outline_terminal_aa.uf']
    protected = {str(p): sha(p) for p in [*OUT.iterdir(), *paths] if p.is_file()}
    original = Font(paths[0].read_bytes())
    before = Font(paths[1].read_bytes())
    audit4 = json.loads((OUT / 'B4描边突点优化_核验_v4.json').read_text(encoding='utf8'))
    assert sha(paths[1]) == audit4['sample_font_sha256']
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = palette_from_pair(elf[1062088:1062096])
    replacements = {}
    changes = {}
    protected_tips = {c: {(r['x'], r['y']) for r in audit4['per_glyph_changes'][c]} for c in SAMPLE}
    for char in SAMPLE:
        source = before.indices(char)
        width, height, length, _ = before.record(before.index(char))
        target = [row[:] for row in source]
        changes[char] = []
        for y in range(height):
            for x in range(width):
                if source[y][x] != 2 or (x, y) in protected_tips[char]:
                    continue
                support = sum((0 <= x + dx < width and 0 <= y + dy < height and (palette[source[y + dy][x + dx]][3] >= 128) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy))
                if support >= 4:
                    target[y][x] = 3
                    changes[char].append(dict(x=x, y=y, before=2, after=3, opaque_neighbors=support))
        stride = length // height
        raw = bytearray(length)
        for y in range(height):
            for x in range(width):
                a, b = (source[y][x], target[y][x])
                assert a == b or (a == 2 and b == 3)
                assert (palette[a][3] > 0) == (palette[b][3] > 0)
                if a >= 5 or (x, y) in protected_tips[char]:
                    assert a == b
                raw[y * stride + x // 2] |= b << (4 if x % 2 == 0 else 0)
        replacements[char] = bytes(raw)
    folder = W / 'font_samples_v5'
    folder.mkdir(exist_ok=True)
    path = folder / 'B5_Medium_heavier_solid_edge.uf'
    path.write_bytes(before.replace_sample(replacements))
    after = Font(path.read_bytes())
    allowed = set()
    for char in SAMPLE:
        assert after.record(after.index(char)) == before.record(before.index(char))
        _, _, length, offset = before.record(before.index(char))
        allowed.update(range(before.pixels + offset, before.pixels + offset + length))
    assert len(before.data) == len(after.data)
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(before.data, after.data))))
    count = sum((len(x) for x in changes.values()))
    old_stats, new_stats = (statistics(before, palette), statistics(after, palette))
    assert count > 0 and new_stats['opaque_pixels'] - old_stats['opaque_pixels'] == count
    assert new_stats['pure_white_pixels'] == old_stats['pure_white_pixels']
    assert new_stats['visible_pixels'] == old_stats['visible_pixels']
    native = check(path, all_keys=True)
    im = Image.new('RGB', (1280, 910), 'white')
    d = ImageDraw.Draw(im)
    ui = _ptp_config.value('input_03335b9c37')
    title, label, small = [ImageFont.truetype(ui, n) for n in (29, 22, 17)]
    d.text((36, 22), 'GARNET CRADLE PSP｜B5 描边进一步加重', font=title, fill='#202c38')
    d.text((36, 68), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
    d.text((36, 104), '增厚实黑描边，保留上一版柔化的末端和亮白字芯。', font=small, fill='#536273')
    for n, (text, font) in enumerate([('原版：游戏内嵌字库', original), ('上一版 B4：柔化描边突点', before), ('修订 B5：主体黑边更厚，末端过渡保留', after)]):
        y = 148 + n * 218
        d.text((38, y), text, font=label, fill='#202c38')
        d.rounded_rectangle((38, y + 40, 1242, y + 203), radius=8, fill='white', outline='#d9dee3', width=1)
        d.text((54, y + 51), '1× 原生字格', font=small, fill='#536273')
        d.text((337, y + 51), '4× 像素放大对照', font=small, fill='#536273')
        line = native_line(font, palette)
        larger = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
        im.paste(line, (58, y + 103), line)
        im.paste(larger, (334, y + 82), larger)
    d.text((38, 818), '白色笔画、字号、字格和基线保持；主体黑色描边进一步加重。', font=label, fill='#263747')
    d.text((38, 860), '实际字库小样经原生函数读回；纯白背景静态预览，非游戏截图。', font=small, fill='#536273')
    preview = OUT / 'B5描边再加粗_白底对比_v5.png'
    im.save(preview)
    with Image.open(preview) as reopened:
        assert reopened.size == (1280, 910) and reopened.getpixel((0, 0)) == (255, 255, 255)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    audit = dict(updated_at=now, candidate='B5', feedback='描边再加粗', baseline=str(paths[1]), baseline_sha256=sha(paths[1]), operation='One synchronous pass: existing edge index 2 with >=4 opaque neighbors becomes edge index 3; B4 tapered tips are explicitly frozen.', nominal_vector_outline_px=1.5, nominal_vector_radius_changed=False, effective_solid_edge_coverage_increased=True, added_opaque_outline_pixels=count, source_vector_rasterization_reused=True, per_glyph_changes=changes, protected_b4_tip_pixels=sum(map(len, protected_tips.values())), white_gray_fill_texels_unchanged=True, visible_alpha_footprint_unchanged=True, transparent_pixels_unchanged=True, metrics_unchanged=True, palette_unchanged=True, non_sample_payload_unchanged=True, previous=old_stats, revised=new_stats, native_verification=native, sample_font=str(path), sample_font_sha256=sha(path), sample_fingerprints={c: after.fingerprint(c) for c in SAMPLE}, protected_prior_files=protected, preview=str(preview), preview_sha256=sha(preview), font_approval_received=False, formal_patch_built=False, runtime_tested=False)
    assert all((sha(p) == h for p, h in protected.items()))
    audit_path = OUT / 'B5描边再加粗_核验_v5.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    note = f"# B5 描边进一步加重\n\n记录时间：{now}（Asia/Shanghai）。\n\n本次基于 B4 增厚主体的实黑描边。在已有抗锯齿外缘中，\n对周围有充分笔画像素支撑的位置提高描边不透明度。\n十字共新增 {count} 个实黑描边像素；上一版柔化的 42 处末端逐像素保持。\n白色和灰色字芯全部保持，纯白像素仍为 {new_stats['pure_white_pixels']}{_ptp_config.value('text_data_a106bf6eca')}"
    note_path = OUT / 'B5描边再加粗_说明_v5.md'
    note_path.write_text(note, encoding='utf8', newline='\n')
    manifest = [dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in (preview, audit_path, note_path)]
    (OUT / 'B5描边再加粗_交付校验_v5.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    state_path = W / 'project_state.json'
    state = json.loads(state_path.read_text(encoding='utf8'))
    state.update(updated_at=now, font_preview_version='v5', recommended_candidate='B5', approved_candidate=None, phase='awaiting_revised_font_preview_approval', preview=str(preview), preview_white_background=str(preview), last_feedback='描边再加粗', selected_family='B Medium; heavier solid outline, B4 tapered tips retained')
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for row in manifest:
        assert sha(OUT / row['name']) == row['sha256']
    print(json.dumps(dict(preview=str(preview), added_opaque_outline_pixels=count, white_pixels_preserved=new_stats['pure_white_pixels'], B4_tip_pixels_preserved=42, native_verification=native, protected_files=len(protected)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
