"""BWS-only archival maintenance. No game/package writes or deletion."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_80e860080d as _ptp_config
import ast, gzip, hashlib, importlib.util, json, os, shutil, sys, zipfile
from pathlib import Path
from datetime import datetime, timezone, timedelta
CASE = Path(__file__).resolve().parents[1]
HERE = CASE / 'closeout'
SKILL = CASE.parents[2]
WORK = Path(_ptp_config.value('input_6711fb8fb7'))
FONTWORK = Path(_ptp_config.value('input_f9f13d5bb0'))
REPORT = Path(_ptp_config.value('input_8151148acd'))
RELEASES = Path(_ptp_config.value('input_e480c46de3'))
ORIGINAL = Path(_ptp_config.value('input_e928acffc7'))
DATABASE = Path(_ptp_config.value('input_7960237bff'))
GLOBAL_LOG = Path(_ptp_config.value('input_a2f40c61a9'))
sys.stdout.reconfigure(encoding='utf-8')

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        while (block := f.read(8 * 1024 * 1024)):
            h.update(block)
    return h.hexdigest()

def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def progress(text):
    stamp = datetime.now(timezone(timedelta(hours=8))).strftime('%Y-%m-%d %H:%M:%S')
    for path in (HERE / '进度.md', REPORT / '进度.md', GLOBAL_LOG):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('a', encoding='utf-8') as f:
            f.write(f'\n- {stamp} BWS归档清理：{text}\n')

def main():
    assert SKILL.name == 'pretrans-to-patch', SKILL
    entries = []

    def archive(source, relative, compress=False):
        source = Path(source)
        target = CASE / relative
        assert source.is_file(), source
        target.parent.mkdir(parents=True, exist_ok=True)
        raw = source.read_bytes()
        if compress:
            target = target.with_name(target.name + '.gz')
            target.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
            assert gzip.decompress(target.read_bytes()) == raw
        else:
            target.write_bytes(raw)
            assert target.read_bytes() == raw
        entries.append(dict(source=str(source), path=str(target), relative=target.relative_to(CASE).as_posix(), bytes=target.stat().st_size, sha256=digest(target), source_bytes=len(raw), source_sha256=hashlib.sha256(raw).hexdigest(), gzip=compress))
    for root, label in ((WORK, 'revision'), (FONTWORK, 'font-review'), (WORK / 'softwrap_v103', 'softwrap')):
        for path in sorted(root.glob('*.py')):
            archive(path, Path('sources') / label / path.name)
    tools = Path(_ptp_config.value('input_80a16f0932'))
    vn = Path(_ptp_config.value('input_9b191d7311'))
    for name in ('bws_stcm_rewrite.py', 'bws_repair_stcm.py', 'bws_ffu_font.py', 'bws_glossary.py', 'bws_gbnl.py', 'gstl_native.py', 'build_bws_patch.py'):
        archive(tools / name, Path('sources/local-tools') / name)
    for name in ('cpk.py', 'bwolves_extract.py'):
        source = vn / name
        if not source.exists():
            source = tools / name
        archive(source, Path('sources/extraction-tools') / name)
    for root, label in ((Path(_ptp_config.value('input_e930997c68')), 'wrap-audit'), (Path(_ptp_config.value('input_e228ef28a4')), 'font-audit')):
        for path in sorted(root.iterdir()):
            if path.is_file():
                archive(path, Path('evidence') / label / path.name, path.stat().st_size > 200000 and path.suffix != '.png')
    for path in sorted(FONTWORK.iterdir()):
        if path.is_file() and path.suffix in ('.json', '.txt', '.log', '.png', '.html'):
            archive(path, Path('evidence/font-review') / path.name, path.stat().st_size > 200000 and path.suffix != '.png')
    for name in ('overrides.json', 'reviewed_initial_fallbacks.json', 'review_kind3.txt', 'review_kind4.txt', 'fallback_review.txt', 'unresolved.json', 'dialogue_inventory.json'):
        source = WORK / 'softwrap_v103' / name
        archive(source, Path('evidence/planning') / name, source.stat().st_size > 200000)
    archive(WORK / '进度.md', Path('evidence/project-progress.md'))
    fonts = Path(_ptp_config.value('input_018270c45a'))
    sourcefont_records = []
    for family in ('文鼎PL简报宋', '寒蝉锦书宋', 'source-han-serif'):
        for path in sorted((fonts / family).rglob('*')):
            if not path.is_file():
                continue
            if path.suffix.lower() in ('.ttf', '.otf', '.ttc'):
                sourcefont_records.append(dict(path=str(path), bytes=path.stat().st_size, sha256=digest(path), disposition='retained in shared font directory'))
            elif path.suffix.lower() in ('.txt', '.md') or 'license' in path.name.lower():
                archive(path, Path('evidence/font-notices') / family / path.relative_to(fonts / family))
    dump(HERE / 'source-fonts.json', sourcefont_records)
    release_records = []
    for path in sorted(RELEASES.glob('[[]NS-JP]BLACK WOLVES SAGA*')):
        for leaf in [path] if path.is_file() else sorted((p for p in path.rglob('*') if p.is_file())):
            release_records.append(dict(path=str(leaf), bytes=leaf.stat().st_size, sha256=digest(leaf)))
    accepted = next((x for x in release_records if x['path'].endswith('_v1.0.3_简体中文软换行修订_20261204.zip')))
    assert accepted['sha256'] == 'e5e505d0d56317a348dab1fc5d94f1d7fbfb1e4479c62a9d84ed9886bb8a7420'
    dump(HERE / 'protected-releases.json', release_records)
    progress(f'技能资料已按源码/字体预览/排版证据分类复制并逐项核对；正在核实原始XCI与译库身份。验收成品{len(release_records)}个文件已记录哈希，尚未清理。')
    original_hash = digest(ORIGINAL)
    assert original_hash == '027ed69b59d67f88a3c2fb2fa0e496e07572fb5b133289995b8a99429cc8ab1b'
    inputs = [dict(path=str(p), bytes=p.stat().st_size, sha256=digest(p) if p != ORIGINAL else original_hash, disposition='original input; never recycle') for p in (ORIGINAL, DATABASE)]
    dump(HERE / 'protected-inputs.json', inputs)
    sys.path[:0] = [str(WORK / 'softwrap_v103/pydeps'), str(FONTWORK / 'pydeps'), str(vn), str(tools)]
    import importlib.metadata as metadata
    versions = {}
    for package in ('Pillow', 'fonttools', 'capstone', 'lz4', 'jieba', 'unicorn'):
        try:
            versions[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            versions[package] = 'not resolved; see historical runtime path'
    dump(HERE / 'dependencies.json', dict(python=sys.version, runtime=sys.executable, packages=versions, historical_sources_are_not_standalone=True, dependencies_not_copied=True, notes=['Sources retain absolute title paths for provenance. Rebase adapters/imports explicitly before reuse.', 'Old build_bws_patch/bws_stcm_rewrite translation split policies are superseded; do not use them as generic wrap rules.']))
    from cpk import CPK
    from gstl_native import read as historical_read, rewrite as historical_rewrite
    spec = importlib.util.spec_from_file_location('archived_gstl64', SKILL / 'scripts/_lib/gstl64.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    cpk = CPK(str(WORK / 'softwrap_v103/baseline/DATA.cpk'))
    table_checks = []
    try:
        for e in cpk.entries:
            if e['name'] not in {'DATABASE/strOption.gstr', 'DATABASE/strSystem.gstr', 'DATABASE/strGame.gstr', 'DATABASE/strNameEntry.gstr'}:
                continue
            raw = cpk.raw(e)
            if not raw.startswith(b'GSTL'):
                continue
            expected = historical_read(raw)
            actual = helper.read(raw)
            assert actual['rows'] == expected['rows'] and actual['strings'] == expected['strings']
            assert helper.rewrite(raw, {}) == (raw, [])
            key = actual['rows'][0]['key']
            edits = {key: actual['rows'][0]['value'] + '（归档内存验证）'}
            new, changed = helper.rewrite(raw, edits)
            assert (new, changed) == historical_rewrite(raw, edits)
            table_checks.append(dict(member=e['name'], rows=len(actual['rows']), source_sha256=hashlib.sha256(raw).hexdigest(), independent_parser_equal=True, noop_exact=True, in_memory_rewrite_equal=True))
    finally:
        cpk.f.close()
    assert len(table_checks) >= 4
    syntax = 0
    for path in (CASE / 'sources').rglob('*.py'):
        ast.parse(path.read_text(encoding='utf-8-sig'))
        syntax += 1
    dump(HERE / 'validation-results.json', dict(status='PASS', historical_python_sources_parsed=syntax, generic_gstl64_real_table_checks=table_checks, game_files_written=False, runtime_tested=False))
    dump(CASE / 'archive-manifest.json', dict(schema=1, title_case_only=True, excludes=['original game images', 'game executables', 'game CPK/FFU payloads', 'keys', 'release ZIPs', 'copied Python dependencies'], entries=entries, archived_files=len(entries), archived_bytes=sum((x['bytes'] for x in entries)), original_bytes=sum((x['source_bytes'] for x in entries)), mutable_closeout_records='closeout records are checked separately and excluded from this immutable copy manifest'))
    for item in entries:
        assert digest(Path(item['path'])) == item['sha256']
    progress(f"归档逐项回读通过：{len(entries)}个文件、{sum((x['bytes'] for x in entries)):,}字节；{syntax}份历史Python源码语法可读；新增GSTL助手与{len(table_checks)}张实际设置/系统表的独立解析及内存改写一致。原始XCI哈希匹配；准备回收前检查。")
    print(json.dumps(dict(status='ARCHIVE_VERIFIED', files=len(entries), bytes=sum((x['bytes'] for x in entries)), releases=len(release_records), original_inputs=len(inputs), gstl_tables=len(table_checks)), ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
