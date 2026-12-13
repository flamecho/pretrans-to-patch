"""Assemble the scoped Alice PSP revision from frozen native resources."""
import _ptp_source_config_461353dc2a as _ptp_config
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import hashlib
import json
import re
import shutil
from revision_support import BASE, WORK, REPORT, progress, save
from rebuild_cpk import rebuild, CPK
from extract_and_match import MESSAGE, SELECT, attrs, decode
RELEASE = WORK / 'release_v0_2_0'
REPLACEMENTS = RELEASE / 'replacement_iso_files'
NAMEPLATES = WORK / 'speaker_nameplates_20261208'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def check_scenarios():
    ledger = [json.loads(line) for line in (WORK / 'text_audit/scenario_layout.jsonl').read_text('utf-8').splitlines()]
    frozen = {row['id']: row for row in map(json.loads, (WORK / 'text_audit/scenario_wording_frozen.jsonl').read_text('utf-8').splitlines())}
    by_member = defaultdict(list)
    for row in ledger:
        by_member[row['member']].append(row)
    counts = Counter()
    names = 0
    name_records = 0
    for member, rows in by_member.items():
        original = decode((BASE / 'native_extract' / member).read_bytes())
        revised = decode((WORK / 'translated_native' / member).read_bytes())
        original_messages, revised_messages = (list(MESSAGE.finditer(original)), list(MESSAGE.finditer(revised)))
        assert len(original_messages) == len(revised_messages)
        assert [m[1] for m in original_messages] == [m[1] for m in revised_messages]
        assert re.findall('^\\*[^\\r\\n]+', original, re.M) == re.findall('^\\*[^\\r\\n]+', revised, re.M)

        def skeleton(text):
            text = MESSAGE.sub(lambda m: '[message' + m[1] + ']BODY[/message]', text)

            def choice(match):
                return re.sub('\\b(word|text)\\s*=\\s*([\\"\\\'])(.*?)\\2', lambda a: a[1] + '=' + a[2] + 'CHOICE' + a[2], match[0])
            return SELECT.sub(choice, text)
        assert skeleton(original) == skeleton(revised), member
        bodies = iter(revised_messages)
        choices = iter((m for m in SELECT.finditer(revised) if any((k in attrs(m[1]) for k in ('word', 'text')))))
        for row in rows:
            source = frozen[row['id']]
            source_names = re.findall('\\[(?:firstname|familyname)\\]', source['source'])
            target_names = re.findall('\\[(?:firstname|familyname)\\]', row['rendered'])
            assert source_names == target_names, row['id']
            assert row['wording_sha256'] == source['target_styled_sha256']
            assert row['rendered'].replace('[br]', '').replace('\n', '') == source['target_styled']
            if row['kind'] == 'body':
                assert next(bodies)[2] == '\n' + row['rendered'] + '\n', row['id']
            else:
                a = attrs(next(choices)[1])
                assert a.get('word', a.get('text')) == row['rendered'], row['id']
                assert len(row['lines']) == 1 and row['lines'][0]['max_name_width'] <= 448
            counts[row['kind']] += 1
            names += len(target_names)
            name_records += bool(target_names)
        assert next(bodies, None) is None and next(choices, None) is None
    assert counts == {'body': 58584, 'choice': 469}
    assert name_records == 1400, name_records
    return {'scripts_with_text': len(by_member), 'records': dict(counts), 'dynamic_name_macros': names, 'records_containing_dynamic_names': name_records, 'entire_control_voice_branch_program_unchanged': True, 'ledger_and_frozen_wording_match': True, 'single_line_choices_within_448_px': True}

def main():
    assert not RELEASE.exists(), 'Preserve previous outputs; select a fresh release directory'
    image_manifest = json.loads((NAMEPLATES / 'manifest.json').read_text('utf-8'))
    assert image_manifest['image_count'] == image_manifest['label_count'] == 94
    assert image_manifest['scope_groups'] == {'nameplate': 94}
    font_manifest = json.loads((WORK / 'text_audit/full_font_manifest.json').read_text('utf-8'))
    for row in font_manifest['fonts']:
        assert sha(row['file']) == row['sha256']
        assert row['approved_samples_byte_identical'] and row['independent_readback_all_required']
        assert row['native_cache_headroom'] > 0 and (not row['missing_characters'])
    scenario_checks = check_scenarios()
    progress(_ptp_config.value('text_data_20d73ebb60'))
    RELEASE.mkdir()
    evidence = {'created_at': datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds'), 'version': '0.2.0', 'user_scope': image_manifest['user_scope'], 'scenario_checks': scenario_checks, 'archives': {}, 'runtime_tested': False}
    for archive in ('system.cpk', 'system_resident.cpk'):
        changes = {p.name: p for p in (BASE / 'translated_native' / archive).iterdir() if p.is_file()}
        changes.update({p.name: p for p in (WORK / 'prepared_native' / archive).iterdir() if p.is_file()})
        evidence['archives'][archive] = rebuild(BASE / 'native_extract' / archive, RELEASE / 'rebuilt_cpk' / archive, changes)
    message_path = BASE / 'translated_native/system.cpk/mcBasicTag.ks'
    message_evidence = json.loads((BASE / 'text_audit/message_consumer_patch.json').read_text('utf-8'))
    assert sha(message_path) == message_evidence['target_sha256']
    assert '[eval exp="kag.current.relinexpos = kag.scWidth - LAYOUT_MESSAGEWIN_PADR"]' in decode(message_path.read_bytes())
    evidence['message_consumer'] = message_evidence
    summary_path = WORK / 'text_audit/scenario_layout_summary.json'
    summary = json.loads(summary_path.read_text('utf-8'))
    summary.update(automatic_wrap_threshold_override_pending=False, automatic_wrap_threshold=460)
    save(summary_path, summary)
    name_changes = {}
    for row in image_manifest['images']:
        assert row['source'].startswith('subimage/name/')
        path = NAMEPLATES / 'gim' / row['source']
        assert sha(path) == row['revised_gim_sha256']
        name_changes[row['source'].removeprefix('subimage/')] = path
    assert len(name_changes) == 94
    evidence['archives']['subimage.cpk'] = rebuild(BASE / 'native_extract/subimage.cpk', RELEASE / 'rebuilt_cpk/subimage.cpk', name_changes)
    changes = {p.relative_to(WORK / 'translated_native').as_posix(): p for folder in ('scenario', 'font') for p in (WORK / 'translated_native' / folder).iterdir() if p.is_file()}
    changes.update({name: RELEASE / 'rebuilt_cpk' / name for name in ('system.cpk', 'system_resident.cpk')})
    changes['image/subimage.cpk'] = RELEASE / 'rebuilt_cpk/subimage.cpk'
    evidence['archives']['data.cpk'] = rebuild(BASE / 'iso_extract/PSP_GAME/USRDIR/data.cpk', REPLACEMENTS / 'PSP_GAME/USRDIR/data.cpk', changes)
    baseline_manifest = json.loads((BASE / 'patcher_v0_1_1/manifest.json').read_text('utf-8'))
    old_eboot = next((r for r in baseline_manifest['files'] if r['path'] == '/PSP_GAME/SYSDIR/EBOOT.BIN'))
    eboot = BASE / 'replacement_iso_files_v0_1_1/PSP_GAME/SYSDIR/EBOOT.BIN'
    assert sha(eboot) == old_eboot['target_sha256']
    eboot_target = REPLACEMENTS / 'PSP_GAME/SYSDIR/EBOOT.BIN'
    eboot_target.parent.mkdir(parents=True)
    shutil.copyfile(eboot, eboot_target)
    evidence['inherited_eboot_sha256'] = sha(eboot_target)
    evidence['font_manifest_sha256'] = sha(WORK / 'text_audit/full_font_manifest.json')
    evidence['nameplate_manifest_sha256'] = sha(NAMEPLATES / 'manifest.json')
    evidence['replacement_files'] = [{'path': p.relative_to(REPLACEMENTS).as_posix(), 'bytes': p.stat().st_size, 'sha256': sha(p)} for p in sorted(REPLACEMENTS.rglob('*')) if p.is_file()]
    save(RELEASE / 'native_build.json', evidence)
    progress(_ptp_config.value('text_data_c2583f1350'))
    print(json.dumps({'release': str(RELEASE), 'replacements': evidence['replacement_files']}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
