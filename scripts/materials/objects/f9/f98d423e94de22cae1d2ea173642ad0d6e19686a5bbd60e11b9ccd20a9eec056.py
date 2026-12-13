"""Reproduce actual Color-before-marker Log inputs in the native builder."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import json
from pathlib import Path
import struct
import zipfile
from unicorn import UC_HOOK_CODE
from unicorn.arm64_const import UC_ARM64_REG_X0, UC_ARM64_REG_X1, UC_ARM64_REG_PC, UC_ARM64_REG_LR
from ghp_native_renderer import Renderer, ROOT, WORK
from build_ghp_repair import sha
import verify_ghp_repair as verifier

class ObservedRenderer(Renderer):

    def __init__(self, *args):
        self.frees = []
        self.allocated = []
        super().__init__(*args)

    def stub(self, cpu, at, size, data):
        if at == 1203632:
            self.frees.append(cpu.reg_read(UC_ARM64_REG_X0))
        super().stub(cpu, at, size, data)
        if at == 1203520:
            self.allocated.append(cpu.reg_read(UC_ARM64_REG_X0))

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--directory', type=Path, default=WORK / 'repair_v0.2.3')
    args = p.parse_args()
    out = args.directory.resolve()
    summary_path = out / 'build_summary.json'
    summary = json.loads(summary_path.read_text('utf-8')) if summary_path.exists() else None
    version = summary['version'] if summary else out.name.removeprefix('repair_v')
    fonts = {n: (WORK / 'repair_v0.2.2/fonts' / (n + '.ffu')).read_bytes() for n in ('advfont', 'sysfont')}
    if summary:
        verifier.EXEFS_PREFIX = f"atmosphere/exefs_patches/GHP_zh_{version.replace('.', '')}/"
        with zipfile.ZipFile(summary['archive']) as archive:
            path = verifier.EXEFS_PREFIX + summary['native']['build_id'] + '.ips'
            image, _ = verifier.ips_image(archive.read(path), path, summary['native'])
    else:
        image = (out / 'native/main.patched.flat').read_bytes()
    current = ObservedRenderer(image, fonts)
    previous = Renderer((WORK / 'repair_v0.2.2/native/main.patched.flat').read_bytes(), fonts)
    visible = ['「那是我自己的事吧」', '「我的回答也一样」', '真是一个到最后都不肯服软的父亲。', '从他工作中那副【画里走出来般的执事】模样，', '其实我自己在了解私下的他时也相当吃惊。差点以为是双胞胎还是什么。']
    evidence = []
    for text in visible:
        source = '#Color[3]~GH~' + text
        old = previous.render(source, call_site=302916)
        reference = current.render('~GH~#Color[3]' + text, call_site=302916)
        allocations_at = len(current.allocated)
        new = current.render(source, call_site=302916)
        assert ''.join((l['text'] for l in old['lines'])) == '~GH~' + text
        assert len(old['lines']) == 1 and old['flag'] == 8
        assert new['lines'] == reference['lines']
        assert new['placements'] == reference['placements']
        assert new['flag'] == reference['flag']
        assert all((l['right'] <= 775.02 for l in new['lines']))
        assert current.cstring(current.source).decode() == source
        temporary = current.allocated[allocations_at]
        assert temporary in current.frees
        evidence.append(dict(source=source, old_lines=old['lines'], new_lines=new['lines'], temporary_freed=True))
    assert evidence[-1]['old_lines'][0]['right'] > 775 and len(evidence[-1]['new_lines']) >= 2
    cases = 0
    for call in (302916, 303132, 362636, 335184, 310796, 310976):
        for prefix in ('#Color[3]', '#Color[1]#Scale[1.2]', '#Color[3]#Space[12,-4]', '#Pos[0,4]#Color[11]'):
            text = '「' + '中文测试，' * 9 + '。」'
            new = current.render(prefix + '~GH~' + text, call_site=call)
            reference = current.render('~GH~' + prefix + text, call_site=call)
            assert {k: v for k, v in new.items() if k != 'text'} == {k: v for k, v in reference.items() if k != 'text'}
            assert current.render(prefix + '~GH~' + text, call_site=call) == new
            cases += 1
    for text in ('#Color[3]原有系统文字', '#Color[', '#Color[3]正文~GH~内部标记', '#Name[]原有文字'):
        old, new = (previous.render(text), current.render(text))
        assert old == new
        cases += 1
    current.render('初始化', call_site=302916)
    widget = current.widget
    template = current.arena + 1179648
    surname = template + 256
    current.cpu.mem_write(widget, bytes(4352))
    current.cpu.mem_write(widget, struct.pack('<Q', current.object))
    current.cpu.mem_write(template, bytes(128))
    current.cpu.mem_write(template, struct.pack('<II', 1, 48))
    current.cpu.mem_write(template + 20, struct.pack('<hh', -4, -4))
    current.cpu.mem_write(surname, b'\x00')
    source = '#Color[3]~GH~' + visible[-1]
    current.cpu.mem_write(current.source, source.encode() + b'\x00')
    submitted = []

    def builder_hook(cpu, at, size, data):
        if at == 823968:
            from unicorn.arm64_const import UC_ARM64_REG_X3
            dst, src = (cpu.reg_read(UC_ARM64_REG_X0), cpu.reg_read(UC_ARM64_REG_X3))
            raw = current.cstring(src)
            cpu.mem_write(dst, raw + b'\x00')
            cpu.reg_write(UC_ARM64_REG_X0, len(raw))
            cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))
        elif at == 302916:
            submitted.append(current.cstring(cpu.reg_read(UC_ARM64_REG_X1)).decode())
    hooks = [current.cpu.hook_add(UC_HOOK_CODE, builder_hook, begin=a, end=a) for a in (823968, 302916)]
    try:
        current.invoke(302656, [widget, template, current.source, surname])
    finally:
        for h in hooks:
            current.cpu.hook_del(h)
    assert submitted == [source]
    assert current.cstring(struct.unpack('<Q', current.cpu.mem_read(current.object + 8, 8))[0]).decode() == '#Color[3]' + visible[-1]
    width, height = struct.unpack('<2f', current.cpu.mem_read(widget + 2120, 8))
    assert width <= 775.02 and height > 48
    report = dict(status='native_prefixed_log_pass', version=version, samples=evidence, parameter_cases=cases, actual_builder='0x49E40', actual_submission='0x49F44', actual_builder_bounds=[width, height], formatter_stubbed=True, source_buffer_unchanged=True, leading_controls_preserved=True, runtime_tested=False)
    if summary:
        report['archive_sha256'] = summary['archive_sha256']
    (out / 'prefixed_log_verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), 'utf-8')
    print(json.dumps({k: v for k, v in report.items() if k != 'samples'}, ensure_ascii=False, indent=2), flush=True)
if __name__ == '__main__':
    main()
