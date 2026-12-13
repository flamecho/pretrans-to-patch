"""Stage v0.1.5 by changing one font member in the exact v0.1.4 ZIP."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_9da5457026 as _ptp_config
import copy
import json
import zipfile
from pathlib import Path
from horizontal_weight_contract import check_font
from native_bea_stream_guard import stream_contracts
from patch_codecs import bea_replace, members, unpack
from project_io import REPORT, WORK, progress, save_json, sha
ROOT = WORK / 'analysis/fontweight_v015'
STAGE = WORK / 'build/fontweight_v015/stage'

def main():
    baseline = json.loads((WORK / 'analysis/nameentry_v014/release_final.json').read_text(encoding='utf-8'))
    assert baseline['version'] == '0.1.4' and sha(Path(baseline['path']).read_bytes()) == baseline['sha256']
    audit = copy.deepcopy(json.loads((WORK / 'analysis/nameentry_v014/build_audit.json').read_text(encoding='utf-8')))
    font_audit = json.loads((ROOT / 'font_audit.json').read_text(encoding='utf-8'))
    assert font_audit['passed']
    font = Path(font_audit['font_file']).read_bytes()
    spec = {'revision': 'v3_horizontal_weight_B', 'approved_option': 'B', 'font_sha256': font_audit['sha256'], 'baseline_font_sha256': font_audit['baseline_font_sha256'], 'approval_sha256': sha((ROOT / 'approval.json').read_bytes()), 'approved_sample_count': font_audit['approved_sample_count'], 'nominal_horizontal_stroke_gain_px': 1.25, 'vertical_radius_samples': 5, 'supersample': 8, 'raster_em': 50, 'baseline': 47, 'outline_radius': 1.5, 'outline_level': 128, 'global_final_alpha_cutoff': 4}
    contract = check_font(font, spec)
    assert not STAGE.exists()
    changed, unchanged = ([], 0)
    with zipfile.ZipFile(baseline['path']) as archive:
        assert archive.testzip() is None
        for row in audit['resources']:
            data = archive.read(row['path'])
            assert sha(data) == row['sha256']
            target = data
            if row['path'].endswith('/font.nxonnx32.jaJP.bea'):
                before = {m[0]: m for m in members(data)}
                assert sha(unpack(data, before['font/main.bffnt'])) == spec['baseline_font_sha256']
                target = bea_replace(data, {'font/main.bffnt': font})
                after = {m[0]: m for m in members(target)}
                assert before.keys() == after.keys()
                retained = 0
                for name, a in before.items():
                    if name == 'font/main.bffnt':
                        assert unpack(target, after[name]) == font
                        continue
                    b = after[name]
                    assert unpack(data, a) == unpack(target, b)
                    assert data[a[3]:a[3] + a[1]] == target[b[3]:b[3] + b[1]]
                    retained += 1
                changed.append({'path': row['path'], 'member': 'font/main.bffnt', 'before_sha256': sha(data), 'after_sha256': sha(target), 'before_bytes': len(data), 'after_bytes': len(target), 'font_sha256': sha(font), 'other_archive_members_encoded_and_decoded_equal': retained})
            else:
                unchanged += 1
            assert not stream_contracts(target)['issues']
            path = STAGE / row['path']
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open('xb') as handle:
                handle.write(target)
            row.update(sha256=sha(target), bytes=len(target))
    assert len(changed) == 1 and unchanged == 31
    scope = {'version': '0.1.5', 'baseline_version': '0.1.4', 'baseline_path': baseline['path'], 'baseline_sha256': baseline['sha256'], 'changed_resources': changed, 'unchanged_resources': 31, 'only_font_texture_changed': True, 'all_font_metadata_metrics_and_mappings_equal': True, 'approved_B_sample_count_equal': font_audit['approved_sample_count'], 'all_script_lua_ui_voice_wrap_and_nameentry_resources_equal_to_v014': True, 'font_revision': spec, 'runtime_tested': False}
    audit.update(version='0.1.5', font_revision=spec, font_only_revision=scope)
    save_json(ROOT / 'build_audit.json', audit)
    save_json(ROOT / 'exact_scope.json', scope)
    save_json(ROOT / 'font_contract.json', contract)
    save_json(REPORT / '横画加粗_v0.1.5范围.json', scope)
    progress(_ptp_config.value('text_data_d7ac076f86'))
    print(json.dumps(scope, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
