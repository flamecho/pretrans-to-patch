from __future__ import annotations
import _ptp_source_config_664804aeb3 as _ptp_config
import hashlib
import json
import math
import sys
from pathlib import Path
sys.path.insert(0, _ptp_config.value('input_5313e9a445'))
from PIL import Image, ImageDraw
WORK = Path(__file__).resolve().parents[1]
AUDIT = WORK / 'audit'
ROOT = WORK / 'production_fonts_20261204_r10'
BASE = WORK / 'production_fonts_20261204_r6'
CORPUS = AUDIT / 'production_font_corpus_20261204_r3.json'
OUTPUT = AUDIT / 'independent_rebuilt_font_validation_20261204_r10.json'
sys.path.insert(0, str(AUDIT))
import build_font_similarity_matrix as matrix

def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def font_at(root: Path, name: str):
    return matrix.read_font(root / name / 'readback', name)

def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    checkpoint = read(ROOT / 'build_checkpoint.json')
    corpus = read(CORPUS)
    required = set(corpus['required_characters'])
    assert checkpoint['status'] == 'PASS'
    assert checkpoint['completed_count'] == checkpoint['total_resources'] == 36
    assert len(required) == corpus['required_character_count'] == 3242
    assert checkpoint['required_corpus_sha256'] == sha(CORPUS)
    originals = sorted(BASE.glob('textfont*'))
    assert len(originals) == 36
    resource_results = []
    lookup_checks = 0
    preserved_mappings = 0
    preserved_original_pages = 0
    transparent_padding_checks = 0
    special_advance_checks = 0
    original_page_checks = 0
    exact_original_glyph_pixel_checks = 0
    for item in checkpoint['resources']:
        name = item['resource']
        slot, size, variant = map(int, name.removeprefix('textfont').split('_'))
        report = read(ROOT / name / 'resource_build_report.json')
        psb = ROOT / name / 'built' / f'{name}.psb'
        assert report['status'] == 'PASS'
        assert report['required_character_count'] == len(required)
        assert report['native_readback_tree_and_all_atlas_pixels_exact'] is True
        assert sha(psb) == report['compiled_psb_sha256'] == item['sha256']
        base_tree, base_pages = font_at(BASE, name)
        build_tree, build_pages = matrix.read_font(ROOT / name / 'input', name)
        tree, pages = font_at(ROOT, name)
        assert build_tree == tree
        assert len(base_tree['source']) <= len(tree['source'])
        assert tree['source'][:len(base_tree['source'])] == base_tree['source']
        assert len(build_pages) == len(pages) == len(tree['source'])
        fixed_padding = {int(page['page']): page for page in report['fixed_padding_pages']}
        changed_fixed_padding = {page_id: page for page_id, page in fixed_padding.items() if int(page['changed_unoccupied_pixels']) > 0}
        occupied = {page_id: Image.new('1', image.size, 0) for page_id, image in base_pages.items()}
        for glyph in base_tree['code'].values():
            page_id = int(glyph['id'])
            if page_id not in occupied:
                continue
            x, y, w, h = (float(glyph[k]) for k in ('x', 'y', 'w', 'h'))
            ImageDraw.Draw(occupied[page_id]).rectangle((math.floor(x), math.floor(y), math.ceil(x + w) - 1, math.ceil(y + h) - 1), fill=1)
        observed_padding_pages = set()
        for page_id, original in base_pages.items():
            actual = pages[page_id]
            assert original.size == actual.size
            old_pixels = list(original.get_flattened_data())
            new_pixels = list(actual.get_flattened_data())
            occupied_pixels = list(occupied[page_id].get_flattened_data())
            changed = [i for i, (old, new) in enumerate(zip(old_pixels, new_pixels)) if old != new]
            expected = int(fixed_padding.get(page_id, {}).get('changed_unoccupied_pixels', 0))
            assert len(changed) == expected, (name, page_id, len(changed), expected)
            if changed:
                assert page_id in changed_fixed_padding
                assert all((not occupied_pixels[i] for i in changed)), (name, page_id, 'occupied atlas pixels changed')
                assert all((new_pixels[i][3] == 0 for i in changed)), (name, page_id, 'repaired padding is not transparent')
                observed_padding_pages.add(page_id)
            else:
                assert original.tobytes() == actual.tobytes()
            original_page_checks += 1
            exact_original_glyph_pixel_checks += sum(occupied_pixels)
        assert observed_padding_pages == set(changed_fixed_padding), (name, observed_padding_pages, set(changed_fixed_padding))
        regenerated = set(report['regenerated_glyphs'])
        for char, old_mapping in base_tree['code'].items():
            if char not in regenerated:
                assert tree['code'].get(char) == old_mapping, (name, char, 'unrequested mapping drift')
                preserved_mappings += 1
        for char, record in report['regenerated_glyphs'].items():
            assert tree['code'][char] == record['after'], (name, char, 'changed glyph not read back')
        for char in required:
            glyph = tree['code'].get(char)
            assert glyph is not None, (name, char, 'missing required glyph')
            page_id = int(glyph['id'])
            assert 0 <= page_id < len(pages)
            x, y = (float(glyph['x']), float(glyph['y']))
            w, h = (float(glyph['w']), float(glyph['h']))
            assert x.is_integer() and y.is_integer()
            page = pages[page_id]
            assert 0 <= x <= x + w <= page.width and 0 <= y <= y + h <= page.height
            _, bitmap = matrix.extract_glyph(tree, pages, char)
            if not char.isspace():
                assert bitmap.getchannel('A').getbbox() is not None, (name, char, 'blank')
            lookup_checks += 1
        new_pages = range(len(base_tree['source']), len(tree['source']))
        masks = {page_id: Image.new('1', pages[page_id].size, 0) for page_id in new_pages}
        for glyph in tree['code'].values():
            page_id = int(glyph['id'])
            if page_id not in masks:
                continue
            x, y, w, h = (float(glyph[k]) for k in ('x', 'y', 'w', 'h'))
            ImageDraw.Draw(masks[page_id]).rectangle((math.floor(x), math.floor(y), math.ceil(x + w) - 1, math.ceil(y + h) - 1), fill=1)
        for page_id, mask in masks.items():
            mask_values = list(mask.get_flattened_data())
            alpha_values = list(pages[page_id].getchannel('A').get_flattened_data())
            assert all((occupied or alpha == 0 for occupied, alpha in zip(mask_values, alpha_values))), (name, page_id, 'nontransparent unused atlas pixel')
            transparent_padding_checks += 1
        if size == 16:
            source = read(WORK / 'plain' / 'font_psb' / f'{name}.json')['code']
            for char in '™®―…─':
                if char in report['regenerated_glyphs'] and char in source:
                    assert tree['code'][char]['width'] == source[char]['width'], (name, char, 'advance differs from original game font')
                    special_advance_checks += 1
            if '—' in report['regenerated_glyphs']:
                assert float(tree['code']['—']['width']) == 16.0
                special_advance_checks += 1
        resource_results.append({'resource': name, 'sha256': item['sha256'], 'required_lookups': len(required), 'regenerated': len(regenerated), 'preserved_source_pages': len(base_pages), 'new_pages': len(masks), 'new_page_unused_pixels_alpha_zero': True})
        print(f'VERIFIED {len(resource_results)}/36 {name}', flush=True)
    result = {'date': '2026-12-04', 'status': 'PASS', 'runtime_tested': False, 'candidate_root': str(ROOT), 'baseline_root': str(BASE), 'checkpoint_sha256': sha(ROOT / 'build_checkpoint.json'), 'corpus_sha256': sha(CORPUS), 'resources': len(resource_results), 'required_characters_per_resource': len(required), 'required_lookup_checks': lookup_checks, 'untouched_mapping_checks': preserved_mappings, 'original_atlas_pages_rechecked': original_page_checks, 'exact_original_glyph_pixel_checks': exact_original_glyph_pixel_checks, 'transparent_new_atlas_page_checks': transparent_padding_checks, 'original_special_advance_checks': special_advance_checks, 'all_readback_trees_and_pixels_match_compiled_inputs': True, 'resource_results': resource_results}
    OUTPUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    assert read(OUTPUT)['status'] == 'PASS'
    print(json.dumps({k: v for k, v in result.items() if k != 'resource_results'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
