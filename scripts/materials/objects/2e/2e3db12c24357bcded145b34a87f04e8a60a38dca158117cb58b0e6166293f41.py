"""Branch from B4, not B5: clear only exterior-connected partial-alpha fringe."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
from collections import deque
import hashlib, json, sys
W = Path(__file__).parent
sys.path[:0] = [str(W), _ptp_config.value('input_38c5b71fc2')]
from PIL import Image, ImageDraw, ImageFont
from garnet_font import Font, palette_from_pair
from native_font_check import check
from build_b_outline_preview_v3 import native_line, statistics
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
SAMPLE = '世界時間主名前私心愛'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def exterior_region(indices, palette):
    h, width = (len(indices), len(indices[0]))
    pending = deque(((x, y) for y in range(h) for x in range(width) if x in (0, width - 1) or y in (0, h - 1)))
    seen = set()
    while pending:
        x, y = pending.popleft()
        if (x, y) in seen or not (0 <= x < width and 0 <= y < h):
            continue
        if palette[indices[y][x]][3] == 255:
            continue
        seen.add((x, y))
        pending.extend(((x + dx, y + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy))
    return seen

def main():
    paths = [W / 'font_original.uf', W / 'font_samples_v4/B4_Medium_outline_terminal_aa.uf']
    protected = {str(p): sha(p) for p in [*OUT.iterdir(), *paths] if p.is_file()}
    original = Font(paths[0].read_bytes())
    before = Font(paths[1].read_bytes())
    audit4 = json.loads((OUT / 'B4描边突点优化_核验_v4.json').read_text(encoding='utf8'))
    assert sha(paths[1]) == audit4['sample_font_sha256']
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = palette_from_pair(elf[1062088:1062096])
    transparent = next((i for i, p in enumerate(palette) if p[3] == 0))
    replacements = {}
    changes = {}
    preserved_internal = 0
    for char in SAMPLE:
        source = before.indices(char)
        width, height, length, _ = before.record(before.index(char))
        exterior = exterior_region(source, palette)
        target = [row[:] for row in source]
        changes[char] = []
        for y in range(height):
            for x in range(width):
                old = source[y][x]
                alpha = palette[old][3]
                if 0 < alpha < 255:
                    if (x, y) in exterior:
                        target[y][x] = transparent
                        changes[char].append(dict(x=x, y=y, before=old, after=transparent, old_alpha=alpha))
                    else:
                        preserved_internal += 1
        raw = bytearray(length)
        stride = length // height
        for y in range(height):
            for x in range(width):
                a, b = (source[y][x], target[y][x])
                assert a == b or (0 < palette[a][3] < 255 and palette[b][3] == 0 and ((x, y) in exterior))
                if palette[a][3] in (0, 255) or (x, y) not in exterior:
                    assert a == b
                raw[y * stride + x // 2] |= b << (4 if x % 2 == 0 else 0)
        assert all((not 0 < palette[target[y][x]][3] < 255 for x, y in exterior_region(target, palette)))
        replacements[char] = bytes(raw)
    folder = W / 'font_samples_v6'
    folder.mkdir(exist_ok=True)
    sample_path = folder / 'B4_clean_exterior_partial_alpha.uf'
    sample_path.write_bytes(before.replace_sample(replacements))
    after = Font(sample_path.read_bytes())
    allowed = set()
    for char in SAMPLE:
        assert before.record(before.index(char)) == after.record(after.index(char))
        _, _, length, offset = before.record(before.index(char))
        allowed.update(range(before.pixels + offset, before.pixels + offset + length))
    assert len(before.data) == len(after.data)
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(before.data, after.data))))
    old_stats, new_stats = (statistics(before, palette), statistics(after, palette))
    count = sum((len(v) for v in changes.values()))
    assert count > 0
    assert old_stats['opaque_pixels'] == new_stats['opaque_pixels']
    assert old_stats['pure_white_pixels'] == new_stats['pure_white_pixels']
    assert old_stats['visible_pixels'] - new_stats['visible_pixels'] == count
    native = check(sample_path, all_keys=True)
    im = Image.new('RGB', (1280, 910), 'white')
    d = ImageDraw.Draw(im)
    ui = _ptp_config.value('input_4879c1e985')
    title, label, small = [ImageFont.truetype(ui, n) for n in (29, 22, 17)]
    d.text((36, 22), 'GARNET CRADLE PSP｜B4 外缘半透明像素清理', font=title, fill='#202c38')
    d.text((36, 68), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
    d.text((36, 104), '以 B4 为基准，清除外缘半透明灰边；白色笔画和实黑主体保持。', font=small, fill='#536273')
    rows = [('原版：游戏内嵌字库', original), ('基准 B4：外缘带半透明过渡', before), ('B4 清边版：外缘半透明残留改为全透明', after)]
    for n, (text, font) in enumerate(rows):
        y = 148 + n * 218
        d.text((38, y), text, font=label, fill='#202c38')
        d.rounded_rectangle((38, y + 40, 1242, y + 203), radius=8, fill='white', outline='#d9dee3', width=1)
        d.text((54, y + 51), '1× 原生字格', font=small, fill='#536273')
        d.text((337, y + 51), '4× 像素放大对照', font=small, fill='#536273')
        line = native_line(font, palette)
        larger = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
        im.paste(line, (58, y + 103), line)
        im.paste(larger, (334, y + 82), larger)
    d.text((38, 818), '字号、字格、基线、白色字芯及不透明黑边沿用 B4。', font=label, fill='#263747')
    d.text((38, 860), '实际字库小样经原生函数读回；纯白背景静态预览，非游戏截图。', font=small, fill='#536273')
    preview = OUT / 'B4边缘半透明清理_白底对比_v6.png'
    im.save(preview)
    with Image.open(preview) as reopened:
        assert reopened.size == (1280, 910) and reopened.getpixel((0, 0)) == (255, 255, 255)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    audit = dict(updated_at=now, candidate='B4-Clean', feedback='基于b4 把边缘的透明像素清理一下', baseline='B4', baseline_path=str(paths[1]), baseline_sha256=sha(paths[1]), B5_used_as_input=False, operation='8-connected exterior flood fill through non-opaque texels; only exterior texels with 0<alpha<255 become native transparent index 0.', cleared_exterior_partial_alpha_pixels=count, preserved_internal_partial_alpha_pixels=preserved_internal, per_glyph_changes=changes, opaque_white_gray_and_black_pixels_unchanged=True, original_fully_transparent_pixels_unchanged=True, internal_pixels_unchanged=True, metadata_metrics_and_palette_unchanged=True, non_sample_payload_unchanged=True, previous=old_stats, revised=new_stats, native_verification=native, sample_font=str(sample_path), sample_font_sha256=sha(sample_path), sample_fingerprints={c: after.fingerprint(c) for c in SAMPLE}, protected_prior_files=protected, preview=str(preview), preview_sha256=sha(preview), font_approval_received=False, formal_patch_built=False, runtime_tested=False)
    assert all((sha(p) == h for p, h in protected.items()))
    audit_path = OUT / 'B4边缘半透明清理_核验_v6.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    note = f"# B4 外缘半透明像素清理\n\n记录时间：{now}{_ptp_config.value('text_data_0cbbd8a02f')}{count} 个外缘半透明像素，保留 {preserved_internal} 个内部半透明像素。\n原有全透明像素、全部不透明白色/灰色/黑色像素逐一保持。\n纯白像素仍为 {new_stats['pure_white_pixels']}{_ptp_config.value('text_data_2a787cbf5d')}"
    note_path = OUT / 'B4边缘半透明清理_说明_v6.md'
    note_path.write_text(note, encoding='utf8', newline='\n')
    manifest = [dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in (preview, audit_path, note_path)]
    (OUT / 'B4边缘半透明清理_交付校验_v6.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    state_path = W / 'project_state.json'
    state = json.loads(state_path.read_text(encoding='utf8'))
    state.update(updated_at=now, font_preview_version='v6', recommended_candidate='B4-Clean', approved_candidate=None, phase='awaiting_revised_font_preview_approval', preview=str(preview), preview_white_background=str(preview), last_feedback=audit['feedback'], selected_family='B Medium; B4 baseline with exterior partial-alpha fringe cleared', current_font_baseline='B4')
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for row in manifest:
        assert sha(OUT / row['name']) == row['sha256']
    print(json.dumps(dict(preview=str(preview), baseline='B4', cleared_exterior_partial=count, internal_partial_preserved=preserved_internal, opaque_pixels_preserved=new_stats['opaque_pixels'], pure_white_pixels_preserved=new_stats['pure_white_pixels'], native_verification=native, prior_files_preserved=len(protected)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
