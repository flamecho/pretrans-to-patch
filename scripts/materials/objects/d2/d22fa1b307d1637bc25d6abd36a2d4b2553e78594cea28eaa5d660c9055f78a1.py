"""Read back case archives and compare maintained helpers with accepted data."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import ast
from datetime import datetime, timezone, timedelta
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
HERE = Path(__file__).resolve().parent
ROOT = Path(_ptp_config.value('input_0f63dfe547'))
SKILL = Path(_ptp_config.value('input_0ad8178454'))
CASE = SKILL / 'project-cases/beasts-princesses-ns-20261205'
WORK = ROOT / _ptp_config.value('input_d7b093178b')
sys.path.insert(0, str(SKILL / 'scripts'))
from audit_indexed_uf_metrics import audit
from _lib.uf_font import read_font, utf8key
from _lib.indexed_uf_raster import bake_glyph_round
from _lib.cri_cpk_reader import CPK

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(message):
    stamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
    for p in (HERE / '进度.md', Path(_ptp_config.value('input_d6ab9410f9'))):
        with p.open('a', encoding='utf-8') as f:
            f.write(f'\n- {stamp}：《猛獣たちとお姫様》验收归档：{message}\n')
    print(message, flush=True)

def main():
    assert not (HERE / 'archive_verification.json').exists(), 'Inspect completed verification first.'
    extra_manifest = HERE / 'additional_source_archive_manifest.json'
    extra = load(extra_manifest) if extra_manifest.exists() else []
    for label, dirname in [('refresh_v101', _ptp_config.value('input_1067fb8507')), ('digits_v102', _ptp_config.value('input_d7b093178b'))]:
        work = ROOT / dirname
        for src in sorted(work.rglob('*')):
            if not src.is_file() or src.suffix.lower() not in ('.py', '.s', '.ps1'):
                continue
            dst = CASE / 'sources' / label / src.relative_to(work)
            if dst.exists():
                assert sha(src) == sha(dst), dst
                continue
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            assert sha(src) == sha(dst)
            extra.append({'path': str(dst), 'source': str(src), 'sha256': sha(dst), 'bytes': dst.stat().st_size})
    save(extra_manifest, extra)
    manifests = ['source_and_compact_archive_manifest.json', 'additional_source_archive_manifest.json', 'durable_supplement_manifest.json']
    copied = compressed = 0
    for name in manifests:
        for row in load(HERE / name):
            assert sha(row['source']) == row.get('uncompressed_sha256', row['sha256']), row['source']
            assert sha(row['path']) == row['sha256'], row['path']
            if 'uncompressed_sha256' in row:
                h = hashlib.sha256()
                with gzip.open(row['path'], 'rb') as f:
                    for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
                        h.update(block)
                assert h.hexdigest() == row['uncompressed_sha256']
                compressed += 1
            else:
                copied += 1
    progress(f'归档回读通过：{copied}项源码及紧凑证据、{compressed}项压缩审计资料逐项校验一致。')
    repaired = load(WORK / 'font_repair_proof.json')
    packaged = load(WORK / 'release_verification.json')
    assert sha(WORK / 'readback/SYSTEM.CPK') == packaged['cpks']['SYSTEM.CPK']['output_sha256']
    cpk = CPK(str(WORK / 'readback/SYSTEM.CPK'))
    rows = []
    try:
        for name, proof in repaired.items():
            entry = next((e for e in cpk.entries if e['name'] == 'WINDOW/FONT/' + name))
            raw = cpk.raw(entry)
            assert hashlib.sha256(raw).hexdigest() == proof['sha256']
            assert raw == (WORK / 'fonts_full' / name).read_bytes()
            font = read_font(raw)
            palette = [tuple(font.prefix[8 + i * 4:12 + i * 4]) for i in range(16)]
            p = proof['settings']
            settings = {k: p[k] for k in ('raster_size', 'baseline', 'embolden', 'outline', 'edge_softness', 'fill_softness', 'thinning', 'x_offset', 'supersample', 'thinning_mode')}
            for change in proof['changed_glyphs']:
                char = change['char']
                w, h, pixels = font.glyphs[font.mapping[utf8key(char)]]
                actual = bake_glyph_round(char, p['font'], w, h, palette, **settings)
                assert actual == pixels, (name, char, 'maintained raster differs')
            for char, sample in p['glyphs'].items():
                w, h, pixels = font.glyphs[font.mapping[utf8key(char)]]
                assert hashlib.sha256(pixels).hexdigest() == sample['pixel_sha256']
                assert bake_glyph_round(char, p['font'], w, h, palette, **settings) == pixels
            allowed = ''.join((c['char'] for c in proof['changed_glyphs']))
            result = audit((WORK / 'fonts_baseline' / name).read_bytes(), raw, '天地世界王子公主人心0123456789AWagjpqy', allowed_changes=allowed)
            assert result['declared_scope_pass'] and len(result['changed_glyphs']) == 67
            save(HERE / ('actual_metrics_' + name + '.json'), result)
            save(CASE / 'evidence/closeout' / ('actual_metrics_' + name + '.json'), result)
            rows.append({'font': name, 'digit_latin_records_byte_identical': 67, 'approved_records_byte_identical': len(p['glyphs']), 'packaged_font_sha256': proof['sha256'], 'declared_scope_pass': True})
            progress(f'{name}：新栅格工具复现67个修正字形及10个批准汉字，最终资源字节一致，其他字形未变。')
    finally:
        cpk.f.close()
    changed_docs = ['SKILL.md', 'references/cases/beasts-princesses-ns-20261205.md', 'references/native-bitmap-baseline-regressions.md', 'references/font-replacement-workflow.md', 'references/soft-wrap-and-versioned-release.md', 'references/reusable-assets.md']
    missing = []
    checked_links = 0
    for name in changed_docs:
        path = SKILL / name
        for target in re.findall('\\]\\(([^)]+)\\)', path.read_text('utf-8')):
            if '://' in target or target.startswith('#') or target.startswith('<'):
                continue
            target = target.split('#', 1)[0]
            if target:
                checked_links += 1
                if not (path.parent / target).exists():
                    missing.append({'document': name, 'target': target})
    unrelated_missing = [row for row in missing if 'sorayume-ns-20261205.md' in row['target']]
    assert len(unrelated_missing) == len(missing), missing
    parsed = 0
    for path in sorted((CASE / 'sources').rglob('*.py')):
        ast.parse(path.read_text('utf-8-sig'), filename=str(path))
        parsed += 1
    for name in ('audit_indexed_uf_metrics.py', 'test_indexed_uf_metrics.py', 'test_indexed_uf_raster_options.py', '_lib/indexed_uf_raster.py'):
        ast.parse((SKILL / 'scripts' / name).read_text('utf-8-sig'))
        parsed += 1
    quick = subprocess.run([sys.executable, '-B', '-X', 'utf8', str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)], capture_output=True, text=True, encoding='utf-8')
    assert quick.returncode == 0, quick.stdout + quick.stderr
    result = {'status': 'PASS', 'copied_files': copied, 'durable_compressed_files': compressed, 'raster_actual_resource_comparisons': rows, 'local_links_checked': checked_links, 'python_sources_parsed': parsed, 'quick_validate': quick.stdout.strip(), 'unrelated_existing_missing_links_left_unchanged': unrelated_missing, 'runtime_tested': False, 'release_modified': False}
    save(HERE / 'archive_verification.json', result)
    save(CASE / 'evidence/closeout/archive_verification.json', result)
    progress(f'技能验证通过：{parsed}份Python源码语法、{checked_links}个本地链接及技能结构校验；未改动成品。')
if __name__ == '__main__':
    main()
