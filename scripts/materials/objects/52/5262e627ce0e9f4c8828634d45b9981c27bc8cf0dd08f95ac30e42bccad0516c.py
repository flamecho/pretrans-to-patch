"""Use the physical native message width without shifting the window or text."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
import hashlib
import json
import re
from build_ui_resources import encode_like
from extract_and_match import decode
WORK = Path(__file__).resolve().parent

def main():
    path = WORK / 'native_extract/system_resources/system/mcBasicTag.ks'
    raw = path.read_bytes()
    source = decode(raw)
    before = '[current layer="&\'message\' + MESSAGELAYER_MESSAGE"]'
    addition = '[eval exp="kag.current.relinexpos = kag.scWidth - LAYOUT_MESSAGEWIN_PADR"]'
    assert source.count(before) == 1
    position = source.index(before)
    assert source.rfind('[macro name="message"]', 0, position) >= 0
    assert source.find('[endmacro]', position) > position
    revised = source.replace(before, before + '\n' + addition, 1)
    assert revised.replace('\n' + addition, '', 1) == source
    assert re.findall('\\[(?:/?message|pb|r|l|br|waitclick)\\b[^\\]]*\\]', source) == re.findall('\\[(?:/?message|pb|r|l|br|waitclick)\\b[^\\]]*\\]', revised)
    target = WORK / 'translated_native/system.cpk/mcBasicTag.ks'
    target.write_bytes(encode_like(raw, revised))
    evidence = {'source_sha256': hashlib.sha256(raw).hexdigest(), 'target_sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'property_native_setter_pc': '0x225A40', 'native_field': 'MessageLayerHelper+0x30E', 'native_reset_paths': ['0xBBD64', '0xBBE24'], 'native_character_consumer': '0xBCA3C', 'threshold_before': 426, 'threshold_after': 460, 'native_left': 105, 'physical_width': 355, 'insertion': addition, 'scope': 'ordinary message macro, after position/clear and current-layer selection', 'font_scale_and_explicit_reline_do_not_reset_threshold': True, 'all_existing_controls_and_page_boundaries_preserved': True, 'runtime_tested': False}
    (WORK / 'text_audit/message_consumer_patch.json').write_text(json.dumps(evidence, ensure_ascii=False, indent=2), encoding='utf-8')
    summary = WORK / 'text_audit/scenario_layout_summary.json'
    if summary.exists():
        value = json.loads(summary.read_text(encoding='utf-8'))
        value['automatic_wrap_threshold_override_pending'] = False
        value['automatic_wrap_threshold'] = 460
        summary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    print(evidence)
if __name__ == '__main__':
    main()
