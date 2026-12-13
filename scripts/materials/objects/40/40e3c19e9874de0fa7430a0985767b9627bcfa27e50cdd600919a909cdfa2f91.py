from __future__ import annotations
import _ptp_source_config_feb6c5f64b as _ptp_config
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import tempfile
import types
import zipfile
ROOT = pathlib.Path(_ptp_config.value('input_0beefa1447'))
LAYOUT = ROOT / 'layout_v102'
OUTPUT = pathlib.Path(_ptp_config.value('input_1184f2761e')) / '做好的汉化补丁' / 'NS'
RELEASE = OUTPUT / '[NS-JP]Sullyland Nursery Rhyme_v1.0.3_简体中文软换行修订_霞鹜文楷_20261204.zip'
PREVIOUS = OUTPUT / '[NS-JP]Sullyland Nursery Rhyme_v1.0.2_简体中文软换行修订_霞鹜文楷_20261204.zip'
SOURCE_ZIP = OUTPUT / '[NS-JP]Sullyland Nursery Rhyme_v1.0.1_简体中文补丁_霞鹜文楷_20261204.zip'

def check_plan(plan: dict) -> int:
    tag_re = re.compile('#[A-Za-z][A-Za-z0-9_]*\\[[^\\]]*\\]')
    name_re = re.compile('#Name\\[\\d+\\]')
    close = set('」』）)]}》〉】〕〗〙〛”’。！？!?，、,;；：:…⋯—―–-.')
    openers = set('「『（([{《〈【〔〖〘〚“‘')
    bad = 0
    for row in plan['plans']:
        original, wrapped = (row['original'], row['wrapped'])
        if wrapped.replace('#n', '') != original:
            raise AssertionError(('flatten mismatch', row['file'], row['offset']))
        if not row['changed']:
            continue
        body = wrapped[len('#W25[]'):-len('#WEnd[]')]
        lines = body.split('#n')
        if not 1 < len(lines) <= 3:
            raise AssertionError(('line count', row['file'], row['offset'], len(lines)))
        visible_lines = []
        widths = []
        for line in lines:

            def replace_tag(match: re.Match[str]) -> str:
                return 'X' * 10 if name_re.fullmatch(match.group()) else ''
            visible = tag_re.sub(replace_tag, line)
            visible_lines.append(visible)
            widths.append(sum((not char.isspace() for char in visible)))
        if widths != row['line_widths']:
            raise AssertionError(('width mismatch', row['file'], row['offset'], widths, row['line_widths']))
        if max(widths) > 25:
            raise AssertionError(('line too wide', row['file'], row['offset'], widths))
        if any((not line or line[-1] in openers for line in visible_lines)) or any((line[0] in close for line in visible_lines[1:])):
            raise AssertionError(('punctuation edge', row['file'], row['offset'], [line.encode('unicode_escape').decode() for line in visible_lines]))
        bad += 1
    return bad

def main() -> None:
    plan = json.loads((LAYOUT / 'wrap_plan.json').read_text(encoding='utf-8'))
    changed = check_plan(plan)
    with zipfile.ZipFile(RELEASE) as archive:
        if archive.testzip() is not None:
            raise AssertionError('ZIP CRC failure')
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise AssertionError('duplicate ZIP entries')
        audit = json.loads(archive.read('SOFT_WRAP_AUDIT.json'))
        if audit['revision'] != 'v1.0.3':
            raise AssertionError(('wrong audit revision', audit['revision']))
        planner = audit['planner']
        if planner['line_length_balance_objective'] is not False:
            raise AssertionError('line balance objective is still enabled')
        if not planner['punctuation_only_layout_exhausted_before_phrase_boundaries']:
            raise AssertionError('phrase fallback policy missing')
        if planner['changed_entries'] != plan['changed_count'] or changed != plan['changed_count']:
            raise AssertionError('changed-entry count mismatch')
        if planner['cut_kind_counts'] != plan['cut_kind_counts']:
            raise AssertionError('cut counts mismatch')
        manifest_lines = archive.read('SHA256SUMS.txt').decode('utf-8').splitlines()
        manifest = {line[66:]: line[:64] for line in manifest_lines if line}
        payloads = [name for name in names if name.startswith('atmosphere/') and (not name.endswith('/'))]
        if set(manifest) != set(payloads):
            raise AssertionError('manifest coverage mismatch')
        for name in payloads:
            if hashlib.sha256(archive.read(name)).hexdigest() != manifest[name]:
                raise AssertionError(('manifest hash mismatch', name))
        story_bytes = archive.read('atmosphere/contents/01005E5023A0A000/romfs/CONTENTS/STORY.cpk')
        if hashlib.sha256(story_bytes).hexdigest() != audit['cpk']['output_sha256']:
            raise AssertionError('story CPK hash mismatch')
        if 'v1.0.3' not in archive.read('README_简体中文.txt').decode('utf-8'):
            raise AssertionError('README revision mismatch')
    font_stub = types.ModuleType('bws_ffu_font')

    def unused(*_args, **_kwargs):
        raise RuntimeError('Font functions are not used by CPK verification.')
    font_stub.read_uf = unused
    font_stub.utf8key = unused
    sys.modules['bws_ffu_font'] = font_stub
    sys.path.insert(0, _ptp_config.value('input_cfc4c910ea'))
    import cpk_stream_repack
    builder_spec = importlib.util.spec_from_file_location('sully_builder_v103', LAYOUT / 'build_sullyland_v103.py')
    builder = importlib.util.module_from_spec(builder_spec)
    builder_spec.loader.exec_module(builder)
    changed_files = {row['file'] for row in plan['plans'] if row['changed']}
    replacements = {'SCRIPT/' + name: builder.OUTPUT_STORY / 'SCRIPT' / name for name in changed_files}
    with tempfile.TemporaryDirectory(prefix='sully_v103_verify_') as temp:
        packaged_cpk = pathlib.Path(temp) / 'STORY.cpk'
        packaged_cpk.write_bytes(story_bytes)
        cpk_report = cpk_stream_repack.verify(builder.SOURCE_CPK, packaged_cpk, replacements)
    verifier_spec = importlib.util.spec_from_file_location('verify_switch_patch_zip', pathlib.Path(_ptp_config.value('input_6b6146fa12')))
    zip_verifier = importlib.util.module_from_spec(verifier_spec)
    verifier_spec.loader.exec_module(zip_verifier)
    zip_report = zip_verifier.verify(RELEASE, 'SHA256SUMS.txt', ['atmosphere/'])
    if not PREVIOUS.is_file() or not SOURCE_ZIP.is_file():
        raise AssertionError('previous release or v1.0.1 baseline is missing')
    print(json.dumps({'release': str(RELEASE), 'release_bytes': RELEASE.stat().st_size, 'release_sha256': hashlib.sha256(RELEASE.read_bytes()).hexdigest(), 'previous_v1_0_2_retained': PREVIOUS.is_file(), 'v1_0_1_baseline_retained': SOURCE_ZIP.is_file(), 'zip_verification': zip_report, 'cpk_readback_verification': cpk_report, 'planned_text_objects': len(plan['plans']), 'changed_text_objects': plan['changed_count'], 'cut_counts': plan['cut_kind_counts'], 'exceptions': len(plan['exceptions']), 'line_balance_objective': planner['line_length_balance_objective'], 'punctuation_only_searched_before_phrase': planner['punctuation_only_layout_exhausted_before_phrase_boundaries'], 'runtime_tested': audit['runtime_tested']}, ensure_ascii=True, indent=2))
if __name__ == '__main__':
    main()
