"""Create an exact two-workspace, archive-gated recycle-only plan."""
import _ptp_source_config_ddac50ad89 as _ptp_config
from pathlib import Path
import ast
import hashlib
import json
HERE = Path(__file__).resolve().parent
ROOT = Path(_ptp_config.value('input_80143d06dc'))
SKILL = Path(_ptp_config.value('input_bca1fc9a6d'))
CASE = SKILL / 'project-cases/beasts-princesses-ns-20261205'
HISTORICAL = ROOT / '解析报告/TOKYO_YAMANOTE_双作归档清理_20261205'
WORKS = [ROOT / _ptp_config.value('input_c13c364e3f'), ROOT / _ptp_config.value('input_c89a4dceb8')]

def load(path):
    return json.loads(Path(path).read_text('utf-8-sig'))

def save(path, obj):
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def row(path):
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path)}

def main():
    assert not (HERE / 'cleanup-manifest.json').exists(), 'Inspect completed plan before retrying.'
    assert load(HERE / 'archive_verification.json')['status'] == 'PASS'
    inventory = load(HERE / 'workspace_inventory.json')
    assert [r['path'] for r in inventory] == [str(p) for p in WORKS]
    script = (HISTORICAL / 'recycle_workspace.ps1').read_text('utf-8-sig')
    script = script.replace('YamanoteRecycleNative', 'BeastsRecycleNative')
    script = script.replace(_ptp_config.value('input_4cc23acd8a'), _ptp_config.value('input_5082f379ae'))
    script = script.replace("$path.StartsWith($_+'\\',[StringComparison]::OrdinalIgnoreCase)", '[string]::Equals($path,$_,[StringComparison]::OrdinalIgnoreCase)')
    script = script.replace(_ptp_config.value('original_text_25ab904325'), _ptp_config.value('replacement_text_4858981ef3'))
    script = script.replace(_ptp_config.value('original_text_876b4840af'), _ptp_config.value('replacement_text_e5fd57a527'))
    script = script.replace('accepted_release_and_install_unchanged', 'accepted_releases_unchanged')
    script = script.replace('$binBytes=[long](($before | Where-Object payload_exists | Measure-Object metadata_bytes -Sum).Sum)', _ptp_config.value('input_9606d1822e'))
    assert _ptp_config.value('input_28301508bb') not in script and _ptp_config.value('input_86e14dd13b') not in script
    assert '[string]::Equals($path,$_,[StringComparison]::OrdinalIgnoreCase)' in script
    assert 'BeastsRecycleNative]::BinBytes' in script
    (HERE / 'recycle_workspace.ps1').write_text(script, encoding='utf-8')
    native = (HISTORICAL / 'recycle_only_native.cs').read_text('utf-8-sig').replace('YamanoteRecycleNative', 'BeastsRecycleNative')
    needle = '    [ComImport, Guid("3AD05575-8857-4850-9277-11B85BDB8E09")]'
    addition = '    [StructLayout(LayoutKind.Sequential)]\n    private struct SHQUERYRBINFO {\n        public uint cbSize;\n        public long i64Size;\n        public long i64NumItems;\n    }\n    [DllImport("shell32.dll", CharSet=CharSet.Unicode)]\n    private static extern int SHQueryRecycleBinW(string root, ref SHQUERYRBINFO info);\n    public static long BinBytes(string root) {\n        var info = new SHQUERYRBINFO();\n        info.cbSize = (uint)Marshal.SizeOf(typeof(SHQUERYRBINFO));\n        Marshal.ThrowExceptionForHR(SHQueryRecycleBinW(root, ref info));\n        if (info.i64Size < 0) throw new InvalidOperationException("Negative Recycle Bin size");\n        return info.i64Size;\n    }\n\n'
    assert needle in native
    (HERE / 'recycle_only_native.cs').write_text(native.replace(needle, addition + needle), encoding='utf-8')
    releases = load(HERE / 'protected_releases_before.json')
    for r in releases:
        assert sha(r['path']) == r['sha256'], r['path']
    fonts = [Path(p) for p in (_ptp_config.value('input_7db37977ef'), _ptp_config.value('input_6db85fc84a'), _ptp_config.value('input_f4cbe07f2f'))]
    fonts += [Path(r['source']) for r in load(HERE / 'source_and_compact_archive_manifest.json') if 'font_provenance' in r['path']]
    protected_fonts = [row(p) for p in sorted(set(fonts))]
    save(HERE / 'protected_font_inputs_before.json', protected_fonts)
    originals = load(HERE / 'protected_originals_before.json')
    protected_inventory = []
    dispositions = []
    for r in originals:
        current = Path(r['path'])
        if not current.exists():
            expected_game = Path(_ptp_config.value('input_c7e1f6e191'))
            assert current == expected_game, ('unresolved original', current)
            current = Path(_ptp_config.value('input_a487f2ed77')) / current.name
        st = current.stat()
        assert st.st_size == r['bytes'] and st.st_mtime_ns == r['mtime_ns']
        dispositions.append({'original_path': r['path'], 'current_path': str(current), 'size_and_mtime_match_preparation_snapshot': True, 'external_location_change': str(current) != r['path'], 'moved_or_restored_by_this_task': False})
        protected_inventory.append({'path': str(current), 'bytes': st.st_size, 'last_write_ticks': st.st_mtime_ns // 100 + 621355968000000000})
    save(HERE / 'original_input_disposition.json', dispositions)
    case_files = []
    permitted_suffixes = {'.py', '.s', '.ps1', '.json', '.txt', '.md', '.png'}
    for p in sorted(CASE.rglob('*')):
        if p.is_file():
            assert p.suffix.lower() in permitted_suffixes, ('unexpected case asset', p)
            assert p.read_bytes()[:4] not in (b'CPK ', b'\x7fELF', b'NSO0', b'PK\x03\x04')
            case_files.append(row(p))
    save(CASE / 'archive_manifest_before_cleanup.json', {'status': 'PASS', 'files': case_files, 'excluded': ['game', 'executables', 'complete native fonts', 'CPK', 'database', 'keys', 'release ZIP'], 'sources_are_historical_title_bound_snapshots': True})
    gate_paths = [Path(r['path']) for r in case_files]
    gate_paths += [CASE / 'archive_manifest_before_cleanup.json']
    gate_paths += [Path(r['path']) for r in load(HERE / 'durable_supplement_manifest.json')]
    gate_paths += [HERE / n for n in ['archive_verification.json', 'source_and_compact_archive_manifest.json', 'additional_source_archive_manifest.json', 'durable_supplement_manifest.json', 'workspace_inventory.json', 'protected_originals_before.json', 'protected_releases_before.json', '用户验收与成品保护.json', 'protected_font_inputs_before.json', 'original_input_disposition.json', 'recycle_workspace.ps1', 'recycle_only_native.cs']]
    gate_paths += [SKILL / n for n in ['SKILL.md', 'references/cases/beasts-princesses-ns-20261205.md', 'references/native-bitmap-baseline-regressions.md', 'references/font-replacement-workflow.md', 'references/soft-wrap-and-versioned-release.md', 'references/reusable-assets.md', 'scripts/audit_indexed_uf_metrics.py', 'scripts/test_indexed_uf_metrics.py', 'scripts/test_indexed_uf_raster_options.py', 'scripts/_lib/indexed_uf_raster.py']]
    gate_files = [row(p) for p in sorted(set(gate_paths))]
    save(HERE / 'archive-gate.json', {'status': 'PASS', 'files': gate_files, 'runtime_tested': False, 'user_accepted': True})
    protected = [ROOT / '提取结果', ROOT / 'tools', ROOT / 'resources/fonts', SKILL, ROOT / '解析报告', Path(_ptp_config.value('input_ce963e54e0')), Path(_ptp_config.value('input_380cf207e7')), Path(_ptp_config.value('input_d2e1f15807')), Path(_ptp_config.value('input_a487f2ed77'))]
    config = {'schema_version': 1, 'action': 'os_recycle_only', 'allowed_roots': [str(p) for p in WORKS], 'targets': inventory, 'archive_gate': str(HERE / 'archive-gate.json'), 'protected_hashes': releases + protected_fonts, 'protected_inventory': protected_inventory, 'protected_paths': [str(p) for p in protected], 'authorization': '用户已验收，并明确要求归档可复用资料后将临时产物移入回收站。', 'forbidden': ['permanent delete', 'empty recycle bin', 'overwrite release', 'rollback release']}
    save(HERE / 'cleanup-manifest.json', config)
    print(f'回收清单已生成：{len(inventory)}个明确工作区；{len(gate_files)}项归档/技能文件进入哈希门禁。')
if __name__ == '__main__':
    main()
