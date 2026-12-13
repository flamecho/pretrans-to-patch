raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_2fa65da9ae as _ptp_config
from pathlib import Path
import hashlib, json, sys
from PIL import Image
w = Path(_ptp_config.value('input_06fe9d419a'))
sys.path.insert(0, str(w / 'scripts'))
from inspect_baseline import progress
p = w / 'reports/font_reselection_v3.json'
r = json.loads(p.read_text(encoding='utf-8'))
assert len(r['candidates']) == 3
out = w / 'preview/reselection_20261206_final'
for x in r['candidates']:
    assert x['missing_db_characters'] == [] and (not x['approved'])
    assert hashlib.sha256(Path(x['source_path']).read_bytes()).hexdigest() == x['font_sha256']
    for f, key in [('approval_dynamic_sample.bundle', 'dynamic_sample_sha256'), ('approval_sdf_sample.bundle', 'sdf_sample_sha256')]:
        assert hashlib.sha256((out / x['id'] / f).read_bytes()).hexdigest() == x[key]
images = []
for name in ['原版与新候选_实际字库.png', '十字字形放大对比.png']:
    image = out / name
    with Image.open(image) as im:
        im.verify()
    images.append({'path': str(image), 'sha256': hashlib.sha256(image.read_bytes()).hexdigest(), 'bytes': image.stat().st_size})
r['preview_images'] = images
p.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding='utf-8')
old = w / 'reports/font_preview_evidence.json'
o = json.loads(old.read_text(encoding='utf-8'))
o['status'] = 'rejected_by_user_for_style_similarity'
o['rejection_date'] = '2026-12-06'
o['current_candidates_report'] = str(p)
old.write_text(json.dumps(o, ensure_ascii=False, indent=2), encoding='utf-8')
report = Path(_ptp_config.value('input_358d94db70'))
assert report.read_text(encoding='utf-8').startswith('# 神々の悪戯')
progress(_ptp_config.value('text_data_2e1a19a08e'))
print(json.dumps({'report': str(report), 'images': images, 'status': 'awaiting_font_choice'}, ensure_ascii=False, indent=2))
