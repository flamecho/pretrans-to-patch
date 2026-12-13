"""Classify this title's supplementary serialized strings using exact selectors."""
import collections
import hashlib
import json
import struct
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from source_inventory import ROOT, sha
import UnityPy

def main():
    rows = json.loads((ROOT / 'native_ui/loaded_component_inventory.json').read_text('utf8'))
    widgets = json.loads((ROOT / 'native_ui/static_widget_candidates.json').read_text('utf8'))
    baseline = {(r['file'], r['pid'], r['text_offset_candidate']) for r in widgets}
    custom = json.loads((ROOT / 'native_ui/custom_display_candidates.json').read_text('utf8'))
    extras = {(r['file'], r['pid'], r['offset']) for r in custom}
    hints = json.loads((HERE / 'generic_class_hints.json').read_text('utf8'))
    envs = {}
    output = []
    unknown = []
    for row in rows:
        cls = row['cls']
        if cls in ('AdvImportBook', 'AdvChapterData'):
            continue
        for item in row['strings']:
            offset, text = (item['offset'], item['value'])
            if not text:
                continue
            key = (row['file'], row['pid'], offset)
            record = dict(file=row['file'], pid=row['pid'], offset=offset, cls=cls, object=row['object'], source=text)
            if key in baseline:
                category = 'visible_widget_field'
                reason = 'Exact TMP m_text +88 or legacy Text.m_Text +144, covered by UI ledger.'
            elif key in extras:
                category = 'custom_display_or_numeric_format'
                reason = 'Exact class-specific formatted display field, covered by UI candidates.'
            elif cls in hints['KEY_CLASSES']:
                category = 'localization_lookup_key'
                reason = 'Actual labels are LanguageManager table values; preserve key identifiers.'
            elif cls in hints['CONTROL_CLASSES']:
                category = 'control_event_or_animation_identifier'
                reason = 'Non-label control transitions, input routes or UnityEvent class/method names.'
            elif cls in hints['RESOURCE_CLASSES']:
                category = 'internal_resource_or_language_identifier'
                reason = 'Resource/font/voice/scenario/save paths or locale IDs; not literal labels.'
            elif cls == 'TMP_StyleSheet':
                category = 'rich_style_name_or_definition'
                reason = 'TextMeshPro style lookup/markup definitions; no literal user label.'
            elif cls == 'AdvBacklogManager' and row['file'] == 'level1' and (row['pid'] == 1303):
                assert (offset, text) in ((64, 'MyBacklogManager, Assembly-CSharp'), (104, 'SendCaptureOnAddLog'), (144, 'UnityEngine.Object, UnityEngine'))
                category = 'unity_event_target_and_method'
                reason = 'AdvBacklogManager onAddPage UnityEvent persistent target type, method and object argument type; verified metadata fields.'
            elif cls == 'UguiListViewWithPool' and key == ('level1', 1428, 44):
                env = envs.setdefault(row['file'], UnityPy.load(str(ROOT / 'romfs_v101/Data' / row['file'])))
                raw = env.file.objects[row['pid']].get_raw_data()
                assert struct.unpack_from('<II', raw, 44) == (1, 40) and text == '('
                category = 'binary_false_positive'
                reason = 'Numeric/bool pool layout has consecutive u32 1 and40(0x28), not a serialized string; metadata declares no string field.'
            elif cls == 'Text' and offset in (88, 108):
                env = envs.setdefault(row['file'], UnityPy.load(str(ROOT / 'romfs_v101/Data' / row['file'])))
                raw = env.file.objects[row['pid']].get_raw_data()
                if offset == 88:
                    assert struct.unpack_from('<iq', raw, 88)[1] == 10102 and text == "v'"
                    reason = 'UGUI Text font PPtr external file ID2 followed by builtin Font PID10102; the low bytes resemble UTF8.'
                else:
                    assert struct.unpack_from('<II', raw, 108) == (1, 10) and text == '\n'
                    reason = 'UGUI FontData best-fit flag1 and minimum size10 form a false newline string; m_Text is at144.'
                category = 'binary_false_positive'
            elif cls in ('Text', 'TextMeshProUGUI'):
                category = 'text_component_nontext_candidate'
                reason = 'Actual text field already classified by exact layout; investigate remaining bytes.'
            else:
                category = 'unclassified'
                reason = 'Requires source bytes and native or schema consumer check.'
            record.update(category=category, evidence=reason)
            output.append(record)
            if category in ('unclassified', 'text_component_nontext_candidate'):
                unknown.append(record)
    for name, data in (('string_classification', output), ('uncertain', unknown)):
        (HERE / (name + '.jsonl')).write_text(''.join((json.dumps(x, ensure_ascii=False) + '\n' for x in data)), encoding='utf8')
    report = dict(status='supplemental_pending_resolution' if unknown else 'PASS_static_surface_blindspot_audit', source_instances=len(rows), source_classes=len({r['cls'] for r in rows}), nonstory_aligned_strings_classified=len(output), classifications=dict(collections.Counter((x['category'] for x in output))), uncertain=len(unknown), runtime_tested=False, source_inventory_sha256=sha((ROOT / 'source_inventory.json').read_bytes()))
    (HERE / 'evidence.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(report, ensure_ascii=False))
    for r in unknown:
        print(json.dumps(r, ensure_ascii=False))
if __name__ == '__main__':
    main()
