"""Merge frozen sideA translations and approved fonts into a versioned overlay."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import gc
import json
import shutil
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, sha
from build_story import apply_story, speaker_translations, read_rows
from native_ui.build_ui import apply_ui, write_metadata
from font_layout.component_fonts import apply_legacy_fonts, audit_default_tmp
import UnityPy
VERSION = '0.1.0'
TITLE = '01005CF02300A000'
STAGE = ROOT / 'build' / f'candidate_v{VERSION}'
PAYLOAD = STAGE / f'atmosphere/contents/{TITLE}/romfs/Data'
FILES = ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')

def main():
    if STAGE.exists():
        raise FileExistsError(STAGE)
    source = ROOT / 'romfs_v101/Data'
    fonts = ROOT / 'font_layout/candidate'
    font_report = json.loads((ROOT / 'font_layout/font_acceptance.json').read_text('utf8'))
    assert font_report['status'] == 'PASS'
    for name, key in (('resources.assets', 'resources_sha256'), ('resources.assets.resS', 'stream_sha256')):
        assert sha((fonts / name).read_bytes()) == font_report[key], name
    ui_hash = sha((ROOT / 'native_ui/ui_ledger.jsonl').read_bytes())
    rows = read_rows(ROOT / 'story_final.jsonl')
    assert len(rows) == 35268
    PAYLOAD.mkdir(parents=True)
    envs = {name: UnityPy.load(str((fonts if name == 'resources.assets' else source) / name)) for name in FILES}
    print('Applying interface translations', flush=True)
    ui_report = apply_ui(envs)
    assert sha((ROOT / 'native_ui/ui_ledger.jsonl').read_bytes()) == ui_hash, 'UI targets drifted'
    legacy = apply_legacy_fonts(envs)
    default = audit_default_tmp(UnityPy.load(str(source / 'resources.assets')))
    assert struct.unpack_from('<iq', envs['resources.assets'].file.objects[74].get_raw_data(), 80) == (0, 72)
    print('Applying story translations', len(rows), flush=True)
    story_report = apply_story(envs['sharedassets1.assets'], rows, speaker_translations())
    changes = collections.defaultdict(set)
    for file, pids in ui_report['modified_objects'].items():
        changes[file].update(pids)
    changes['resources.assets'].update(font_report['changed_objects'])
    changes['sharedassets1.assets'].update(story_report['changed_objects'])
    for edit in legacy:
        changes[edit['file']].add(edit['pid'])
    report = dict(version=VERSION, title_id=TITLE, game_version='1.0.1', runtime_tested=False, ui=ui_report, story=story_report, font_acceptance=font_report, legacy_fonts=legacy, tmp_default=default, files={}, changed_objects={name: sorted(pids) for name, pids in changes.items()})
    frozen = ['story_final.jsonl', 'story_final_status.json', 'story_intake/story_ledger.jsonl', 'story_intake/ledger_readback.json', 'native_ui/ui_ledger.jsonl', 'native_ui/native_evidence.json', 'native_ui/key_coverage.json', 'font_layout/font_build_report.json', 'font_layout/font_acceptance.json', 'font_layout/final_font_freeze.json', 'font_layout/geometry.json', 'font_layout/advances_30.json', 'font_layout/native_formula.json', 'source_inventory.json', 'translation_provenance.json', 'catalog_audit/evidence.json', 'surface_audit/evidence.json', 'semantic_review/evidence.json', 'semantic_review/overrides.jsonl', 'semantic_review/wording_overrides.jsonl', 'native_ui/language_consumer_evidence.json']
    report['input_sha256'] = {name: sha((ROOT / name).read_bytes()) for name in frozen}
    for name, env in envs.items():
        if not changes.get(name):
            continue
        raw = env.file.save()
        (PAYLOAD / name).write_bytes(raw)
        report['files']['Data/' + name] = dict(bytes=len(raw), sha256=sha(raw))
        print('Saved', name, len(raw), flush=True)
        del raw
        gc.collect()
    shutil.copyfile(fonts / 'resources.assets.resS', PAYLOAD / 'resources.assets.resS')
    path = PAYLOAD / 'resources.assets.resS'
    report['files']['Data/resources.assets.resS'] = dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
    path = PAYLOAD / 'Managed/Metadata/global-metadata.dat'
    report['metadata'] = write_metadata(path)
    report['files']['Data/Managed/Metadata/global-metadata.dat'] = dict(bytes=path.stat().st_size, sha256=sha(path.read_bytes()))
    (STAGE / 'candidate_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Candidate built', STAGE, flush=True)
if __name__ == '__main__':
    main()
