"""Revise B's native bitmap white core after the user's brightness feedback."""
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timedelta, timezone
import collections
import hashlib
import json
import sys
W = Path(__file__).parent
sys.path[:0] = [str(W), _ptp_config.value('input_143068698d')]
from PIL import Image, ImageDraw, ImageFont
from garnet_font import Font, bake, palette_from_pair
from native_font_check import Native, check
OUT = W.parents[1] / 'outputs/garnet_cradle_psp'
SAMPLE = '世界時間主名前私心愛'
SOURCE = Path(_ptp_config.value('input_706060540a'))
PARAMS = dict(size=16, baseline=22, outline=1.25, sample_scale=16, core_saturation=0.55, fill_gamma=0.85, minimum_fill_index=9)

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def hist(font):
    counts = collections.Counter((i for c in SAMPLE for row in font.indices(c) for i in row))
    light = sum((counts[i] for i in range(5, 16)))
    return dict(indices=dict(sorted(counts.items())), pure_white_pixels=counts[15], light_pixels=light, pure_white_fraction_of_light=round(counts[15] / light, 6))

def strip(native, palette, scale):
    line = Image.new('RGBA', (222, 27))
    for n, c in enumerate(SAMPLE):
        rows = native.decoded_cache_indices(c)
        glyph = Image.new('RGBA', (len(rows[0]), len(rows)))
        glyph.putdata([palette[i] for row in rows for i in row])
        line.alpha_composite(glyph, (n * 22 + 1, 1))
    return line if scale == 1 else line.resize((line.width * scale, line.height * scale), Image.Resampling.NEAREST)

def main():
    protected = [p for p in OUT.iterdir() if p.is_file() and '_v1' in p.stem]
    protected += [W / 'font_original.uf', W / 'font_samples/B_SourceHanSerifSC_Medium_16px.uf', SOURCE]
    before = {str(p): sha(p) for p in protected}
    original = Font((W / 'font_original.uf').read_bytes())
    previous = Font((W / 'font_samples/B_SourceHanSerifSC_Medium_16px.uf').read_bytes())
    elf = (W / 'EBOOT.elf').read_bytes()
    palette = palette_from_pair(elf[1062088:1062096])
    replacements = {}
    for c in SAMPLE:
        width, height, _, _ = original.record(original.index(c))
        replacements[c] = bake(c, SOURCE, width, height, palette, **PARAMS)
    data = original.replace_sample(replacements)
    samples = W / 'font_samples_v2'
    samples.mkdir(exist_ok=True)
    sample_path = samples / 'B2_Medium_white_core_16px.uf'
    sample_path.write_bytes(data)
    revised = Font(sample_path.read_bytes())
    assert len(data) == len(previous.data) == len(original.data)
    allowed = set()
    for c in SAMPLE:
        width, height, length, off = original.record(original.index(c))
        assert revised.record(revised.index(c)) == previous.record(previous.index(c))
        allowed.update(range(original.pixels + off, original.pixels + off + length))
        old_rows = previous.indices(c)
        new_rows = revised.indices(c)
        assert [[palette[i][3] for i in row] for row in old_rows] == [[palette[i][3] for i in row] for row in new_rows], c
        assert sum((i == 15 for row in new_rows for i in row)) > sum((i == 15 for row in old_rows for i in row)), c
    assert all((a == b or i in allowed for i, (a, b) in enumerate(zip(previous.data, data))))
    native_check = check(sample_path, all_keys=True)
    variants = [('原版：游戏内嵌字库', original), ('上一版 B：白芯偏灰', previous), ('修订 B2：白芯提亮，细笔画更清楚', revised)]
    image = Image.new('RGB', (1280, 990), '#f2f0eb')
    dr = ImageDraw.Draw(image)
    ui_path = _ptp_config.value('input_ee3547e250')
    title = ImageFont.truetype(ui_path, 29)
    label = ImageFont.truetype(ui_path, 22)
    small = ImageFont.truetype(ui_path, 17)
    dr.text((36, 23), 'GARNET CRADLE PSP｜B 白芯增强版', font=title, fill='#202c38')
    dr.text((36, 69), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
    dr.text((36, 105), '保持 B 的字体、字号与字格，重新生成白芯灰阶；下方均为实际字库读回。', font=small, fill='#536273')
    for n, (text, font) in enumerate(variants):
        y = 148 + n * 218
        dr.text((38, y), text, font=label, fill='#202c38')
        dr.rounded_rectangle((38, y + 40, 1242, y + 203), radius=8, fill='#46505b')
        dr.text((54, y + 51), '1× 原生字格', font=small, fill='#e6e9eb')
        dr.text((337, y + 51), '4× 最近邻放大', font=small, fill='#e6e9eb')
        native = Native(font.data)
        one = strip(native, palette, 1)
        four = strip(native, palette, 4)
        image.paste(one, (58, y + 103), one)
        image.paste(four, (334, y + 82), four)
    dr.text((38, 820), '修订重点：让细笔画形成明亮白芯，保留边缘过渡，减少灰蒙感。', font=label, fill='#263747')
    dr.text((38, 861), '思源宋体 SC Medium；16 px；字格、共同基线、原生配色与上一版 B 一致。', font=small, fill='#536273')
    dr.text((38, 896), '三行使用相同背景和显示方式；1× 请按原图查看。静态字库预览，非游戏截图。', font=small, fill='#536273')
    dr.text((38, 931), '尚未生成正式补丁。字符覆盖沿用上一版检查，待本次预览确认后继续。', font=small, fill='#536273')
    preview = OUT / 'B白芯增强_十字对比_v2.png'
    image.save(preview)
    now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    audit = dict(updated_at=now, feedback='B 白色不够白，笔画看不清', candidate='B2', source_font=str(SOURCE), source_font_sha256=sha(SOURCE), parameters=PARAMS, sample=SAMPLE, original=hist(original), previous_B=hist(previous), revised_B2=hist(revised), sample_font=str(sample_path), sample_font_sha256=sha(sample_path), sample_fingerprints={c: revised.fingerprint(c) for c in SAMPLE}, verification=native_check, primary_white_alpha_silhouette_unchanged=True, glyph_records_and_metrics_unchanged=True, non_sample_payload_unchanged=True, native_palette_unchanged=True, visible_clipping=False, prior_outputs_and_source_unchanged=before, preview=str(preview), preview_sha256=sha(preview), font_approval_received=False, formal_patch_built=False, runtime_tested=False)
    assert all((sha(p) == digest for p, digest in before.items()))
    audit_path = OUT / 'B白芯增强_小样核验_v2.json'
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    white_before = audit['previous_B']['pure_white_pixels']
    white_after = audit['revised_B2']['pure_white_pixels']
    note = f"# B 字体白芯增强 v2\n\n记录时间：{now}{_ptp_config.value('text_data_94856b2da7')}{white_before} 增至 {white_after}{_ptp_config.value('text_data_20f0c5fe0f')}"
    note_path = OUT / 'B白芯增强_说明_v2.md'
    note_path.write_text(note, encoding='utf8', newline='\n')
    manifest = []
    for p in [preview, audit_path, note_path]:
        manifest.append(dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p)))
    (OUT / 'B白芯增强_交付校验_v2.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    state = json.loads((W / 'project_state.json').read_text(encoding='utf8'))
    state.update(updated_at=now, phase='awaiting_revised_font_preview_approval', font_preview_version='v2', selected_family='B Medium, white-core revision requested', recommended_candidate='B2', approved_candidate=None, preview=str(preview), last_feedback=audit['feedback'])
    (W / 'project_state.json').write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for item in manifest:
        assert sha(OUT / item['name']) == item['sha256']
    print(json.dumps(dict(preview=str(preview), pure_white_pixels_before=white_before, pure_white_pixels_after=white_after, verified=native_check, prior_files_unchanged=len(before)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
