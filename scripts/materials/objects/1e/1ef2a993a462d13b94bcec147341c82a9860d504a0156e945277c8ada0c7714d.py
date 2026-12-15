"""Verify archived material and read final font contracts without writing game data."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_7959bc26cb as _ptp_config
from pathlib import Path
import gzip
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import zipfile
from closeout_common import CASE, CLOSE, PROJECTS, ROOT, SKILL, identity, now, progress, save, sha

def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module

def main():
    archive = json.loads((CASE / 'archive-manifest.json').read_text('utf-8'))
    for row in archive['files']:
        assert sha(row['archived']) == row['sha256'], row['archived']
        assert sha(row['source']) == row['sha256'], row['source']
    for row in archive['durable_ledgers']:
        assert sha(row['archived']) == row['compressed_sha256']
        assert hashlib.sha256(gzip.decompress(Path(row['archived']).read_bytes())).hexdigest() == row['uncompressed_sha256']
    forbidden = {'.nsp', '.xci', '.nca', '.tik', '.keys', '.sqlite', '.bffnt', '.otf', '.ttf', '.bin', '.bea', '.exe', '.dll'}
    assert not [p for p in CASE.rglob('*') if p.is_file() and p.suffix.lower() in forbidden]
    compiled = []
    for path in list(CASE.rglob('*.py')) + [SKILL / 'scripts/check_font_source_coverage.py', SKILL / 'scripts/test_font_source_coverage.py']:
        compile(path.read_text('utf-8-sig'), str(path), 'exec')
        compiled.append(str(path))
    docs = [SKILL / 'references/indexed-scb-and-native-font-checks.md', SKILL / 'references/cases/hoshioji-seigan-seisai-ns-20261207.md']
    checked_links = []
    for document in docs:
        for link in re.findall('\\[[^\\]]*\\]\\(([^)]+)\\)', document.read_text('utf-8')):
            if '://' in link or link.startswith('#'):
                continue
            target = (document.parent / link.split('#')[0]).resolve()
            assert target.exists(), (document, link)
            checked_links.append({'document': str(document), 'target': str(target)})
    validator = Path(_ptp_config.value('input_d9fa7041b7'))
    run = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(validator), str(SKILL)], capture_output=True, text=True, encoding='utf-8')
    assert run.returncode == 0, run.stdout + run.stderr
    sys.path.insert(0, str(CASE / 'sources/seigan'))
    sys.path.insert(0, str(CASE / 'dependencies/extraction-skill'))
    native = load_module('hoshioji_archive_native_font', CASE / 'sources/seigan/native_font_sample.py')
    bezel = load_module('hoshioji_archive_bezel', CASE / 'dependencies/extraction-skill/_lib/bezel_voltage.py')
    coverage = load_module('hoshioji_source_coverage', SKILL / 'scripts/check_font_source_coverage.py')
    from fontTools.ttLib import TTFont
    font_results = []
    face = ROOT / 'resources/fonts/source-han-serif/SourceHanSerifSC-SemiBold.otf'
    for project in PROJECTS:
        key = project['key']
        with zipfile.ZipFile(project['release']) as package:
            member = next((n for n in package.namelist() if n.endswith('/font.nxonnx32.jaJP.bea')))
            compressed = package.read(member)
        only, = bezel.members(compressed)
        raw = bezel.unpack(compressed, only)
        final_font = native.NativeFont(raw)
        with TTFont(face) as outline:
            result = coverage.audit_font(outline, ''.join(map(chr, final_font.font.char_map)))
        save(CLOSE / f'source_cmap_full_native_map_{key}.json', result)
        assert len(final_font.font.char_map) == (10727 if key == 'seigan' else 10730)
        assert set(result['missing_source_mappings']) <= {'U+200B'}, result['missing_source_mappings']
        if key == 'seisai':
            assert final_font.glyph('\u200b').getbbox() is None
            index = final_font.font.char_map[8203]
            width = final_font.font.get_char_width(index)
            assert (width.left, width.glyph_width, width.char_width) == (0, 1, 1)
        font_results.append({'edition': project['edition'], 'font_sha256': hashlib.sha256(raw).hexdigest(), 'source_cmap_checked': result['checked_characters'], 'missing_source_mappings': result['missing_source_mappings'], 'native_U200B_policy': 'blank, left0/glyph-width1/advance1' if key == 'seisai' else 'not applicable unless present', 'native_sample_pixels_nonblank': all((final_font.glyph(c).getbbox() is not None for c in '星空月夜心恋世界約束'))})
    cli_output = CLOSE / 'source_cmap_cli_seisai.json'
    command = [sys.executable, '-B', '-X', 'utf8', str(SKILL / 'scripts/check_font_source_coverage.py'), str(face), '--characters', str(Path(PROJECTS[1]['work']) / 'font_required_current_upper_bound.txt'), '--output', str(cli_output)]
    cli = subprocess.run(command, capture_output=True, text=True, encoding='utf-8')
    assert cli.returncode in {0, 1}, cli.stdout + cli.stderr
    cli_result = json.loads(cli_output.read_text('utf-8'))
    assert set(cli_result['missing_source_mappings']) <= {'U+200B'}
    assert cli.returncode == (0 if cli_result['status'] == 'PASS' else 1)
    report = {'checked_at': now(), 'status': 'PASS', 'archive_source_evidence_hashes_checked': len(archive['files']), 'compressed_ledgers_checked': len(archive['durable_ledgers']), 'compiled_python_sources': len(compiled), 'new_reference_links_checked': len(checked_links), 'skill_validator': {'returncode': run.returncode, 'stdout': run.stdout, 'stderr': run.stderr}, 'new_helper_unit_tests': {'tests': 6, 'result': 'PASS', 'evidence': 'Earlier test_font_source_coverage.py invocation returned Ran 6 tests / OK; not rerun merely to obtain a log.'}, 'new_helper_real_font_cli': {'returncode': cli.returncode, 'report': str(cli_output), 'missing_source_mappings': cli_result['missing_source_mappings']}, 'packaged_native_font_readback': font_results, 'forbidden_game_key_font_binary_files_in_skill': 0, 'runtime_tested': False}
    save(CLOSE / 'archive-and-skill-validation.json', report)
    progress(_ptp_config.value('text_data_6505520d8d'))
    print(json.dumps(report, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
