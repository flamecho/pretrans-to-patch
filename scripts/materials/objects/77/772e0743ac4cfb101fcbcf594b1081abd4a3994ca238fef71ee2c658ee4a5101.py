"""Verified Adoration-only source extraction, without logging key material."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import sys
import zipfile
W = Path(__file__).resolve().parent
SKILL = Path(_ptp_config.value('input_a524417f91'))
sys.path[:0] = [str(W / 'deps'), str(SKILL / 'pretrans-to-patch/dependencies/python/cp313-win_amd64'), str(SKILL / 'pretrans-to-patch/dependencies/python/py3-none-any'), str(SKILL / 'vn-custom-bytecode-text/scripts')]
import makai_adoration_unpack as unpacker
import makai_adoration_extract as extractor
SOURCE = Path(_ptp_config.value('input_ff5ce857b8'))
PATCH = Path(_ptp_config.value('input_4edf7c30ec'))
DONOR = Path(_ptp_config.value('input_47d10b8bf5'))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    for p in [SOURCE, PATCH, DONOR]:
        assert p.is_file(), p
    target = W / 'source'
    assert not target.exists(), 'Inspect existing extraction before a retry'
    inputs = [dict(path=str(p), bytes=p.stat().st_size, sha256=sha(p)) for p in [SOURCE, PATCH, DONOR]]
    (W / 'source_inputs.json').write_text(json.dumps(inputs, ensure_ascii=False, indent=2), 'utf-8')
    unpacker.unpack(SOURCE, Path(_ptp_config.value('input_f9667f1dd0')), target)
    extractor.extract(target / 'romfs', target / 'romfs_index.json', W / 'extracted_japanese.txt', W / 'extraction_audit')
    with zipfile.ZipFile(DONOR) as z:
        z.setpassword(__import__('os').environ.get('PRETRANS_ARCHIVE_PASSWORD', '').encode('utf-8') or None)
        assert z.testzip() is None
        infos = [i for i in z.infolist() if not i.is_dir()]
        rows = []
        for info in infos:
            data = z.read(info)
            name = Path(info.filename).name
            if name.lower().endswith(('.sqlite', '.db')):
                dest = W / 'db/translation.sqlite'
            else:
                dest = W / 'db' / name
            assert not dest.exists(), dest
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            rows.append(dict(archive_name=info.filename, local=str(dest), bytes=len(data), sha256=hashlib.sha256(data).hexdigest()))
        (W / 'donor_archive.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), 'utf-8')
        print('donor:', json.dumps(rows, ensure_ascii=False))
    print('INTAKE COMPLETE', flush=True)
if __name__ == '__main__':
    main()
