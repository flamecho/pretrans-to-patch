"""Compare the packaged spacing revision with the old native renderer."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import json
import argparse
from pathlib import Path
import struct
import zipfile
from build_ghp_spacing import BASE, EXEFS_PREFIX, OUT
from build_ghp_repair import MARKER, PREFIX, sha
from ghp_native_renderer import Renderer
import verify_ghp_repair as verifier
from build_ghp_native_wrap import CLOSE, OPEN
from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X19, UC_ARM64_REG_X20, UC_ARM64_REG_X21, UC_ARM64_REG_X22, UC_ARM64_REG_X29, UC_ARM64_REG_SP, UC_ARM64_REG_PC, UC_ARM64_REG_LR, UC_ARM64_REG_S0, UC_ARM64_REG_S1

def main():
    global OUT, EXEFS_PREFIX
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', type=Path, default=OUT)
    parser.add_argument('--exefs-prefix', default=EXEFS_PREFIX)
    args = parser.parse_args()
    OUT, EXEFS_PREFIX = (args.directory.resolve(), args.exefs_prefix)
    summary = json.loads((OUT / 'build_summary.json').read_text('utf-8'))
    old_summary = json.loads((BASE / 'build_summary.json').read_text('utf-8'))
    verifier.EXEFS_PREFIX = EXEFS_PREFIX
    font_blobs = {name: (BASE / 'fonts' / (name + '.ffu')).read_bytes() for name in ('advfont', 'sysfont')}
    with zipfile.ZipFile(summary['archive']) as package:
        path = EXEFS_PREFIX + summary['native']['build_id'] + '.ips'
        image, _ = verifier.ips_image(package.read(path), path, summary['native'])
        for name in summary['cpk']:
            assert sha(package.read(PREFIX + name)) == summary['cpk'][name]['output_sha256']
            if 'fd_layout' not in summary or name == 'SYSTEM.CPK':
                assert summary['cpk'][name]['output_sha256'] == old_summary['cpk'][name]['output_sha256']
    previous = Renderer((BASE / 'native/main.patched.flat').read_bytes(), font_blobs)
    current = Renderer(image, font_blobs)
    width_comparisons = []
    reduction = summary['native']['width_evidence'].get('width_reduction', 0)
    if reduction:
        widened = Renderer((OUT.with_name('repair_v0.2.1') / 'native/main.patched.flat').read_bytes(), font_blobs)
        for call, mode in ((362636, 'body'), (302916, 'log')):
            for padding in (0, 10, 30, 100):
                old = widened.render(MARKER + '中' * 60, padding=padding, call_site=call)
                new = current.render(MARKER + '中' * 60, padding=padding, call_site=call)
                old_limit, new_limit = (r['flag'] >> 16 & 32767 for r in (old, new))
                assert old_limit - new_limit == 121
                assert new_limit == (930 - padding if mode == 'body' else 896) - 121
                assert all((line['right'] <= new_limit + 0.02 for line in new['lines']))
                assert len(new['lines'][0]['text']) == len(old['lines'][0]['text']) - 3
                width_comparisons.append(dict(mode=mode, padding=padding, previous_limit=old_limit, new_limit=new_limit, previous_first_line=len(old['lines'][0]['text']), new_first_line=len(new['lines'][0]['text'])))
    compared = []
    for call, mode in ((362636, 'body'), (302916, 'log')):
        old = previous.render(MARKER + '中' * 6, call_site=call)
        new = current.render(MARKER + '中' * 6, call_site=call)
        before = old['placements'][1]['x'] - old['placements'][0]['x']
        after = new['placements'][1]['x'] - new['placements'][0]['x']
        assert abs(before - 73 * 48 / 99) < 0.001 and abs(after - 83 * 48 / 99) < 0.001
        assert struct.unpack('<i', current.cpu.mem_read(current.object + 48, 4))[0] == -4
        assert old['placements'][0] == new['placements'][0]
        for a, b in zip(old['placements'], new['placements']):
            assert a['char'] == b['char'] and a['y'] == b['y']
            assert abs(a['right'] - a['left'] - (b['right'] - b['left'])) < 0.001
        compared.append(dict(mode=mode, previous_advance=before, new_advance=after, increase_percent=(after / before - 1) * 100))
    cases = 0
    for font_index, sizes in ((1, (32, 48, 64)), (0, (24, 32, 48))):
        for size in sizes:
            for spacing in (-8, -4, 0, 6, 12):
                for advance_mode in (0, 1, 2):
                    kwargs = dict(font_index=font_index, font_size=size, spacing=spacing, advance_mode=advance_mode)
                    text = MARKER + '中Aa'
                    old, new = (previous.render(text, **kwargs), current.render(text, **kwargs))
                    if advance_mode == 1 or spacing >= 6:
                        assert {k: v for k, v in old.items() if k != 'flag'} == {k: v for k, v in new.items() if k != 'flag'}, kwargs
                    else:
                        target = previous.render(text, **dict(kwargs, spacing=6))
                        assert {k: v for k, v in new.items() if k != 'flag'} == {k: v for k, v in target.items() if k != 'flag'}, kwargs
                    assert current.render(text, **kwargs) == new, ('repeated setter', kwargs)
                    assert struct.unpack('<i', current.cpu.mem_read(current.object + 48, 4))[0] == spacing
                    for unmarked in ('姬乃京子', '保存这个数据吗？'):
                        assert previous.render(unmarked, **kwargs) == current.render(unmarked, **kwargs), kwargs
                    cases += 1
    fixtures = ('#Space[-8,-4]' + '中' * 60, '#Space[12,-4]' + '中' * 60, '#Scale[1.2]「' + '中' * 35 + '。」', '#Pos[40,4]「' + '文' * 40 + '。」')
    for text in fixtures:
        result = current.render(MARKER + text)
        assert all((line['right'] <= 900 - summary['native']['width_evidence'].get('width_reduction', 0) + 0.02 for line in result['lines'])), result
        for left, right in zip(result['lines'], result['lines'][1:]):
            assert left['text'][-1] not in OPEN and right['text'][0] not in CLOSE, result
    long_message = next((row for row in json.loads((OUT / 'messages.json').read_text('utf-8')) if row['file'] == 'STORY_01/SCRIPT/904.DAT' and row['text'].startswith('#Pos[0,4]#Scale[1.2]「话说回来，现在')))
    long_result = current.render(MARKER + long_message['text'])
    assert len(long_result['lines']) >= 4
    commands = current.arena + 1179648
    frame = commands + 4096
    current.cpu.mem_write(current.widget + 8, struct.pack('<Q', current.object))
    current.cpu.mem_write(commands, struct.pack('<4I', 1, 0, 30, 30))
    requested = {}

    def frame_callback(cpu, at, size, data):
        if at == 1461728:
            requested['width'] = struct.unpack('<f', struct.pack('<I', cpu.reg_read(UC_ARM64_REG_S0)))[0]
            requested['height'] = struct.unpack('<f', struct.pack('<I', cpu.reg_read(UC_ARM64_REG_S1)))[0]
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))
    handles = [current.cpu.hook_add(UC_HOOK_CODE, frame_callback, begin=at, end=at) for at in (1461728, 1461600)]
    for register, value in ((UC_ARM64_REG_X19, current.widget), (UC_ARM64_REG_X20, commands), (UC_ARM64_REG_X21, frame), (UC_ARM64_REG_X22, 0), (UC_ARM64_REG_X29, current.stack - 4096), (UC_ARM64_REG_SP, current.stack - 8192)):
        current.cpu.reg_write(register, value)
    current.cpu.emu_start(361760, 362196, count=100000)
    assert current.cpu.reg_read(UC_ARM64_REG_PC) == 362196
    for handle in handles:
        current.cpu.hook_del(handle)
    current.invoke(1103920, [current.object, current.source, current.source + 256])
    top = struct.unpack('<2f', current.cpu.mem_read(current.source, 8))
    bottom = struct.unpack('<2f', current.cpu.mem_read(current.source + 256, 8))
    text_height = bottom[1] - top[1]
    assert requested['height'] >= text_height and requested['height'] <= 540
    requested.update(text_height=text_height, lines=len(long_result['lines']), native_tail='0x58520..0x586D4', native_resize='0x164DE0', graphics_callbacks_stubbed=True)
    report = dict(version=summary['version'], archive_sha256=summary['archive_sha256'], comparisons=compared, parameter_cases=cases, width_comparisons=width_comparisons, resource_payloads_unchanged='fd_layout' not in summary, template_spacing_unchanged=True, repeated_setters_stable=True, font_size_unchanged=True, line_spacing_unchanged='vertical_layout' not in summary['native'], enlarged_message_frame=requested, runtime_tested=False, status='native_spacing_comparison_pass')
    (OUT / 'spacing_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
