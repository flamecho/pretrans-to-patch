"""Archive accepted Fan Disc tools and prepare a narrowly scoped recycle plan."""
import _ptp_source_config_e4007157ff as _ptp_config
from pathlib import Path
import hashlib
import json
import shutil
import zipfile
ROOT = Path(_ptp_config.value('input_6d10093af2'))
TITLE = '[JP]薔薇ノ木ニ薔薇ノ花咲ク ファンディスク'
WORK = ROOT / _ptp_config.value('input_619d889510')
EV = ROOT / '解析报告/证据' / TITLE
TOOLS = ROOT / 'tools/baranoki_fandisc_20261211'
SKILL = Path(_ptp_config.value('input_298b28b223'))

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def main():
    manifest = json.loads((EV / 'artifact_manifest.json').read_text(encoding='utf8'))
    for item in manifest['files']:
        assert sha(Path(item['path'])) == item['sha256'], item['path']
    retained = EV / 'retained_work_evidence'
    compared = []
    for source in WORK.iterdir():
        if source.is_file():
            target = retained / source.name
            if not target.exists():
                shutil.copyfile(source, target)
            assert sha(source) == sha(target)
            compared.append(dict(source=str(source), retained=str(target), sha256=sha(target)))
    template = (ROOT / 'tools/baranoki_reprint_20261211/cleanup_accepted_work.ps1').read_text(encoding='utf8')
    template = template.replace('baranoki_reprint_20261211', 'baranoki_fandisc_20261211')
    template = template.replace('[JP]薔薇ノ木ニ薔薇ノ花咲ク 復刻版', TITLE)
    template = template.replace(_ptp_config.value('original_text_7e893bdee9'), _ptp_config.value('replacement_text_3ab62b06ca'))
    cleaner = TOOLS / 'cleanup_accepted_work.ps1'
    with cleaner.open('x', encoding='utf8', newline='\n') as f:
        f.write(template)
    archive = ROOT / 'tools/_archive/baranoki_fandisc_20261211_reusable_tools.zip'
    files = sorted(list(TOOLS.glob('*.py')) + list(TOOLS.glob('*.ps1')))
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, 'private_adapter/' + p.name)
        for rel in ['scripts/extraction/_lib/system_nnn.py', 'references/extraction/engines/system-nnn.md']:
            z.write(SKILL / rel, 'shared_skill/' + rel)
        z.writestr('archive_identity.json', json.dumps(dict(title=TITLE, accepted_on='2026-12-12', reading_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), scope='reader/verifier/report and recycle-only closeout sources; adapt private paths and dialect assumptions', original_tool_sources_retained=str(TOOLS)), ensure_ascii=False, indent=2))
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for p in files:
            assert hashlib.sha256(z.read('private_adapter/' + p.name)).hexdigest() == sha(p)
        members = len(z.infolist())
    values = {'accepted_work_retention.json': dict(files=compared, archive=str(archive), sha256=sha(archive), members=members), 'user_acceptance.json': dict(accepted=True, accepted_on='2026-12-12', cleanup_scope='temporary work only; preserve TXT/report/maps/evidence/charset/tools', text_sha256=sha(ROOT / '提取结果' / f'{TITLE}.txt'), report_sha256=sha(ROOT / '解析报告' / f'{TITLE}_提取报告.md'))}
    for name, value in values.items():
        with (EV / name).open('x', encoding='utf8', newline='\n') as f:
            json.dump(value, f, ensure_ascii=False, indent=2)
            f.write('\n')
    print(json.dumps(dict(retained_work_files=len(compared), archive=str(archive), archive_sha256=sha(archive)), ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
