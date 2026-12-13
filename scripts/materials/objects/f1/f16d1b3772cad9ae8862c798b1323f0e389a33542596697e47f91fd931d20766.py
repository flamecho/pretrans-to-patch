raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b6c2b3bce3 as _ptp_config
from pathlib import Path
from datetime import datetime, timezone, timedelta
import sys, json, hashlib
w = Path(_ptp_config.value('input_ff6171cb84'))
sys.path.insert(0, str(w))
from build_b_outline_preview_v3 import Font, native_line, palette_from_pair
from PIL import Image, ImageDraw, ImageFont
out = w.parents[1] / 'outputs/garnet_cradle_psp'
paths = [w / 'font_original.uf', w / 'font_samples_v2/B2_Medium_white_core_16px.uf', w / 'font_samples_v3/B3_Medium_outline_1p50_32x.uf']

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
protected = {str(p): sha(p) for p in paths + [out / 'B3加粗描边_重新栅格化_十字对比_v3.png']}
audit = json.loads((out / 'B3加粗描边_字库核验_v3.json').read_text(encoding='utf8'))
assert sha(paths[2]) == audit['sample_font_sha256']
elf = (w / 'EBOOT.elf').read_bytes()
pal = palette_from_pair(elf[1062088:1062096])
im = Image.new('RGB', (1280, 910), 'white')
d = ImageDraw.Draw(im)
ui = _ptp_config.value('input_0692c060b3')
title = ImageFont.truetype(ui, 29)
label = ImageFont.truetype(ui, 22)
small = ImageFont.truetype(ui, 17)
d.text((36, 22), 'GARNET CRADLE PSP｜白色背景对比', font=title, fill='#202c38')
d.text((36, 68), '同字比较：世 界 時 間 主 名 前 私 心 愛', font=label, fill='#263747')
d.text((36, 104), '沿用同一份字库小样，仅将展示背景改为纯白色。', font=small, fill='#536273')
labels = ['原版：游戏内嵌字库', '上一版 B2：描边 1.25 px', '当前 B3：描边 1.50 px，32 倍重新栅格化']
for n, (p, text) in enumerate(zip(paths, labels)):
    y = 148 + n * 218
    d.text((38, y), text, font=label, fill='#202c38')
    d.rounded_rectangle((38, y + 40, 1242, y + 203), radius=8, outline='#d9dee3', width=1, fill='white')
    d.text((54, y + 51), '1× 原生字格', font=small, fill='#536273')
    d.text((337, y + 51), '4× 像素放大对照', font=small, fill='#536273')
    line = native_line(Font(p.read_bytes()), pal)
    large = line.resize((line.width * 4, line.height * 4), Image.Resampling.NEAREST)
    im.paste(line, (58, y + 103), line)
    im.paste(large, (334, y + 82), large)
d.text((38, 818), '字芯、描边、字号和字格均与上一张预览相同。', font=label, fill='#263747')
d.text((38, 860), '实际字库读回的静态展示，非游戏截图；字体效果尚待确认。', font=small, fill='#536273')
p = out / 'B3加粗描边_白底对比_v3.png'
im.save(p)
with Image.open(p) as readback:
    assert readback.size == (1280, 910)
    assert readback.getpixel((0, 0)) == (255, 255, 255)
    assert readback.getpixel((45, 215)) == (255, 255, 255)
assert all((sha(Path(p)) == h for p, h in protected.items()))
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
record = dict(updated_at=now, request='白色背景我再看看', background_rgb=[255, 255, 255], font_bytes_changed=False, palette_changed=False, source_hashes=protected, preview=str(p), preview_sha256=sha(p), font_approval_received=False, formal_patch_built=False, runtime_tested=False)
(out / 'B3白底预览_核验_v3.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
state_path = w / 'project_state.json'
state = json.loads(state_path.read_text(encoding='utf8'))
state.update(updated_at=now, preview_white_background=str(p), last_view_request='白色背景我再看看')
state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
print(json.dumps(dict(preview=str(p), bytes=p.stat().st_size, sha256=sha(p), source_fonts_and_previous_preview_unchanged=True), ensure_ascii=False, indent=2))
