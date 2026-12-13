"""Seal approval previews and persist the pending decision; no release build."""
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import shutil
import sys
W = Path(__file__).resolve().parent
OUT = W.parents[1] / 'outputs/makai_adoration_ns'
S = Path(_ptp_config.value('input_95e370d381'))
sys.path[:0] = [str(W / 'deps'), str(S / 'cp313-win_amd64'), str(S / 'py3-none-any')]
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

def sha(p):
    with p.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def save(p, value):
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', 'utf-8')

def main():
    report = json.loads((W / 'font_preview_audit_v2.json').read_text('utf-8'))
    sets = json.loads((W / 'required_character_sets.json').read_text('utf-8'))
    baseline = json.loads((W / 'baseline_text_audit.json').read_text('utf-8'))
    n = len(sets['provisional_union'])
    assert n == 3864
    image = Image.open(OUT / '字体预览_正文实际回退与中文候选_v2.png').convert('RGB')
    before = image.crop((0, 0, 1500, 720)).tobytes()
    d = ImageDraw.Draw(image)
    d.rectangle((48, 728, 1455, 777), fill='white')
    source = json.loads((W / 'candidate_font_sources.json').read_text('utf-8'))
    regular = next((r for r in source['candidates'] if r['label'] == 'Regular'))
    label = ImageFont.truetype(regular['path'], 19)
    d.text((55, 735), f'当前可见文字及译库合计 {n:,} 个字符均覆盖；新增补译后继续核验。', font=label, fill='#263446')
    assert before == image.crop((0, 0, 1500, 720)).tobytes()
    image_path = OUT / '字体预览_正文实际回退与中文候选_v3.png'
    weights_path = OUT / '字体预览_原版四字重与中文候选_v3.png'
    assert not image_path.exists() and (not weights_path.exists())
    image.save(image_path)
    shutil.copy2(OUT / '字体预览_原版四字重与中文候选_v2.png', weights_path)
    for r in report['cmap_coverage']:
        candidate = report['optical_candidates'][r['label']]
        cmap = TTFont(candidate['path'], lazy=True).getBestCmap()
        r['missing'] = {k: ''.join((c for c in text if ord(c) not in cmap)) for k, text in sets.items()}
        assert not any(r['missing'].values())
    report.update(revision='v3 exact visible-character scope; v2 optical glyph pixels unchanged', provisional_character_counts={k: len(v) for k, v in sets.items()}, explanatory_footer_only_change=True, image_files=[dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p)) for p in [image_path, weights_path]])
    save(W / 'font_preview_audit_v3.json', report)
    save(OUT / '字体预览与覆盖核验_v3.json', report)
    shutil.copy2(OUT / '字体来源与许可记录_v2.json', OUT / '字体来源与许可记录_v3.json')
    inputs = json.loads((W / 'source_inputs.json').read_text('utf-8'))
    for row in inputs:
        assert sha(Path(row['path'])) == row['sha256'], row['path']
    state = json.loads((W / 'project_state.json').read_text('utf-8'))
    timestamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    state.update(updated_at=timestamp, phase='awaiting_requested_font_confirmation', font_preview_version='v3', font_confirmation_pending=True, approved_candidate=None, proposed_family='Source Han Sans SC', proposed_weight_mapping={'system_STD': 400, 'embedded_NewRodin_L': 350, 'embedded_NewRodin_M': 400, 'embedded_NewRodin_B': 800, 'embedded_NewRodin_EB': 900}, known_character_count=n, known_required_characters_covered=True, formal_patch_built=False, runtime_tested=False, source_unchanged=True, current_patch_unchanged=True, previews=[str(image_path), str(weights_path)], baseline_text=str(W / 'baseline_text.jsonl'), pending_macro_difference_candidates=11, remaining=['User font confirmation', 'Contextual UI/native supplement and 11 macro-difference review', 'Trace runtime text widths/overrides', 'Semantic soft-break revision with exact frozen-text identity', 'Full native font bake and approved-sample check', 'Versioned NS patch build, independent readback and delivery'])
    save(W / 'project_state.json', state)
    text = f"# 《魔界王子と魅惑のナイトメア ～甘美の口づけ～》字体确认与当前进度\n\n时间：{timestamp}{_ptp_config.value('input_4bd53a1344')}{n:,}{_ptp_config.value('input_adb17910b3')}"
    doc = OUT / '字体确认说明与当前进度_v3.md'
    assert not doc.exists()
    doc.write_text(text, 'utf-8-sig')
    save(OUT / '当前进度_v3.json', state)
    with Path(_ptp_config.value('input_b04c7c1b9f')).open('a', encoding='utf-8') as f:
        f.write(f"\n- {timestamp}{_ptp_config.value('text_data_eb44704167')}{OUT}。\n")
    print(json.dumps(dict(phase=state['phase'], previews=state['previews'], known_character_count=n, original_inputs_unchanged=True, formal_patch_built=False, report=str(doc)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
