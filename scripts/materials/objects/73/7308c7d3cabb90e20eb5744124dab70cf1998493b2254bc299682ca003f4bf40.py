"""Correct togaki's native profile without changing frozen wording or pages."""
from __future__ import annotations
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_cef921c101 as _ptp_config
import json
import re
import struct
import time
from hyakki_intake import WORK, REPORT, save_json, save_jsonl, sha256, progress
import hyakki_layout as layout
from hyakki_native_cpu import NativeCPU
from hyakki_verify_layout_cpu import NativeGrid
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_V0, UC_MIPS_REG_PC, UC_MIPS_REG_RA
ROOT = WORK / 'build_v0_1_3'
OVERRIDES = _ptp_config.value('overrides_5b079c9fd8')

def native_profiles(image):
    cpu = NativeCPU(image)
    obj = cpu.alloc(256)
    children = cpu.alloc(12)
    names = cpu.alloc(8)
    for i in range(3):
        cpu.write_word(children + i * 4, cpu.alloc(128))
    for i in range(2):
        cpu.write_word(names + i * 4, cpu.alloc(128))
    cpu.write_word(obj + 68, children)
    cpu.write_word(obj + 72, names)
    cpu.write_word(obj + 236, 4294967295)

    def nop(uc, address, size, user):
        uc.reg_write(UC_MIPS_REG_V0, 0)
        uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    cpu.uc.hook_add(UC_HOOK_CODE, nop, begin=112968, end=112968)
    profiles = {}
    for index in range(7):
        name_at = struct.unpack_from('<I', image, 1378064 + index * 4)[0]
        name = image[name_at:image.index(0, name_at)].decode('ascii')
        cpu.call(290724, obj, index)
        grid = obj + 116
        profiles[name] = {'native_window_id': index, 'width': cpu.word(grid + 48), 'height': cpu.word(grid + 52), 'hanging': cpu.word(grid + 56)}
    assert profiles['togaki'] == {'native_window_id': 2, 'width': 328, 'height': 68, 'hanging': 28}
    return profiles

def main():
    image = (ROOT / 'translated_EBOOT.v0.1.3.elf').read_bytes()[192:]
    profiles = native_profiles(image)
    layout.REVIEWED_PUNCTUATION.update(json.loads((WORK / 'sources/layout_reviewed_punctuation.json').read_text('utf-8')))
    over = json.loads((WORK / 'sources/layout_context_overrides.json').read_text('utf-8'))
    over.update(OVERRIDES)
    terms = layout.protected_terms()
    source = REPORT / 'translation_layout_working.jsonl'
    rows = [json.loads(s) for s in source.read_text('utf-8').splitlines()]
    changed, targets = ([], [])
    for old in rows:
        if old.get('attrs', {}).get('window') != 'togaki':
            targets.append(old)
            continue
        shadow = {**old, 'attrs': {**old['attrs'], 'window': 'kyara'}}
        try:
            new = layout.wrap(shadow, terms, over)
        except AssertionError:
            assert old['identity'] not in OVERRIDES
            new = layout.wrap(shadow, terms, {})
        new['attrs'] = old['attrs']
        assert new['wrapped'].replace('\n', '') == old['wrapped'].replace('\n', '') == old['translation']
        assert new['fits_page']
        if new['wrapped'] != old['wrapped']:
            changed.append({'identity': old['identity'], 'member_id': old['member_id'], 'before': old['wrapped'], 'after': new['wrapped'], 'widths': new['line_widths'], 'manual_review': old['identity'] in OVERRIDES})
        assert not any(('phrase' in c['reason'] for c in new['breaks'])), old['identity']
        targets.append(new)
    save_jsonl(ROOT / 'translation_layout_v0.1.3.jsonl', targets)
    save_json(ROOT / 'layout_changes_v0.1.3.json', changed)
    save_json(ROOT / 'layout_manual_reviews_v0.1.3.json', OVERRIDES)
    engine = NativeGrid()
    proof = []
    last = time.monotonic()
    old_by_id = {r['identity']: r for r in rows}
    for row in targets:
        if row.get('attrs', {}).get('window') != 'togaki':
            continue
        engine.reset(328, 28)
        text = row['wrapped'].replace(layout.NAME, '忧' * 7)
        cursor, selector = (0, 1)
        for match in layout.TAG.finditer(text):
            if match.start() > cursor:
                engine.add(text[cursor:match.start()], selector)
            selector = 1 if match.group() == '[/f]' else {'100': 1, '150': 2, '200': 3}[match.group(1)]
            cursor = match.end()
        if cursor < len(text):
            engine.add(text[cursor:], selector)
        actual, height, overflow = engine.result()
        expected = [re.sub('\\[/?f[^\\]]*\\]', '', line) for line in text.split('\n')]
        assert actual == expected and (not overflow), (row['identity'], actual, expected, overflow)
        proof.append({'identity': row['identity'], 'rows': len(actual), 'native_height': height})
        if time.monotonic() - last > 120:
            progress(f'按原生togaki窗口复核{len(proof)}/8250页，7字动态姓名下字符、显式行界与溢出标志一致。')
            last = time.monotonic()
    screenshot = old_by_id['77:205:message']
    engine.reset(328, 28)
    engine.add(screenshot['wrapped'], 1)
    negative = engine.result()[0]
    assert negative != screenshot['wrapped'].split('\n')
    assert any((line.endswith('早') for line in negative)), negative
    fixed = next((r for r in targets if r['identity'] == '77:205:message'))
    output = {'status': 'PASS', 'version': '0.1.3', 'source_layout_sha256': sha256(source.read_bytes()), 'target_layout_sha256': sha256((ROOT / 'translation_layout_v0.1.3.jsonl').read_bytes()), 'native_profile_function': '0x46FA4; object/name setters stubbed; native grid fields captured', 'native_profiles': profiles, 'corrected_soft_break_pages': len(changed), 'checked_togaki_pages': len(proof), 'other_pages_byte_identical_in_export': True, 'all_flat_wording_macros_and_page_identities_preserved': True, 'screenshot_negative_old_runtime_lines': negative, 'screenshot_fixed_explicit_lines': fixed['wrapped'].split('\n'), 'native_grid_scope': 'Original 0x46634/0x45BD4/0x45E58; existing maximum native FNT metric callback; object setters stubbed.', 'pages': proof, 'runtime_tested': False}
    save_json(ROOT / 'layout_proof_v0.1.3.json', output)
    save_json(REPORT / 'layout_proof_v0.1.3.json', output)
    progress(f'togaki全部8250页原生网格复核通过，{len(changed)}页调整软换行；旧截图早餐断词负例复现，新分行保持完整词与全部冻结译文。')
    print(json.dumps({k: output[k] for k in ('status', 'corrected_soft_break_pages', 'checked_togaki_pages', 'screenshot_fixed_explicit_lines')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
