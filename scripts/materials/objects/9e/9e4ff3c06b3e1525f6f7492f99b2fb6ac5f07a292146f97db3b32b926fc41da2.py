"""Write the bounded diagnosis; distinguish confirmed facts from hypotheses."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_fdbd0264e7 as _ptp_config
from pathlib import Path
from datetime import datetime, timedelta, timezone
import hashlib
import json
import shutil
W = Path(__file__).resolve().parent
R = Path(_ptp_config.value('input_8d73efbf00'))
BASE = Path(_ptp_config.value('input_2ed75214da'))

def read(p):
    return json.loads(Path(p).read_text('utf-8-sig'))

def save(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False, indent=2) + '\n', 'utf8')
now = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec='seconds')
with BASE.open('rb') as stream:
    baseline_sha = hashlib.file_digest(stream, 'sha256').hexdigest()
assert baseline_sha == '265ab3f6359b6e42c4b989d7e626ec70015165274be749428f1f91a5b0b7de5a'
native = read(W / 'native/native-readback-and-save-comparison.json')
assert len(native['save_methods']) == 2
assert all((not m['changed_word_offsets'] for m in native['save_methods']))
original = read(W / 'original-save-il.json')
patched = read(W / 'patched-save-il.json')
assert original['mvid'] == patched['mvid']
by = {t['type']: t for t in patched['types']}
assert len(original['types']) == len(patched['types']) == 66
assert all((t['fields'] == by[t['type']]['fields'] for t in original['types']))
for source in [W / 'save-il-diff.json', W / 'native/native-readback-and-save-comparison.json', W / 'original-save-il.json', W / 'patched-save-il.json', W / 'sony-save-il.json']:
    dest = R / 'evidence' / source.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
for source in W.glob('*.py'):
    dest = R / 'diagnostic-sources' / source.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, dest)
shutil.copy2(W / 'inspect_save.ps1', R / 'diagnostic-sources/inspect_save.ps1')
issue = read(R / 'issue.json')
issue.update(updated_at=now, status='STATIC_DIAGNOSIS_RECORDED_PLAYER_VERSION_AND_FAILURE_STAGE_NEEDED', inspected_baseline=str(BASE), inspected_baseline_sha256=baseline_sha, player_patch_version_confirmed=False, hardware_reproduced=False, runtime_tested=False, confirmed=dict(save_related_types_with_identical_field_schema=66, mvid_unchanged=True, native_AutoSave_and_MenuListSave_bytes_identical=True, fixed_save_slot_title_utf16_units=28, fixed_title_capacity_utf16_units=32, fixed_system_detail_utf16_units=36, fixed_detail_capacity_utf16_units=256, fixed_string_terminal_nuls_preserved=True, unchanged_save_plugins_absent_from_patch=True, current_font_raw_bytes=67108864, original_font_raw_bytes=8388608, original_font_storage='Alpha8 2048x4096, external resources.assets.resS', current_font_storage='RGBA32 4096x4096, inline image data', font_raw_increase_bytes=58720256, old_package_explicitly_targets_Vita3K_not_verified_hardware=True), hypotheses=[dict(name='Hardware allocation pressure around system save dialog/thumbnail', status='plausible_not_proven'), dict(name='Hardware deployment/module pairing/source revision/plugin or save-mount behavior', status='not_excluded_player_environment_unknown')], not_established=['C2-2000-2 does not yet map to a verified raw SCE error in this investigation', 'No proof of memory exhaustion or corrupted saves', 'No proof of retail authentication/rePatch compatibility'], next_required_information=["Player's exact patch filename/version and install path/method", 'Whether error occurs opening save list or after slot confirmation; system save versus manual save', 'Whether the original game saves on the same setup; retain existing saves'])
save(R / 'issue.json', issue)
text = f"# TOKYO ヤマノテ BOYS MAIN DISC：PSV实机存档错误初步排查\n\n记录时间：{now}{_ptp_config.value('text_data_a1d6753b70')}{BASE}`\n\nSHA256：`{baseline_sha}{_ptp_config.value('text_data_481c1f007b')}{W}{_ptp_config.value('text_data_003b1127d6')}"
(R / '初步排查报告.md').write_text(text, 'utf8')
sidecar = BASE.parent / 'TOKYO_YAMANOTE_BOYS_MAIN_PSV_实机存档C2-2000-2_排查记录_20261207.md'
sidecar.write_text(text, 'utf8')
for p in [R / '进度.md', Path(_ptp_config.value('input_0c42fbe8a4'))]:
    with p.open('a', encoding='utf8') as stream:
        stream.write(f"\n- {now}{_ptp_config.value('text_data_023ab150e4')}")
print(json.dumps(dict(report=str(R / '初步排查报告.md'), sidecar=str(sidecar), status=issue['status'], root_cause_confirmed=False), ensure_ascii=False, indent=2))
