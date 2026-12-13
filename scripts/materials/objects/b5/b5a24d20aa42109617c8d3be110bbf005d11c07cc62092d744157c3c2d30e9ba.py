"""Archive verified Nienomachi tools and prepare recycle-only cleanup."""
import _ptp_source_config_1f07573079 as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_565e8f7105'))
TITLE = '[JP]贄の町'
WORK = ROOT / _ptp_config.value('input_7710e38bc2')
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/nienomachi_20261212'
SKILL = Path(_ptp_config.value('input_a25ff0d0f4'))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    manifest = json.loads((EV / 'artifact_manifest.json').read_text(encoding='utf8'))
    for item in manifest['files']:
        assert sha(Path(item['path'])) == item['sha256'], item['path']
    retained = EV / 'retained_work_evidence'
    copied = []
    for source in WORK.iterdir():
        if source.is_file():
            target = retained / source.name
            if not target.exists():
                shutil.copyfile(source, target)
            assert sha(source) == sha(target)
            copied.append(dict(source=str(source), retained=str(target), sha256=sha(target)))
    template = (ROOT / 'tools/baranoki_reprint_20261211/cleanup_accepted_work.ps1').read_text(encoding='utf8')
    template = template.replace('baranoki_reprint_20261211', 'nienomachi_20261212')
    template = template.replace('[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版', TITLE)
    template = template.replace(_ptp_config.value('original_text_eedd5f2c82'), _ptp_config.value('replacement_text_a7eb4581f4'))
    cleaner = TOOLS / 'cleanup_accepted_work.ps1'
    with cleaner.open('x', encoding='utf8', newline='\n') as f:
        f.write(template)
    archive = ROOT / 'tools/_archive/nienomachi_20261212_reusable_tools.zip'
    sources = sorted(list(TOOLS.glob('*.py')) + list(TOOLS.glob('*.ps1')))
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for path in sources:
            z.write(path, 'private_adapter/' + path.name)
        for rel in ['SKILL.md', 'scripts/extraction/_lib/system_nnn.py', 'references/extraction/engines/system-nnn.md', 'scripts/extraction/check_text.py', 'scripts/extraction/wrapup.py']:
            z.write(SKILL / rel, 'shared_skill/' + rel)
        z.writestr('archive_identity.json', json.dumps(dict(title=TITLE, accepted_on='2026-12-12', reading_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), scope='private strict System-NNN source reader, extractor, verifier and recycle-only closeout; adapt project paths and dialect', original_tools_retained=str(TOOLS)), ensure_ascii=False, indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for path in sources:
            assert hashlib.sha256(z.read('private_adapter/' + path.name)).hexdigest() == sha(path)
        members = len(z.namelist())
    values = {'accepted_work_retention.json': dict(files=copied, archive=str(archive), sha256=sha(archive), members=members), 'user_acceptance.json': dict(accepted=True, accepted_on='2026-12-12', cleanup_scope='temporary work only; TXT/report/maps/evidence/charset/tools protected', text_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), report_sha256=sha(ROOT / '解析报告' / f'{TITLE}_提取报告.md'))}
    for name, value in values.items():
        with (EV / name).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    print(json.dumps(dict(retained_work_files=len(copied), archive=str(archive), archive_sha256=sha(archive)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
