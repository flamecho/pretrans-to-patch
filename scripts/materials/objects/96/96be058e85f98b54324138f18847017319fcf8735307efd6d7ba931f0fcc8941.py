"""Build complete ChillRound-based native PSP FNT resources for v0.1.2."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_cef921c101 as _ptp_config
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys
from hyakki_intake import REPORT, WORK, progress, save_json, sha256, load_cpk
import hyakki_font_preview as codec
from hyakki_build_fonts import complete_raster
ROOT = WORK / 'build_v0_1_2'
BASE_CPK = WORK / 'build' / 'replacements' / 'PSP_GAME' / 'USRDIR' / 'DATA' / 'DATA0.cpk'
SOURCES = ROOT / 'font_sources'
OUTPUT = ROOT / 'font_members'
FONT_DIR = Path(_ptp_config.value('input_3fccf37bbb'))
FONT_PATHS = {'regular': FONT_DIR / 'ChillRoundFRegular.otf', 'bold': FONT_DIR / 'ChillRoundFBold.otf'}
FONT_FACE = {'a': 'bold', 'b': 'regular', 'c': 'regular', 'd': 'bold'}
PRESERVE = {9825, 12532, 13261}

def get_face(name: str) -> str:
    return name[-5] if name[-5] in 'abcd' else 'a'

def extract_current_font_sources() -> list[dict]:
    if ROOT.exists():
        manifest = json.loads((ROOT / 'v0.1.1_font_source_manifest.json').read_text('utf-8'))
        assert len(manifest) == 18
        for row in manifest:
            assert sha256(Path(row['path']).read_bytes()) == row['sha256']
        return manifest
    ROOT.mkdir(parents=True)
    SOURCES.mkdir()
    cpk_module = load_cpk()
    archive = cpk_module.CPK(str(BASE_CPK))
    entries = {row['id']: row for row in archive.entries}
    selected = [row for row in json.loads((REPORT / 'selected_members_by_id.json').read_text('utf-8')) if row['name'].lower().endswith('.fnt')]
    proof = json.loads((REPORT / 'cpk_rebuild_proof_v0.1.1.json').read_text('utf-8'))
    expected = {row['id']: row for row in proof['members'] if row['name'].lower().endswith('.fnt')}
    assert len(selected) == len(expected) == 18
    output = []
    for metadata in selected:
        entry = entries[metadata['id']]
        raw = archive.raw(entry)
        row = expected[metadata['id']]
        assert row['name'].lower() == metadata['name'].lower()
        assert sha256(raw) == row['raw_sha256']
        target = SOURCES / f"{metadata['id']:05d}" / metadata['name'].lower()
        target.parent.mkdir()
        target.write_bytes(raw)
        output.append({**metadata, 'path': str(target), 'sha256': sha256(raw)})
    archive.f.close()
    assert len({row['id'] for row in output}) == 18
    save_json(ROOT / 'v0.1.1_font_source_manifest.json', output)
    return output

def build_one(job: tuple[dict, list[int], list[int]]) -> dict:
    metadata, required, large_required = job
    from fontTools.ttLib import TTFont
    from PIL import ImageFont
    name = metadata['name'].lower()
    target = OUTPUT / f"{metadata['id']:05d}" / name
    target.parent.mkdir(parents=True, exist_ok=True)
    original_blob = Path(metadata['path']).read_bytes()
    original = codec.read_fnt(original_blob)
    size = original['size']
    face = get_face(name)
    weight = FONT_FACE[face]
    vector = FONT_PATHS[weight]
    expected_points = set(original['glyphs'])
    needed = set(large_required if size == 28 else required)
    assert needed <= expected_points, (name, needed - expected_points)
    proof_path = WORK / 'build' / 'font_members' / f"{metadata['id']:05d}" / f'{Path(name).stem}.proof.json'
    native_proof = json.loads(proof_path.read_text('utf-8'))
    baseline = native_proof['baseline']
    font = TTFont(vector)
    cmap = font.getBestCmap()
    missing = sorted((cp for cp in expected_points if cp not in cmap or cmap[cp] == '.notdef'))
    assert set(missing) <= PRESERVE, (name, [f'U+{cp:04X}' for cp in missing])
    assert set(missing) == (PRESERVE if size != 28 else set())
    font_version = font['name'].getDebugName(5)
    font.close()
    ImageFont.truetype = lru_cache(maxsize=4)(ImageFont.truetype)
    glyphs = []
    retained = []
    for index, cp in enumerate(sorted(expected_points)):
        old = original['glyphs'][cp]
        char = chr(cp)
        if char.isspace() or cp in missing:
            glyph = dict(old)
            retained.append({'codepoint': f'U+{cp:04X}', 'character': char, 'reason': 'native whitespace metrics' if char.isspace() else 'source font lacks glyph; retain exact v0.1.1 native record', 'record_sha256': hashlib.sha256(glyph['record']).hexdigest(), 'raster_sha256': hashlib.sha256(glyph['payload']).hexdigest()})
        else:
            glyph = complete_raster(vector, char, size, baseline, old['advance'])
        assert glyph['cp'] == cp and glyph['advance'] == old['advance'], (name, f'U+{cp:04X}')
        glyphs.append(glyph)
        if index and index % 2000 == 0:
            print(f'{name}: rasterized {index}/{len(expected_points)}', flush=True)
    blob = codec.write_fnt(size, glyphs)
    target.write_bytes(blob)
    back = codec.read_fnt(target.read_bytes())
    assert codec.write_fnt(size, list(back['glyphs'].values())) == blob
    assert set(back['glyphs']) == expected_points
    for cp, old in original['glyphs'].items():
        new = back['glyphs'][cp]
        assert new['advance'] == old['advance']
        if chr(cp).isspace() or cp in missing:
            assert new['record'][:7] == old['record'][:7] and new['payload'] == old['payload']
    missing_required = [cp for cp in needed if cp not in back['glyphs']]
    assert not missing_required
    record = {'member_id': metadata['id'], 'name': name, 'path': str(target), 'face': face, 'family': '寒蝉全圆体', 'weight': weight, 'weight_class': 700 if weight == 'bold' else 400, 'font_path': str(vector), 'font_sha256': sha256(vector.read_bytes()), 'font_version': font_version, 'size_px': size, 'baseline': baseline, 'glyphs': len(expected_points), 'source_sha256': sha256(original_blob), 'target_sha256': sha256(blob), 'target_bytes': len(blob), 'required_chars': len(needed), 'required_missing': 0, 'preserved_native_glyphs': retained, 'all_advances_preserved': True, 'encoding_and_codepoint_set_preserved': True, 'supersampling': 8, 'raster_filter': 'Lanczos', 'coverage_levels': 16, 'runtime_tested': False}
    save_json(target.with_suffix('.proof.json'), record)
    print(f'{name}: PASS {len(expected_points)} glyphs {len(blob)} bytes {weight}', flush=True)
    return record

def main() -> None:
    state = json.loads((REPORT / '当前阶段.json').read_text('utf-8'))
    assert state['font_approval_received'] is True
    assert state['approved_weight_mapping'] == {'a': 'Bold', 'b': 'Regular', 'c': 'Regular', 'd': 'Bold'}
    metadata = extract_current_font_sources()
    required = sorted({ord(c) for c in (REPORT / 'final_required_characters.txt').read_text('utf-8') if not c.isspace()})
    rows = [json.loads(line) for line in (REPORT / 'translation_wording_prepared.jsonl').read_text('utf-8').splitlines()]
    import re
    large = sorted({ord(c) for row in rows for text in re.findall('\\[f size="200"\\](.*?)\\[/f\\]', row['translation'], re.S) for c in text if not c.isspace()})
    jobs = [(row, required, large) for row in metadata]
    proofs = []
    with ProcessPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(build_one, job) for job in jobs]
        for future in as_completed(futures):
            proofs.append(future.result())
            proofs.sort(key=lambda row: row['member_id'])
            save_json(ROOT / 'font_build_checkpoint.json', proofs)
            progress(f'寒蝉全圆体全量FNT重建{len(proofs)}/18；非字形资源维持v0.1.1，游戏未运行。')
    proofs.sort(key=lambda row: row['member_id'])
    result = {'status': 'PASS_STATIC_FONT_BUILD', 'baseline': 'v0.1.1', 'font_family': '寒蝉全圆体', 'version': '3.200', 'weight_mapping': {'a': 'Bold', 'b': 'Regular', 'c': 'Regular', 'd': 'Bold'}, 'font_count': len(proofs), 'required_nonspace_codepoints': len(required), 'required_large_codepoints': len(large), 'fonts': proofs, 'all_advances_preserved': all((row['all_advances_preserved'] for row in proofs)), 'all_codepoint_sets_preserved': all((row['encoding_and_codepoint_set_preserved'] for row in proofs)), 'runtime_tested': False}
    save_json(ROOT / 'chillround_font_build_proof.json', result)
    progress('寒蝉全圆体完整原生FNT 18/18构建完成；代码点集合、全部原字步、三个缺失字形与空白原字形保持；进入原生CPU查找与容器重建。')
    print(json.dumps({'status': result['status'], 'fonts': len(proofs), 'required_chars': len(required), 'all_advances_preserved': result['all_advances_preserved'], 'all_codepoint_sets_preserved': result['all_codepoint_sets_preserved']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
