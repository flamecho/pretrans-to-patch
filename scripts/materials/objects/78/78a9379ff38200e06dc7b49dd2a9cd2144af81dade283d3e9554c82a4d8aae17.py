"""Reduce the actual dialogue rectangle by three full-width glyph advances."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import zipfile
from PIL import ImageFont
import UnityPy
import build_kannagi_repair as layout
from verify_kannagi_repair import messages
ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / _ptp_config.value('input_849c24b597')
VERSION = '0.3.1'
OLD_SHA = 'bd45d87e415e70cdaf09d1fb131f146302db29f757b331ede4e2fc984b2a678f'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build():
    source = WORK / '神凪ノ杜 五月雨綴り_简体中文修复候选_v0.3.0.zip'
    assert sha(source.read_bytes()) == OLD_SHA
    with zipfile.ZipFile(source) as archive:
        payload = {name: archive.read(name) for name in archive.namelist() if name.startswith(layout.PREFIX)}
        extras = {name: archive.read(name) for name in archive.namelist() if not name.startswith(layout.PREFIX)}
    name = layout.PREFIX + 'Data/data.unity3d'
    env = layout.framework(payload[name])
    originals = {(o.assets_file.name, o.path_id): o.get_raw_data() for o in env.objects}
    obj, = [o for o in env.objects if o.assets_file.name == 'level7' and o.path_id == 476]
    before = obj.read_typetree()
    old_width = 1920 + before['m_SizeDelta']['x']
    text, = [o for o in env.objects if o.assets_file.name == 'level7' and o.path_id == 739]
    original_font_settings = text.read_typetree()['m_FontData']
    assert original_font_settings['m_FontSize'] == 52
    assert original_font_settings['m_HorizontalOverflow'] == 0
    face = ImageFont.truetype(str(ROOT / 'resources/fonts/LXGWWenKai-Regular.ttf'), 52)
    fullwidth = face.getlength('中')
    assert fullwidth == face.getlength('字') == 52
    reduction = 3 * fullwidth
    changed = copy.deepcopy(before)
    changed['m_SizeDelta']['x'] -= reduction
    changed['m_AnchoredPosition']['x'] -= reduction / 2
    obj.save_typetree(changed)
    blob = next(iter(env.files.values())).save(packer='original')
    check = layout.framework(blob)
    changed_keys = []
    for other in check.objects:
        key = (other.assets_file.name, other.path_id)
        if other.get_raw_data() != originals[key]:
            changed_keys.append(key)
    assert changed_keys == [('level7', 476)], changed_keys
    actual = next((o.read_typetree() for o in check.objects if o.assets_file.name == 'level7' and o.path_id == 476))
    new_width = 1920 + actual['m_SizeDelta']['x']
    left = lambda tree: 960 + tree['m_AnchoredPosition']['x'] - (1920 + tree['m_SizeDelta']['x']) / 2
    assert abs(old_width - new_width - reduction) < 0.001
    assert abs(left(before) - left(actual)) < 0.001
    assert {k for k in before if before[k] != actual[k]} == {'m_SizeDelta', 'm_AnchoredPosition'}
    assert before['m_SizeDelta']['y'] == actual['m_SizeDelta']['y']
    assert before['m_AnchoredPosition']['y'] == actual['m_AnchoredPosition']['y']
    assert next((o.read_typetree()['m_FontData'] for o in check.objects if o.assets_file.name == 'level7' and o.path_id == 739)) == original_font_settings
    font = next((o.read_typetree() for o in check.objects if o.type.name == 'Font'))
    advance = layout.token_widths(font)
    closing = layout.CLOSING
    layout.CLOSING = closing - set('…—～')
    default, custom, stored = (Counter(), Counter(), Counter())
    scripts = UnityPy.load(payload[layout.PREFIX + 'Data/StreamingAssets/ab_switch/script'])
    for reader in scripts.objects:
        if reader.type.name != 'TextAsset':
            continue
        asset = reader.read()
        if asset.m_Name.startswith('test'):
            continue
        for command, rows in messages(asset.m_Script):
            assert len(rows) == 1
            paragraph = ''.join(rows)
            a = len(layout.wrap(paragraph, advance, new_width))
            b = len(layout.wrap(paragraph, lambda token: 260 if token == '<pf>' else advance(token), new_width))
            assert max(a, b) <= 3, (asset.m_Name, paragraph, a, b)
            default[a] += 1
            custom[b] += 1
            stored[len(rows)] += 1
    layout.CLOSING = closing
    assert sum(default.values()) == sum(custom.values()) == 36676
    proof = {'version': VERSION, 'base_version': '0.3.0', 'base_archive_sha256': OLD_SHA, 'component': 'level7/Text_Message; RectTransform 476, Text 739', 'old_width': old_width, 'new_width': new_width, 'reduced_fullwidth_characters': 3, 'fullwidth_advance': fullwidth, 'width_reduction': reduction, 'font_size': 52, 'unit': 'native Canvas reference units', 'left_edge_before': left(before), 'left_edge_after': left(actual), 'before_rect': before, 'after_rect': actual, 'default_name_row_histogram': dict(sorted(default.items())), 'five_character_name_row_histogram': dict(sorted(custom.items())), 'stored_line_histogram': dict(stored), 'extra_pages': 0, 'runtime_tested': False, 'modified_framework_objects': [['level7', 476]], 'all_other_framework_objects_identical': True, 'script_and_data_payloads_identical': True}
    report = json.loads(extras['校验报告.json'])
    report['version'] = report['patch_version'] = VERSION
    report['width_adjustment'] = proof
    report['layout'].update(maximum_width=new_width, body_size_delta_x=actual['m_SizeDelta']['x'], original_maximum_width=old_width, width_reduction=reduction, formula='1920 - 494.800018 - 3 × 52; preserve the original left edge')
    report['layout']['layout']['rows'] = sum((rows * count for rows, count in default.items()))
    extras['校验报告.json'] = json.dumps(report, ensure_ascii=False, indent=2).encode('utf-8')
    extras['原生行宽与分页证据.json'] = json.dumps(report['layout'], ensure_ascii=False, indent=2).encode('utf-8')
    extras['减三字宽度校验.json'] = json.dumps(proof, ensure_ascii=False, indent=2).encode('utf-8')
    extras['安装说明.txt'] = extras['安装说明.txt'].decode('utf-8').replace('v0.3.0', 'v0.3.1').replace(_ptp_config.value('original_text_8aa07561fd'), _ptp_config.value('replacement_text_139be978e2')).encode('utf-8')
    payload[name] = blob
    extras['SHA256SUMS.txt'] = ''.join((sha(data) + '  ' + name + '\n' for name, data in payload.items())).encode('ascii')
    target = WORK / '神凪ノ杜 五月雨綴り_简体中文修复候选_v0.3.1.zip'
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as archive:
        for name, data in {**payload, **extras}.items():
            archive.writestr(name, data)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert all((archive.read(name) == data for name, data in payload.items()))
    proof.update(archive=str(target), archive_sha256=sha(target.read_bytes()), archive_bytes=target.stat().st_size)
    (WORK / 'width_verification_v031.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: proof[k] for k in ('archive', 'archive_sha256', 'old_width', 'new_width', 'width_reduction', 'font_size', 'default_name_row_histogram', 'five_character_name_row_histogram', 'extra_pages')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    build()
