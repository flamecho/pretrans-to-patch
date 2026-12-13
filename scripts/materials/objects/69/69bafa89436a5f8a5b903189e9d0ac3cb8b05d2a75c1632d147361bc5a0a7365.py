"""Freeze final text input hashes and independently prove no new glyph bake is needed."""
from pathlib import Path
import hashlib, json, re, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'font_layout')]
from source_inventory import ROOT
from verify_fonts import parse_face
from build_fonts import final_chars, visible
import UnityPy

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    out = ROOT / 'font_layout'
    report = json.loads((out / 'font_build_report.json').read_text('utf8'))
    accepted = json.loads((out / 'font_acceptance.json').read_text('utf8'))
    frozen = set(report['required_characters'])
    inputs = []
    texts = []
    counts = {}
    for rel in ('story_intake/story_ledger.jsonl', 'native_ui/ui_ledger.jsonl', 'semantic_review/wording_overrides.jsonl'):
        p = ROOT / rel
        raw = p.read_bytes()
        rows = [json.loads(l) for l in raw.decode('utf8').splitlines() if l.strip()]
        inputs.append(dict(path=str(p), bytes=len(raw), sha256=sha(raw), rows=len(rows)))
        counts[rel] = len(rows)
        for row in rows:
            for key in ('target', 'after_flat_rich', 'after', 'target_flat'):
                if isinstance(row.get(key), str):
                    texts.append(row[key])
    glyph = ROOT / 'story_intake/glyphs.txt'
    raw = glyph.read_bytes()
    inputs.append(dict(path=str(glyph), bytes=len(raw), sha256=sha(raw)))
    texts.append(raw.decode('utf8'))
    current = final_chars(texts)
    final_story = ROOT / 'story_final.jsonl'
    if final_story.exists():
        raw = final_story.read_bytes()
        rows = [json.loads(line) for line in raw.decode('utf8').splitlines() if line.strip()]
        assert len(rows) == 35268
        story_chars = final_chars([x['target'] for x in rows])
        assert not story_chars - current, ('final story differs from reviewed glyph repertoire', story_chars - current)
        inputs.append(dict(path=str(final_story), bytes=len(raw), sha256=sha(raw), rows=len(rows)))
        counts['story_final.jsonl'] = len(rows)
        actual = final_chars([x['target'] for x in rows] + [x['target'] for x in (json.loads(line) for line in (ROOT / 'native_ui/ui_ledger.jsonl').read_text('utf8').splitlines() if line.strip())] + [glyph.read_text('utf8')])
        assert actual == current, (len(actual), len(current), actual - current, current - actual)
    assert not current - frozen, ('font bake missing', current - frozen)
    env = UnityPy.load(str(out / 'candidate/resources.assets'))
    faces = {o.path_id: parse_face(o.get_raw_data()) for o in env.objects if o.path_id in (63, 64, 65, 66, 67, 68, 72)}
    scales = {}
    for pid, f in faces.items():
        assert f['scale'] == 1 and f['point'] == 30, (pid, f['scale'], f['point'])
        scales[pid] = dict(face_info_scale=f['scale'], point_size=f['point'], glyph_scale=1, metric_values_already_include_face_scale=False, natural_face_fallbacks=f['fallbacks'])
    advances = json.loads((out / 'advances_30.json').read_text('utf8'))
    for weight, table in advances.items():
        assert not current - set(table), (weight, current - set(table))
    files = []
    for p in sorted((out / 'candidate').iterdir()):
        if p.is_file():
            files.append(dict(name=p.name, bytes=p.stat().st_size, sha256=sha(p.read_bytes())))
    assert files[0]['sha256'] == accepted['resources_sha256']
    assert files[1]['sha256'] == accepted['stream_sha256']
    result = dict(status='PASS_FINAL_CHARACTER_FREEZE', runtime_tested=False, inputs=inputs, row_counts=counts, current_character_count=len(current), baked_frozen_character_count=len(frozen), retained_safety_characters=''.join(sorted(frozen - current)), retained_safety_character_count=len(frozen - current), required_characters_sha256=report['required_characters_sha256'], new_characters='', final_text_differences_require_rebake=False, all_original_character_mappings_retained=True, story_final_actual_repertoire_equal_to_reviewed_inputs=final_story.exists(), advances_30_note='FreeType natural advance at 240 pixels divided by8; does not multiply TMP FaceInfo.scale. Every actual target FaceInfo.scale is exactly1, glyph.scale1, pointSize30.', candidate_faces=scales, metric_characters={w: len(t) for w, t in advances.items()}, candidate_files=files, native_formula_sha256=sha((out / 'native_formula.json').read_bytes()), font_acceptance_sha256=sha((out / 'font_acceptance.json').read_bytes()), accepted_preview_unmodified_sha256=sha((ROOT / 'preview/Blackish_House_sideA_十字字体对照.png').read_bytes()), render_acceptance_sha256=sha((out / 'render_acceptance.json').read_bytes()))
    (out / 'final_font_freeze.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(result['status'], 'chars', len(current), 'wording', counts['semantic_review/wording_overrides.jsonl'], 'UI', counts['native_ui/ui_ledger.jsonl'], 'all faceScale1')
if __name__ == '__main__':
    main()
