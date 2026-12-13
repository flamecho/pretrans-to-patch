"""Archive accepted Gakuen reader sources and prepare temporary-only recycling."""
import _ptp_source_config_b80aba848b as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_d7941140d6'))
TITLE = '[JP]神様(仮) 学園騒乱編'
EV = ROOT / '解析报告/证据' / TITLE
WORK = ROOT / _ptp_config.value('input_3c0e5bc118')
TOOLS = ROOT / 'tools/kamisama_gakuen_20261211'
SKILL = Path(_ptp_config.value('input_7c2f5e9d1b'))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    retained = EV / 'retained_work_evidence'
    kept = []
    for path in WORK.iterdir():
        if path.is_file():
            target = retained / path.name
            if not target.exists():
                shutil.copyfile(path, target)
            assert sha(path) == sha(target)
            kept.append(dict(source=str(path), retained=str(target), sha256=sha(target)))
    archive = ROOT / 'tools/_archive/kamisama_gakuen_20261211_reusable_tools.zip'
    original = (ROOT / 'tools/kamisama_rojiura_20261211/cleanup_accepted_work.ps1').read_text(encoding='utf8')
    adapted = original.replace('kamisama_rojiura_20261211', 'kamisama_gakuen_20261211').replace(_ptp_config.value('original_text_174095a57c'), _ptp_config.value('replacement_text_dd0a941073'))
    adapted = adapted.replace('$protected = @()', f"$protectedRoots += '{archive}'\n$protected = @()")
    (TOOLS / 'cleanup_accepted_work.ps1').write_text(adapted, encoding='utf8')
    files = list(TOOLS.glob('*.py')) + list(TOOLS.glob('*.ps1'))
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, 'private_adapter/' + path.name)
        for rel in ['scripts/extraction/_lib/taskforce_text.py', 'scripts/extraction/test_taskforce_text.py', 'references/extraction/engines/taskforce2.md']:
            z.write(SKILL / rel, 'shared_skill/' + rel)
        z.writestr('archive_identity.json', json.dumps(dict(title=TITLE, reading_sha256='28fa4895337e06a8e76dfca384ee21b948a10b5d08bda983f2e8426ed97bf996', scope='private reader and verifier sources; game paths require adaptation; no game payloads', original_tools_preserved=str(TOOLS)), ensure_ascii=False, indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for path in files:
            assert hashlib.sha256(z.read('private_adapter/' + path.name)).hexdigest() == sha(path)
        member_count = len(z.infolist())
    values = {'work_evidence_retention.json': dict(files=kept, tool_archive=str(archive), tool_archive_sha256=sha(archive), archive_member_count=member_count, source_tools_preserved=True), 'user_acceptance.json': dict(accepted=True, cleanup_scope='temporary work only', text_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), report_sha256=sha(ROOT / '解析报告' / f'{TITLE}_提取报告.md'))}
    for name, value in values.items():
        with (EV / name).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    print(json.dumps(dict(retained_work_files=len(kept), tool_archive=str(archive), archive_sha256=sha(archive)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
