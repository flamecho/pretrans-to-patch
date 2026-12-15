"""Retain the stdout and exact inputs of the maintained helper regressions."""
import _ptp_source_config_af7950bb33 as _ptp_config
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import subprocess
import sys
HERE = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_4db5c4eda4'))
FONT = _ptp_config.value('input_115fc03f34')

def main():
    tests = [('test_indexed_uf_metrics.py', []), ('test_indexed_uf_raster_options.py', ['--font', FONT, '--previous-implementation', str(HERE / 'indexed_uf_raster_before.py')]), ('test_indexed_uf_fonts.py', ['--font', FONT])]

    def run(case):
        name, flags = case
        script = SKILL / 'scripts' / name
        command = [sys.executable, '-B', '-X', 'utf8', str(script), *flags]
        p = subprocess.run(command, capture_output=True, text=True, encoding='utf-8')
        return {'script': str(script), 'sha256': hashlib.sha256(script.read_bytes()).hexdigest(), 'arguments': flags, 'returncode': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr}
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(run, tests))
    report = {'status': 'PASS' if all((r['returncode'] == 0 for r in results)) else 'FAIL', 'results': results, 'python': sys.version, 'runtime_tested': False}
    raw = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    for p in (HERE / 'skill_regression_checks.json', SKILL / 'project-cases/beasts-princesses-ns-20261205/evidence/closeout/skill_regression_checks.json'):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(raw, encoding='utf-8')
    for r in results:
        print(r['script'], r['returncode'], r['stdout'].strip(), r['stderr'].strip(), flush=True)
    assert report['status'] == 'PASS'
if __name__ == '__main__':
    main()
