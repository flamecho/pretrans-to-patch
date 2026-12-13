from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_54717ae2da as _ptp_config
import hashlib
import json
import zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(_ptp_config.value('input_26635a1348'))
ZIP_NAME = '雅恋月咏之梦_NS_CorkDeck_启动器_v0.1.0_20261208.zip'

def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    staging = ROOT / 'packages' / 'staging'
    if staging.exists():
        for p in sorted(staging.rglob('*'), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
    (staging / 'switch' / 'miyako_tsukiyomi').mkdir(parents=True)
    (staging / 'switch' / 'wine').mkdir(parents=True)
    (staging / 'docs').mkdir(parents=True)
    (staging / 'switch' / 'miyako_tsukiyomi' / 'miyako_forwarder.nro').write_bytes((ROOT / 'launcher' / 'bin' / 'miyako_forwarder.nro').read_bytes())
    (staging / 'switch' / 'wine' / 'launcher-library-v2.ini').write_text((ROOT / 'launcher' / 'config' / 'launcher-library-v2.ini').read_text(encoding='utf-8'), encoding='utf-8')
    (staging / 'docs' / '安装说明.txt').write_text(_ptp_config.value('text_data_43617d6e50'), encoding='utf-8')
    zip_path = OUT / ZIP_NAME
    with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(staging.rglob('*')):
            if p.is_file():
                zf.write(p, p.relative_to(staging).as_posix())
    manifest = {'zip': str(zip_path), 'sha256': sha256(zip_path), 'members': sorted(zipfile.ZipFile(zip_path).namelist()), 'complete_game_included': False, 'runtime_tested': False}
    (ROOT / 'evidence' / 'package-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
