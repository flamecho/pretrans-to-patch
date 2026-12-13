"""Retain accepted reprint evidence and archive its reusable reader sources."""
import _ptp_source_config_965a25d33d as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_1728326bb0'))
TITLE = '[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版'
WORK = ROOT / _ptp_config.value('input_5e8faf8b8d')
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/baranoki_reprint_20261211'
SKILL = Path(_ptp_config.value('input_a394af8deb'))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    retained = EV / 'retained_work_evidence'
    copied = []
    for source in WORK.iterdir():
        if not source.is_file():
            continue
        target = retained / source.name
        if not target.exists():
            shutil.copyfile(source, target)
        assert sha(source) == sha(target)
        copied.append(dict(source=str(source), retained=str(target), sha256=sha(target)))
    template = (ROOT / 'tools/kamisama_rojiura_20261211/cleanup_accepted_work.ps1').read_text(encoding='utf8')
    template = template.replace('kamisama_rojiura_20261211', 'baranoki_reprint_20261211')
    template = template.replace('[JP]神様(仮) 路地裏繚乱編', TITLE)
    template = template.replace(_ptp_config.value('original_text_62c4348d77'), _ptp_config.value('replacement_text_1dff54f4bc'))
    archive = ROOT / 'tools/_archive/baranoki_reprint_20261211_reusable_tools.zip'
    template = template.replace('$protected = @()', f"$protectedRoots += '{archive}'\n$protected = @()")
    (TOOLS / 'cleanup_accepted_work.ps1').write_text(template, encoding='utf8')
    files = list(TOOLS.glob('*.py')) + list(TOOLS.glob('*.ps1'))
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for path in files:
            z.write(path, 'private_adapter/' + path.name)
        for rel in ['scripts/extraction/_lib/system_nnn.py', 'references/extraction/engines/system-nnn.md']:
            z.write(SKILL / rel, 'shared_skill/' + rel)
        z.writestr('archive_identity.json', json.dumps(dict(title=TITLE, reading_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), scope='reader/verifier sources only; adapt game-specific paths and native contracts', source_tools_preserved=str(TOOLS)), ensure_ascii=False, indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for path in files:
            assert hashlib.sha256(z.read('private_adapter/' + path.name)).hexdigest() == sha(path)
        count = len(z.infolist())
    values = {'work_evidence_retention.json': dict(files=copied, tool_archive=str(archive), tool_archive_sha256=sha(archive), members=count), 'user_acceptance.json': dict(accepted=True, cleanup_scope='temporary work only', text_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), report_sha256=sha(ROOT / '解析报告' / f'{TITLE}_提取报告.md'))}
    for filename, value in values.items():
        with (EV / filename).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    print(json.dumps(dict(retained_work_files=len(copied), archive=str(archive), archive_sha256=sha(archive)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
