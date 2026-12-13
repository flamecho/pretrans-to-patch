"""Inspect the final packaged text and actual embedded font at native size."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_acd9fb83ee as _ptp_config
from io import BytesIO
import json
from pathlib import Path
import shutil
import zipfile
from continue_intake import W, PREFIX, sha, save
import UnityPy
from PIL import Image, ImageDraw, ImageFont

def main():
    pkg = json.loads((W / 'candidate_package.json').read_text('utf8'))
    path = Path(pkg['path'])
    assert sha(path.read_bytes()) == pkg['sha256']
    examples = [('1110623_30101.csv', 101), ('0000002_00101.csv', 124)]
    with zipfile.ZipFile(path) as z:
        env = UnityPy.load(z.read(PREFIX + 'Data/StreamingAssets/prefab/charasel.jp'))
        obj = next((o for o in env.objects if o.type.name == 'Font' and o.read_typetree()['m_Name'] == 'FOT-NewRodinPro-M'))
        data = bytes(obj.read_typetree()['m_FontData'])
        rows = []
        for member, row in examples:
            raw = z.read(PREFIX + 'Data/StreamingAssets/snr/' + member)
            rows.append((member, row, raw.decode('utf-8-sig').splitlines()[row - 1].split(',')[13]))
    image = Image.new('RGB', (1080, 1050), '#f1f3f6')
    d = ImageDraw.Draw(image)
    label = ImageFont.truetype(BytesIO(data), 20)
    font = ImageFont.truetype(BytesIO(data), 32)
    d.text((30, 16), '成品r3 ZIP · 默认姓名与原生长度上限核对（CPU静态图，非游戏截图）', font=label, fill='#253447')
    d.text((30, 48), '原字号32px；框850×150；显式行按800；原行距。右虚线示800宽度。', font=label, fill='#4e6074')
    for i, (member, row, text, stress) in enumerate(((m, r, t, s) for m, r, t in rows for s in [False, True])):
        y = 100 + i * 232
        d.text((35, y), f'{member}:{row} ｜' + ('姓/名各9字，宠物10字' if stress else '默认姓名'), font=label, fill='#4e6074')
        x = 65
        top = y + 35
        d.rectangle((x, top, x + 850, top + 150), fill='white', outline='#c5ced8')
        for py in range(top, top + 150, 10):
            d.line((x + 800, py, x + 800, py + 4), fill='#aab7c5')
        for k, v in {'/last_name/': '霜' * 9 if stress else '关口', '/first_name/': '霜' * 9 if stress else '真由', '/pet_name/': '霜' * 10 if stress else '罗宾'}.items():
            text = text.replace(k, v)
        baseline = top + 41
        for line in text.split('/n/'):
            d.text((x, baseline), line.replace(';', ',').replace('/,/', ';'), font=font, anchor='ls', fill='#323232')
            baseline += 32.4352
    dest = W.parents[1] / 'outputs/makai_captivation_ns/成品排版核对_默认与长姓名_r3.png'
    image.save(dest)
    save(W / 'final_visual_sample_receipt.json', dict(package_sha256=pkg['sha256'], font_sha256=sha(data), image=str(dest), image_sha256=sha(dest.read_bytes()), source='Native font and text reopened from the final ZIP', examples=examples, runtime_tested=False))
    durable = Path(_ptp_config.value('input_7b9d901541'))
    if durable.exists():
        shutil.copyfile(dest, durable / dest.name)
    print(dest)
if __name__ == '__main__':
    main()
