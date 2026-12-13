"""B4: soften unsupported opaque stroke tips in the actual native UF sample.

White/gray fill pixels and all metrics are frozen to B3. A single simultaneous
pass tapers opaque edge pixels with no more than three opaque 8-neighbors.
Use the original source mask for all decisions; never iteratively erode it.
"""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timedelta, timezone
import collections
import hashlib
import json
import sys
W = Path(__file__).parent
sys.path[:0] = [str(W), _ptp_config.value('input_b9814cc9c3')]
from PIL import Image, ImageDraw, ImageFont
from garnet_font import Font, palette_from_pair
from native_font_check import check
from build_b_outline_preview_v3 import native_line, statistics
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
SAMPLE = '世界時間主名前私心愛'

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def soften_terminals(font, palette):
    replacements = {}
    changes = {}
    for char in SAMPLE:
        source = font.indices(char)
        width, height, length, _ = font.record(font.index(char))
        output = [row[:] for row in source]
        edits = []

        def alpha(x, y):
            return palette[source[y][x]][3] if 0 <= x < width and 0 <= y < height else 0
        for y in range(height):
            for x in range(width):
                old = source[y][x]
                if old not in (3, 4):
                    continue
                neighbors = sum((alpha(x + dx, y + dy) >= 128 for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dx or dy))
                if neighbors <= 3:
                    output[y][x] = 2
                    edits.append(dict(x=x, y=y, before=old, after=2, opaque_neighbors=neighbors))
        stride = length // height
        raw = bytearray(length)
        for y in range(height):
            for x in range(width):
                old, new = (source[y][x], output[y][x])
                assert old == new or (old in (3, 4) and new == 2)
                assert (palette[old][3] > 0) == (palette[new][3] > 0)
                if old >= 5:
                    assert new == old
                raw[y * stride + x // 2] |= new << (4 if x % 2 == 0 else 0)
        replacements[char] = bytes(raw)
        changes[char] = edits
    return (font.replace_sample(replacements), changes)

def main():
    before_files = [p for p in OUT.iterdir() if p.is_file()]
    paths = [W / 'font_original.uf', W / 'font_samples_v3/B3_Medium_outline_1p50_32x.uf']
    before_files += paths
    protected = {str(p): sha(p) for p in before_files}
    original = Font(paths[0].read_bytes())
    previous = Font(paths[1].read_bytes())
    previous_audit = json.loads((OUT / 'B3加粗描边_字库核验_v3.json').read_text(encoding='utf8'))
    assert sha(paths[1]) == previous_audit['sample_font_sha256']
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = palette_from_pair(elf[1062088:1062096])
    data, changes = soften_terminals(previous, palette)
    samples = W / 'font_samples_v4'
    samples.mkdir(exist_ok=True)
    sample_path = samples / 'B4_Medium_outline_terminal_aa.uf'
    sample_path.write_bytes(data)
    revised = Font(sample_path.read_bytes())
    assert len(data) == len(previous.data)
    allowed = set()
    for c in SAMPLE:
        assert previous.record(previous.index(c)) == revised.record(revised.index(c))
        _, _, length, offset = previous.record(previous.index(c))
        allowed.update(range(previous.pixels + offset, previous.pixels + offset + length))
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(previous.data, data))))
    old_stats = statistics(previous, palette)
    new_stats = statistics(revised, palette)
    count = sum((len(edits) for edits in changes.values()))
    assert count > 0
    assert new_stats['pure_white_pixels'] == old_stats['pure_white_pixels']
    assert new_stats['visible_pixels'] == old_stats['visible_pixels']
    assert old_stats['opaque_pixels'] - new_stats['opaque_pixels'] == count
    native_checks = check(sample_path, all_keys=True)
    image = Image.new('RGB', (1280, 910), 'white')
    dr = ImageDraw.Draw(image)
    ui = _ptp_config.value('input_79625c26af')
    title = ImageFont.truetype(ui, 29)
    label = ImageFont.truetype(ui, 22)
    small = ImageFont.truetype(ui, 17)
    dr.text((36, 22), 'GARNET CRADLE PSP｜B4 描边突点优化', font=title, fill='#202c38')
    dr.text((36, 68), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
    dr.text((36, 104), '将转角和末端突出的黑点改为渐淡过渡，保留亮白字芯和主体描边。', font=small, fill='#536273')
    rows = [('原版：游戏内嵌字库', original), ('上一版 B3：部分描边末端较硬', previous), ('修订 B4：柔化突出黑点，白色笔画保持', revised)]
    for n, (text, font) in enumerate(rows):
        y = 148 + n * 218
        dr.text((38, y), text, font=label, fill='#202c38')
        dr.rounded_rectangle((38, y + 40, 1242, y + 203), radius=8, outline='#d9dee3', width=1, fill='white')
        dr.text((54, y + 51), '1× 原生字格', font=small, fill='#536273')
        dr.text((337, y + 51), '4× 像素放大对照', font=small, fill='#536273')
        line = native_line(font, palette)
        large = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
        image.paste(line, (58, y + 103), line)
        image.paste(large, (334, y + 82), large)
    dr.text((38, 818), '白色笔画、字号、字格和基线沿用 B3，仅优化描边边缘。', font=label, fill='#263747')
    dr.text((38, 860), '实际字库小样经原生函数读回；纯白背景静态预览，非游戏截图。', font=small, fill='#536273')
    preview = OUT / 'B4描边突点优化_白底对比_v4.png'
    image.save(preview)
    with Image.open(preview) as im:
        assert im.size == (1280, 910) and im.getpixel((0, 0)) == (255, 255, 255)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    audit = dict(updated_at=now, candidate='B4', feedback='感觉边缘有突出的黑色像素，优化一下', baseline_sample=str(paths[1]), baseline_sha256=sha(paths[1]), sample=SAMPLE, operation='One simultaneous terminal pass: opaque edge index 3/4 with <=3 opaque 8-neighbors becomes native antialias edge index 2.', iterations=1, source_parameters=previous_audit['parameters'], source_vector_rasterization_reused=True, white_and_gray_fill_texels_preserved=True, nonzero_alpha_silhouette_preserved=True, palette_unchanged=True, glyph_records_and_metrics_unchanged=True, non_sample_payload_unchanged=True, changed_pixels=count, per_glyph_changes=changes, previous_B3=old_stats, revised_B4=new_stats, sample_font=str(sample_path), sample_font_sha256=sha(sample_path), sample_fingerprints={c: revised.fingerprint(c) for c in SAMPLE}, native_verification=native_checks, source_and_prior_outputs=protected, preview=str(preview), preview_sha256=sha(preview), font_approval_received=False, formal_patch_built=False, runtime_tested=False)
    assert all((sha(p) == digest for p, digest in protected.items()))
    audit_path = OUT / 'B4描边突点优化_核验_v4.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    note = f"# B4 描边突点优化\n\n记录时间：{now}{_ptp_config.value('text_data_8ad90dbfd6')}{count} 个像素，坐标和原生像素索引见核验 JSON。\n不是按次数反复腐蚀轮廓；不在预览成图上涂改或柔化。\n\n白色和灰色字芯全部像素逐一保持，纯白像素仍为 {new_stats['pure_white_pixels']}{_ptp_config.value('text_data_797467c76f')}"
    note_path = OUT / 'B4描边突点优化_说明_v4.md'
    note_path.write_text(note, encoding='utf8', newline='\n')
    manifest = [dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)) for p in [preview, audit_path, note_path]]
    (OUT / 'B4描边突点优化_交付校验_v4.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    state_path = W / 'project_state.json'
    state = json.loads(state_path.read_text(encoding='utf8'))
    state.update(updated_at=now, font_preview_version='v4', recommended_candidate='B4', phase='awaiting_revised_font_preview_approval', approved_candidate=None, preview=str(preview), preview_white_background=str(preview), last_feedback=audit['feedback'], selected_family='B Medium; B3 white fill retained, outline tips softened')
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for row in manifest:
        assert sha(OUT / row['name']) == row['sha256']
    print(json.dumps(dict(preview=str(preview), changed_pixels=count, white_pixels_preserved=new_stats['pure_white_pixels'], visible_silhouette_preserved=True, native_checks=native_checks, protected_files=len(protected)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
