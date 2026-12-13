"""Read actual historical-package FFUs and evaluate the current text corpus."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from context import *

def main():
    assert sha(FONT_SOURCE.read_bytes()) == FONT_SOURCE_SHA
    assert sha(TEXT_SOURCE.read_bytes()) == TEXT_SOURCE_SHA
    record('已按用户明确指定的v1.0.0定位原补丁。登记v1.1.1字体基线错误，旧完成结论对字体要求失效；开始从v1.0.0实际ZIP读取字库。')
    font_sources = {}
    with zipfile.ZipFile(FONT_SOURCE) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        save('font_source_zip_members.json', names)
        documentation = {}
        for name in names:
            if name.lower().endswith(('.json', '.txt', '.md')) and archive.getinfo(name).file_size < 2000000:
                data = archive.read(name)
                try:
                    documentation[name] = data.decode('utf-8-sig')
                except UnicodeError:
                    continue
        save('font_source_documentation.json', documentation)
        system_path = next((name for name in names if name.endswith('/SYSTEM.cpk')))
        raw = archive.read(system_path)
        save('font_source_identity.json', {'archive': str(FONT_SOURCE), 'sha256': FONT_SOURCE_SHA, 'system_path': system_path, 'system_sha256': sha(raw), 'runtime_tested': False})
        cpk = MemoryCpk(raw)
        for entry in cpk.entries:
            if entry['name'].endswith('.ffu'):
                payload = cpk.raw(entry)
                path = TASK / 'v1_0_0_fonts' / Path(entry['name']).name
                path.parent.mkdir(exist_ok=True)
                assert not path.exists() or path.read_bytes() == payload
                path.write_bytes(payload)
                font_sources[Path(entry['name']).name] = (entry['name'], payload)
    assert len(font_sources) == 3
    fonts = {name: read_font(raw) for name, (_, raw) in font_sources.items()}
    current_fonts = {}
    with zipfile.ZipFile(TEXT_SOURCE) as archive:
        current_system = MemoryCpk(archive.read(PREFIX + 'SYSTEM.cpk'))
        for entry in current_system.entries:
            if entry['name'].endswith('.ffu'):
                current_fonts[Path(entry['name']).name] = read_font(current_system.raw(entry))
    chars = set('新建存档数据逢坂城骚动绘卷')
    chars.update((chr(value) for value in (29255, 26704, 26539)))
    baseline_targets = json.loads((BASE / 'build/script_targets.json').read_text('utf-8'))
    for values in baseline_targets.values():
        for text in values.values():
            chars.update(re.sub('#[A-Za-z]+(?:\\[[^\\]]*\\])?', '', text))
    for row in json.loads((BASE / 'layout/table_targets.json').read_text('utf-8')):
        chars.update(re.sub('#[A-Za-z]+(?:\\[[^\\]]*\\])?', '', row['target']))
    chars.difference_update('\n\r\t')
    required = sorted(chars)
    save('required_characters.json', required)
    rows = []
    for name, font in fonts.items():
        current = current_fonts[name]
        mismatched = []
        missing = []
        for char in required:
            key = utf8key(char)
            if key not in font['mapping']:
                missing.append(char)
                continue
            a = font['glyphs'][font['mapping'][key]]
            b = current['glyphs'][current['mapping'][key]]
            if (a['width'], a['height']) != (b['width'], b['height']):
                mismatched.append({'char': char, 'v1_0_0': [a['width'], a['height']], 'v1_1_1': [b['width'], b['height']]})
        rows.append({'file': name, 'member': font_sources[name][0], 'bytes': len(font['raw']), 'sha256': sha(font['raw']), 'mapping_count': len(font['mapping']), 'sizes': [{'width': w, 'height': h, 'count': count} for (w, h), count in Counter(((g['width'], g['height']) for g in font['glyphs'])).items()], 'required_characters': len(required), 'missing': missing, 'metrics_diff': mismatched, 'transparent_index': font['transparent_index'], 'palette': font['palette']})
    variants, overflow, maxima = (0, [], 0)
    if not next((row for row in rows if row['file'] == 'advfont.ffu'))['missing']:
        for line in (WRAP / 'planned_pages.jsonl').open(encoding='utf-8'):
            page = json.loads(line)
            for vi, variant in enumerate(page['variants']):
                widths = [max(measure(s, fonts['advfont.ffu']), measure(s, fonts['advfont.ffu'], True)) for s in variant['lines']]
                maxima = max(maxima, *widths)
                if max(widths) > 872.001:
                    overflow.append({'selector': f"{page['file']}:{page['group_index']}:{vi}", 'lines': variant['lines'], 'widths': widths})
                variants += 1
    result = {'font_source': str(FONT_SOURCE), 'font_source_sha256': FONT_SOURCE_SHA, 'text_source': str(TEXT_SOURCE), 'text_source_sha256': TEXT_SOURCE_SHA, 'fonts': rows, 'display_variants_checked': variants, 'maximum_candidate_width': maxima, 'over_reference_width': overflow, 'font_source_documents': list(documentation), 'runtime_tested': False}
    save('font_source_and_layout_audit.json', result)
    dump('字体基线纠正与检查.json', result, REPORT_DIR)
    record(f"v1.0.0三套实际字库已提取核对；所需{len(required)}字，缺字数量{[len(r['missing']) for r in rows]}，重测显示分支{variants}个，超候选宽度{len(overflow)}个。")
    print(json.dumps({**result, 'fonts': [{k: v for k, v in row.items() if k not in ('palette', 'metrics_diff')} for row in rows], 'over_reference_width': overflow[:12]}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
