"""Version-locked native rePatch staging; game inputs are read-only."""
import _ptp_source_config_af7950bb33 as _ptp_config
import hashlib
import json
import shutil
import sys
from pathlib import Path
W = Path(__file__).resolve().parent
sys.path.insert(0, _ptp_config.value('input_5791459588'))
from cpk_stream_repack import repack, file_sha

def main():
    report = json.loads((W / 'script_report.json').read_text('utf8'))
    dest = W / 'stage/rePatch/PCSG00745'
    dest.mkdir(parents=True, exist_ok=True)
    replacements = {r['member']: W / 'translated' / r['member'] for r in report['changes']}
    for row in report['changes']:
        assert file_sha(replacements[row['member']]) == row['output_sha256']
    cpk = dest / 'data.cpk'
    result = repack(W / 'dec/data.cpk', cpk, replacements)
    for source, name in [(W / 'native/eboot.bin', 'eboot.bin'), (W / 'font/zhfont.otf', 'zhfont.otf')]:
        assert not (dest / name).exists()
        shutil.copyfile(source, dest / name)
    result['source_cpk_sha256'] = file_sha(W / 'dec/data.cpk')
    result['source_cpk_bytes'] = (W / 'dec/data.cpk').stat().st_size
    result['runtime_tested'] = False
    result['overlay_files'] = [dict(path=p.relative_to(W / 'stage').as_posix(), sha256=file_sha(p), size=p.stat().st_size) for p in sorted(dest.iterdir())]
    (W / 'resource_report.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), 'utf8')
    print(json.dumps(result, ensure_ascii=False))
if __name__ == '__main__':
    main()
