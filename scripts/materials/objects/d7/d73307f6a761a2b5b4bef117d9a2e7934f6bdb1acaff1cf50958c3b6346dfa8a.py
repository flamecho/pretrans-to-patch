"""Validate archived sources and evidence without importing historical builders."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import ast
import gzip
import re
import subprocess
import sys
import zipfile
from closeout_common import *

def main():
    result = {'status': 'PASS', 'recorded_at': now(), 'python_sources': 0, 'local_links_checked': 0, 'checks': []}
    result['protected_state_matches'] = protected_state() == load(CLOSEOUT / '保留对象_清理前.json')
    assert result['protected_state_matches']
    manifest = load(CASE / 'case-evidence-manifest.json')
    for row in manifest['entries']:
        path = CASE / row['path']
        assert path.stat().st_size == row['bytes'] and sha(path) == row['sha256']
    for path in CASE.rglob('*.py'):
        compile(path.read_bytes(), str(path), 'exec')
        result['python_sources'] += 1
    docs = [SKILL / 'SKILL.md', SKILL / 'references/reusable-assets.md', SKILL / 'references/takuyo-scr2-patch-workflow.md', SKILL / 'references/takuyo-scr2-baseline-refresh.md', SKILL / 'references/cases/tsukikage-moratorium-ns-20261206.md']
    for path in docs:
        text = path.read_text(encoding='utf-8')
        for link in re.findall('(?<!!)\\[[^\\]]+\\]\\(([^)]+)\\)', text):
            if '://' in link or link.startswith('#'):
                continue
            link = link.split('#')[0]
            if link:
                assert (path.parent / link).exists(), (str(path), link)
                result['local_links_checked'] += 1
    for name in ('完整台账与源码', '保留原始资源缓存'):
        index = load(CLOSEOUT / (name + '_清单.json'))
        assert sha(index['path']) == index['sha256']
        with zipfile.ZipFile(index['path']) as archive:
            assert archive.testzip() is None
            for row in index['entries']:
                raw = archive.read(row['path'])
                assert len(raw) == row['bytes'] and hashlib.sha256(raw).hexdigest() == row['sha256']
    copy_audit = load(CLOSEOUT / '归档复制核验.json')
    for row in copy_audit['files']:
        path = CASE / row['archived']
        assert sha(path) == row['sha256']
        if 'original_sha256' in row:
            assert hashlib.sha256(gzip.decompress(path.read_bytes())).hexdigest() == row['original_sha256']
    assert not any((path.suffix.lower() in ('.xci', '.nsp', '.nca', '.keys', '.sqlite', '.bin', '.arc', '.ttf', '.otf') for path in CASE.rglob('*') if path.is_file()))
    checks = [[sys.executable, '-B', '-X', 'utf8', str(SKILL.parent / '.system/skill-creator/scripts/quick_validate.py'), str(SKILL)], [sys.executable, '-B', '-X', 'utf8', '-m', 'unittest', 'test_frozen_soft_breaks', 'test_ips_patch']]
    for args in checks:
        completed = subprocess.run(args, cwd=SKILL / 'scripts', capture_output=True, text=True, encoding='utf-8', check=True)
        result['checks'].append({'command': args, 'exit_code': completed.returncode, 'stdout': completed.stdout, 'stderr': completed.stderr})
    save(CLOSEOUT / '归档验证.json', result)
    save(CASE / 'evidence/归档验证.json', result)
    for source in sorted(CLOSEOUT.glob('*.py')):
        destination = CASE / 'closeout' / source.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source.read_bytes())
        assert sha(destination) == sha(source)
    case_manifest()
    progress(f"技能与归档验证通过：{result['python_sources']}份已归档Python源码语法有效，{result['local_links_checked']}条本地文档链接可解析；软换行及IPS辅助检查通过，持久归档逐项哈希一致。")
    print(json.dumps(result, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
