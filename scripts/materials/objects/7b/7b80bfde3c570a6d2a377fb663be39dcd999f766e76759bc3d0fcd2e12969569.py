"""Add the real BWS glossary to v0.2.0, with empty readings and unchanged images."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
from collections import Counter
import json
from pathlib import Path
import re
import struct
import zipfile
from bws_glossary import read, rewrite
from bws_glossary_native import verify as verify_native_glossary
from bws_ffu_font import read_uf, utf8key
from build_bws_repair import ROOT, WORK, FONT, TID, sha, build_font, checkpoint
from build_bws_patch import repack
from prepare_bws_translation import CPK
from verify_bws_repair import native_advance
OUT = WORK / 'dictionary_v0.2.1'
PREVIOUS = WORK / 'repair_v0.2.0'
CLOSE = set('，。！？；：、」』）》】）…,.!?;:)]}”’')
OPEN = set('「『（《【({[“‘')
AVAILABLE = 1920 - 2 * -16 - 1176

def save(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

def indexed_tsv(path):
    rows = {}
    for line in path.read_text('utf-8').splitlines():
        ident, text = line.split('\t', 1)
        assert int(ident) not in rows
        rows[int(ident)] = text
    return rows

def measure(text, font):
    return sum(((font.glyphs[font.mapping[utf8key(c)]][0] + 2) * 42 / 37 for c in text))

def wrap(text, font):
    result = []
    start = 0
    while start < len(text):
        end = start
        while end < len(text) and measure(text[start:end + 1], font) <= AVAILABLE + 1e-06:
            end += 1
        assert end > start
        if end < len(text):
            while end > start + 1 and (text[end] in CLOSE or text[end - 1] in OPEN):
                end -= 1
        result.append(text[start:end])
        start = end
    assert ''.join(result) == text
    return result

def main():
    assert AVAILABLE == 776
    checkpoint('BWS按用户最新要求：辅助读音清空、图片不改。构建本篇136/FD108词名及释义补译v0.2.1，保留原分类/条目ID/解锁键；正在字库及原生加载核验。')
    previous = json.loads((PREVIOUS / 'build_summary.json').read_text('utf-8'))
    alignment = json.loads((OUT / 'glossary_alignment.json').read_text('utf-8'))
    unique = json.loads((OUT / 'unique_glossary.json').read_text('utf-8'))
    terms = indexed_tsv(OUT / 'bws_terms.tsv')
    definitions = indexed_tsv(OUT / 'bws_translations.tsv')
    assert set(definitions) == set(range(219)) and set(terms) == set(range(202))
    source_terms = list(dict.fromkeys((row['term'] for row in alignment)))
    term_map = {source: terms[i] for i, source in enumerate(source_terms)}
    assert term_map['シャルメッセン'] == '沙尔梅森'
    assert term_map['カウワン砦'] == '卡温要塞'
    assert term_map['グリンワルド'] == '格林瓦尔德'
    definition_map = {tuple(record): (definitions[row['uid']], row['uid']) for row in unique for record in row['records']}
    required = set(json.loads((PREVIOUS / 'required_characters.json').read_text('utf-8')))
    for text in [*term_map.values(), *definitions.values()]:
        assert not re.search('[ぁ-ゖァ-ヺー]', text), text
        required.update(text)
    source_archive = CPK(str(WORK / 'resources/CONTENTS/SYSTEM.cpk'))
    font_changes = {}
    fonts = {}
    font_proofs = {}
    for label in ('msgfont', 'sysfont'):
        name = 'window/font/' + label + '.ffu'
        entry = next((row for row in source_archive.entries if row['name'] == name))
        packed, font, proof = build_font(source_archive.raw(entry), required, label)
        font_changes[name] = packed
        fonts[label] = font
        font_proofs[label] = proof
        destination = OUT / 'fonts' / (label + '.ffu')
        destination.parent.mkdir(exist_ok=True)
        destination.write_bytes(packed)
        print('FONT', label, proof['glyphs'], 'required', proof['required'], flush=True)
    source_archive.f.close()
    save('font_proof.json', font_proofs)
    save('required_characters.json', sorted(required))
    replacements = {}
    translated = []
    native_proof = {}
    layout_counts = Counter()
    max_bytes = 0
    samples = []
    for mode, name in enumerate(('SCRIPT/10.DAT', 'SCRIPT_fd/10.DAT')):
        source = (OUT / 'nonstcm' / name).read_bytes()
        rows = read(source)
        values = {}
        for row in rows:
            term = term_map[row['term']]
            definition, uid = definition_map[name, row['index']]
            lines = wrap(definition, fonts['msgfont'])
            value = '#n'.join(lines)
            values[row['index'], 'term'] = term
            values[row['index'], 'reading'] = ''
            values[row['index'], 'definition'] = value
            translated.append({'file': name, 'index': row['index'], 'id': row['id'], 'group': row['group'], 'key': row['key'], 'source_term': row['term'], 'term': term, 'source_reading': row['reading'], 'reading': '', 'source_definition': row['definition'], 'definition': value, 'translation': definition, 'unique_translation_id': uid, 'origin': '上下文补译；人名、地名与本作NS人工译文核对', 'line_widths': [measure(line, fonts['msgfont']) for line in lines]})
            max_bytes = max(max_bytes, len(value.encode('utf-8')) + 1)
            layout_counts[len(lines)] += 1
            samples.extend(lines)
        rebuilt, fields = rewrite(source, values)
        replacements[name] = rebuilt
        destination = OUT / 'scripts' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(rebuilt)
        native_proof[name] = verify_native_glossary(rebuilt, mode)
        print('DICTIONARY', name, len(rows), 'rewritten fields', fields, flush=True)
    save('辞典补译清单.json', translated)
    save('native_loader_proof.json', native_proof)
    placement = native_advance(font_changes['window/font/msgfont.ffu'], samples, height=42, spacing=2, limit=AVAILABLE)
    save('native_layout_proof.json', placement)
    save('layout_proof.json', {'native_definition_submit': '0xBD338 → 0xA8000', 'native_window_setup': '0xA7EF0', 'screen_width': 1920, 'horizontal_padding': -16, 'native_content_width': 1952, 'definition_x': 1176, 'definition_y': 466, 'remaining_native_width': AVAILABLE, 'nominal_text_height': 56, 'definition_scale': 0.75, 'effective_height': 42, 'spacing': 2, 'advance': '(glyph_width+2)*42/37', 'line_counts': dict(layout_counts), 'max_definition_bytes_including_nul': max_bytes, 'reading_removed': 244, 'groups_changed': 0, 'images_changed': 0, 'runtime_tested': False})
    cpk_dir = OUT / 'cpk'
    cpk_dir.mkdir(exist_ok=True)
    cpk = {}
    cpk['DATA.cpk'] = repack(PREVIOUS / 'cpk/DATA.cpk', cpk_dir / 'DATA.cpk', replacements)
    cpk['SYSTEM.cpk'] = repack(PREVIOUS / 'cpk/SYSTEM.cpk', cpk_dir / 'SYSTEM.cpk', font_changes)
    archive_path = Path(previous['archive']).with_name('BLACK WOLVES SAGA -Weiβ und Schwarz-_简体中文修复测试补丁_v0.2.1.zip')
    assert not archive_path.exists()
    prefix = f'atmosphere/contents/{TID}/romfs/CONTENTS/'
    summary = {'version': '0.2.1', 'title_id': TID, 'base_version': '0.2.0', 'base_archive_sha256': previous['archive_sha256'], 'cpk': cpk, 'glossary': {'main': 136, 'fd': 108, 'total': 244, 'unique_definitions': 219, 'translated_terms': 244, 'translated_definitions': 244, 'readings_cleared': 244, 'groups_changed': 0, 'images_changed': 0, 'maximum_definition_bytes_with_nul': max_bytes}, 'fonts': font_proofs, 'line_distribution': dict(layout_counts), 'base_story_and_system_kept': True, 'runtime_tested': False}
    with zipfile.ZipFile(Path(previous['archive'])) as before, zipfile.ZipFile(archive_path, 'x', zipfile.ZIP_DEFLATED) as archive:
        for name in cpk:
            archive.write(cpk_dir / name, prefix + name)
        archive.writestr('校验报告.json', json.dumps(summary, ensure_ascii=False, indent=2))
        archive.writestr('安装说明.txt', f"BLACK WOLVES SAGA -Weiβ und Schwarz- 简体中文修复测试补丁 v0.2.1\n标题 ID {TID}{_ptp_config.value('text_data_933c8098a4')}")
        archive.writestr('辞典补译清单.json', json.dumps(translated, ensure_ascii=False, indent=2))
        archive.writestr('补译清单.json', before.read('补译清单.json'))
        archive.writestr('霞鹜文楷_OFL.txt', before.read('霞鹜文楷_OFL.txt'))
        archive.writestr('SHA256SUMS.txt', ''.join((info['output_sha256'] + '  ' + prefix + name + '\n' for name, info in cpk.items())))
    summary.update(archive=str(archive_path), archive_sha256=sha(archive_path.read_bytes()), archive_bytes=archive_path.stat().st_size)
    save('build_summary.json', summary)
    print('ARCHIVE', summary['archive_sha256'], summary['archive_bytes'], flush=True)
    checkpoint(_ptp_config.value('text_data_192afebd07'))
if __name__ == '__main__':
    main()
