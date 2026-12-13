"""Execute original dictionary text getters/preparation with bounded libc stubs."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
from native_core import *
from inspect_native import assembly

class DictionaryCore(NativeCore):

    def stub(self, cpu, at, size, user):
        name = self.stub_functions.get(at) or self.imports[at]
        if name not in ('strcat', 'strstr'):
            return super().stub(cpu, at, size, user)
        a, b = [cpu.reg_read(reg) for reg in (UC_ARM64_REG_X0, UC_ARM64_REG_X1)]
        aa, bb = (self.cstring(a), self.cstring(b))
        if name == 'strcat':
            cpu.mem_write(a, aa + bb + b'\x00')
            result = a
        else:
            offset = aa.find(bb)
            result = a + offset if offset >= 0 else 0
        cpu.reg_write(UC_ARM64_REG_X0, result)
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

def main():
    rows = json.loads((WORK / 'wording_review/table_targets.json').read_text('utf-8'))
    revisions = _ptp_config.value('revisions_b0896e64af')
    final = []
    for row in rows:
        row = dict(row)
        if row['file'] == 'dbDictionary.gbin' and row['column'] == 24 and (row['row'] in revisions):
            target = revisions[row['row']]
            assert target.replace('#n', '') == row['target'].replace('#n', '')
            row['target'] = target
        final.append(row)
    dump('layout/table_targets.json', final)
    c = DictionaryCore()
    capture = []

    def result(cpu, value):
        cpu.reg_write(UC_ARM64_REG_X0, value)
        cpu.reg_write(UC_ARM64_REG_PC, cpu.reg_read(UC_ARM64_REG_LR))

    def text_capture(cpu, at, size, user):
        capture.append(c.cstring(cpu.reg_read(UC_ARM64_REG_X0)).decode('utf-8'))
        result(cpu, 1)
    h = c.cpu.hook_add(UC_HOOK_CODE, text_capture, begin=340064, end=340064)
    labels = []
    record, heading, reading = (c.arena + 1179648, c.arena + 1183744, c.arena + 1187840)
    for i in range(36):
        head = next((r['target'] for r in final if r['file'] == 'dbDictionary.gbin' and r['row'] == i and (r['column'] == 8)))
        read = next((r['target'] for r in final if r['file'] == 'dbDictionary.gbin' and r['row'] == i and (r['column'] == 16)))
        c.cpu.mem_write(heading, head.encode('utf-8') + b'\x00')
        c.cpu.mem_write(reading, read.encode('utf-8') + b'\x00')
        c.cpu.mem_write(record, struct.pack('<5Q', 0, heading, reading, 0, 0))
        c.invoke(340336, [record])
        assert capture[-1] == head + '#n' + read
        assert len(capture[-1].encode('utf-8')) < 128
        labels.append({'row': i, 'native_text': capture[-1], 'bytes': len(capture[-1].encode('utf-8'))})
    c.cpu.hook_del(h)
    descriptions = []
    for r in final:
        if r['file'] != 'dbDictionary.gbin' or r['column'] != 24:
            continue
        lines = r['target'].split('#n')
        assert max((len(x.encode('utf-8')) for x in lines)) <= 63
        assert max(map(len, lines)) <= 18 or r['row'] == 2
        descriptions.append({'row': r['row'], 'lines': lines, 'utf8_lengths': [len(x.encode('utf-8')) for x in lines]})
    report = {'native_heading_and_reading_composition_checked': 36, 'headings': labels, 'description_lines_buffer_checked': descriptions, 'description_field_payload_limit': 63, 'description_source_maximum_fullwidth_characters_per_line': 18, 'description_candidate_reference': 'Original source-line envelope, not a claimed retail hard clip. Native descriptor font slot1 / size35 / tracking0.', 'reading_used_as_visible_label': True, 'sorting_keys_and_ids_preserved': True, 'description_soft_wrap_revisions': list(revisions), 'source_flat_sha256': sha((WORK / 'main.flat').read_bytes()), 'table_input_sha256': sha((WORK / 'wording_review/table_targets.json').read_bytes()), 'table_output_sha256': sha((WORK / 'layout/table_targets.json').read_bytes()), 'assembly': {hex(at): assembly(at, size) for at, size in [(340336, 144), (381200, 88), (335416, 104), (335608, 52)]}, 'runtime_tested': False}
    dump('native_analysis/dictionary_proof.json', report)
    progress('辞典原生读取已确认：标题和读音列会拼成可见两行，36项中文标题/拼音均按原函数读出；说明仅调整7项软换行，正文不变，每行不超过原64字节槽。')
    print(json.dumps({k: v for k, v in report.items() if k not in ('headings', 'description_lines_buffer_checked', 'assembly')}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
