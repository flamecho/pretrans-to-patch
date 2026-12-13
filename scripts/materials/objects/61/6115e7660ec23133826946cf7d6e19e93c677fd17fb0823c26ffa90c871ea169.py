"""Merge the reviewed font, scenario and UI into one versioned native overlay."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import gc
import hashlib
import json
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT
from build_story import apply_story, read_rows, speaker_translations
from native_ui.build_ui import apply_ui, write_metadata
from font_layout.component_fonts import apply_legacy_fonts, audit_default_tmp
import UnityPy
VERSION = '0.1.5'
TITLE = '0100BB80260C2000'
STAGE = ROOT / 'build' / f'candidate_v{VERSION}'
PAYLOAD = STAGE / f'atmosphere/contents/{TITLE}/romfs/Data'
FILES = ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def main():
    if STAGE.exists():
        raise FileExistsError(f'New candidate directory required: {STAGE}')
    PAYLOAD.mkdir(parents=True)
    source = ROOT / 'romfs_v102/Data'
    font = ROOT / 'font_layout/candidate'
    font_report = json.loads((ROOT / 'font_layout/font_acceptance.json').read_text('utf8'))
    assert font_report['status'] == 'PASS'
    assert sha((font / 'resources.assets').read_bytes()) == font_report['resources_sha256']
    assert sha((font / 'resources.assets.resS').read_bytes()) == font_report['stream_sha256']
    ui_status = json.loads((ROOT / 'native_ui/status.json').read_text('utf8'))
    assert not ui_status['pending']
    assert sha((ROOT / 'native_ui/ui_ledger.jsonl').read_bytes()) == ui_status['ledger']['sha256']
    envs = {n: UnityPy.load(str((font if n == 'resources.assets' else source) / n)) for n in FILES}
    print('Applying interface translations', flush=True)
    ui_report = apply_ui(envs)
    assert sha((ROOT / 'native_ui/ui_ledger.jsonl').read_bytes()) == ui_status['ledger']['sha256']
    assert ui_report['entries'] == ui_status['ledger']['entries']
    legacy_fonts = apply_legacy_fonts(envs)
    tmp_default = audit_default_tmp(UnityPy.load(str(source / 'resources.assets')))
    import struct
    assert struct.unpack_from('<iq', envs['resources.assets'].file.objects[77].get_raw_data(), 100) == (0, 75)
    speakers = speaker_translations()
    rows = read_rows(ROOT / 'story_final.jsonl')
    print('Applying story translations', len(rows), flush=True)
    story_report = apply_story(envs['sharedassets1.assets'], rows, speakers)
    changed = collections.defaultdict(set)
    for name, pids in ui_report['modified_objects'].items():
        changed[name].update(pids)
    changed['sharedassets1.assets'].update(story_report['changed_objects'])
    changed['resources.assets'].update(font_report['changed_objects'])
    for edit in legacy_fonts:
        changed[edit['file']].add(edit['pid'])
    report = dict(version=VERSION, title_id=TITLE, game_version='1.0.2', runtime_tested=False, ui=ui_report, story=story_report, font_acceptance=font_report, files={}, changed_objects={n: sorted(v) for n, v in changed.items()})
    report['legacy_fonts'] = legacy_fonts
    report['tmp_default'] = tmp_default
    report['input_sha256'] = {str(p.relative_to(ROOT)): sha(p.read_bytes()) for p in (ROOT / 'story_final.jsonl', ROOT / 'native_ui/ui_ledger.jsonl', ROOT / 'font_layout/font_build_report.json', ROOT / 'font_layout/font_acceptance.json', ROOT / 'source_inventory.json', ROOT / 'semantic_review/evidence.json', ROOT / 'catalog_audit/evidence.json', ROOT / 'surface_audit/evidence.json', ROOT / 'native_ui/key_coverage.json', ROOT / 'native_ui/native_evidence.json', ROOT / 'native_ui/status.json', ROOT / 'font_layout/derived_name_acceptance.json')}
    for name, env in envs.items():
        if not changed.get(name):
            continue
        raw = env.file.save()
        (PAYLOAD / name).write_bytes(raw)
        report['files']['Data/' + name] = dict(bytes=len(raw), sha256=sha(raw))
        print('Saved', name, len(raw), flush=True)
        del raw
        gc.collect()
    shutil.copyfile(font / 'resources.assets.resS', PAYLOAD / 'resources.assets.resS')
    s = PAYLOAD / 'resources.assets.resS'
    report['files']['Data/resources.assets.resS'] = dict(bytes=s.stat().st_size, sha256=sha(s.read_bytes()))
    report['metadata'] = write_metadata(PAYLOAD / 'Managed/Metadata/global-metadata.dat')
    s = PAYLOAD / 'Managed/Metadata/global-metadata.dat'
    report['files']['Data/Managed/Metadata/global-metadata.dat'] = dict(bytes=s.stat().st_size, sha256=sha(s.read_bytes()))
    (STAGE / 'candidate_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Candidate built', STAGE, flush=True)
if __name__ == '__main__':
    main()
