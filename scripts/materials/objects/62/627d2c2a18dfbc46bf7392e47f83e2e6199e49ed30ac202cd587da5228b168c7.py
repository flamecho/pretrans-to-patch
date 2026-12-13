import _ptp_source_config_dd3699d310 as _ptp_config
from pathlib import Path
import collections, json, re, struct
P = Path(__file__).resolve().parent

def dump(name, x):
    (P / name).write_text(json.dumps(x, ensure_ascii=False, indent=2) + '\n', encoding='utf8')

def main():
    components = json.loads((P / 'loaded_component_inventory.json').read_text('utf8'))
    tables = json.loads((P / 'textassets.json').read_text('utf8'))
    chapter = json.loads((P / 'chapter_parsed.json').read_text('utf8'))
    classes = collections.Counter((o['cls'] for o in components))
    language_tables = []
    source_keys = set()
    for obj in tables:
        if obj['name'] not in ('AdvErrorMsg', 'SystemText', 'ErrorMsg', 'ExampleText', 'ChapterText'):
            continue
        lines = obj['text'].lstrip('\ufeff').splitlines()
        values = []
        for row, line in enumerate(lines[1:], 1):
            if not line:
                continue
            cells = line.split('\t')
            assert len(cells) >= 2, (obj['name'], row)
            source_keys.add(cells[0])
            values.append(dict(row=row, key=cells[0], source=cells[1], columns=len(cells)))
        language_tables.append(dict(file=obj['file'], pid=obj['pid'], name=obj['name'], entries=len(values), bom=obj['text'].startswith('\ufeff'), crlf=obj['text'].count('\r\n'), values=values))
    required = []
    for obj in components:
        if obj['cls'] == 'UguiLocalize':
            assert len(obj['strings']) == 1, obj
            required.append(dict(file=obj['file'], pid=obj['pid'], cls=obj['cls'], key=obj['strings'][0]['value'], object=obj['object']))
        if obj['cls'] == 'InputGuideData':
            required.extend((dict(file=obj['file'], pid=obj['pid'], cls=obj['cls'], key=s['value'], offset=s['offset']) for s in obj['strings'] if s['value'].startswith(('Guide', 'Giode'))))
        if obj['cls'] in ('SelectableSoundConfigTogglePanel', 'SelectableSystemConfigTogglePanel'):
            required.extend((dict(file=obj['file'], pid=obj['pid'], cls=obj['cls'], key=s['value'], offset=s['offset']) for s in obj['strings']))
    missing = [o for o in required if o['key'] not in source_keys]
    serialized_keys = dict(required_references=len(required), unique_required=len({o['key'] for o in required}), missing_unique=sorted({o['key'] for o in missing}), missing_references=missing, references=required, scope='serialized localizers/guides/toggles only; native dynamic keys remain pending')
    dump('serialized_key_audit.json', serialized_keys)
    dump('language_tables_inventory.json', language_tables)
    widgets = []
    for obj in components:
        if obj['cls'] not in ('Text', 'TextMeshProUGUI', 'TextMeshPro'):
            continue
        position = 144 if obj['cls'] == 'Text' else 88
        span = next((s for s in obj['strings'] if s['offset'] == position), None)
        source = span['value'] if span else ''
        widgets.append(dict(file=obj['file'], pid=obj['pid'], cls=obj['cls'], object=obj['object'], text_offset_candidate=position, source=source, contains_japanese=bool(re.search('[\\u3040-\\u30ff]', source)), nonempty=bool(source)))
    dump('static_widget_candidates.json', widgets)
    settings = {}
    for grid in chapter['grids']:
        name = Path(grid['name']).name
        header = grid['rows'][grid['header_row']]['cells']
        rows = [dict(row=i, **dict(zip(header, r['cells']))) for i, r in enumerate(grid['rows']) if i != grid['header_row']]
        if name == 'Character.csv':
            values = [r for r in rows if r.get('NameText')]
            settings[name] = dict(rows=len(rows), display_fields=len(values), unique_display=len({r['NameText'] for r in values}), names=list(dict.fromkeys((r['NameText'] for r in values))), protagonist_matches=[r for r in rows if r.get('CharacterName') in ('HIN', 'HINA') or r.get('NameText') == '雛'])
        elif name in ('SceneGallery.csv', 'Sound.csv'):
            values = [r for r in rows if r.get('Title')]
            settings[name] = dict(rows=len(rows), display_rows=len(values), empty_title_rows=len(rows) - len(values), title_japanese_equal=all((r.get('Title') == r.get('Japanese') for r in values)), rich_control_rows=sum((bool(re.search('<(?:cspace|scale)', r['Title'])) for r in values)), values=values)
        elif name in ('Param.csv', 'Localize.csv', 'Video.csv'):
            settings[name] = dict(rows=len(rows), values=rows)
    dump('settings_display_inventory.json', settings)
    custom = []
    for obj in components:
        if obj['cls'] in ('MyUguiSaveLoadItem', 'MyUguiSceneGalleryItem', 'UguiIndexTextTMP', 'MyUguiSaveLoadCarousel'):
            custom.extend((dict(file=obj['file'], pid=obj['pid'], cls=obj['cls'], offset=s['offset'], source=s['value'], status='needs_native_consumer_confirmation') for s in obj['strings']))
    dump('custom_display_candidates.json', custom)
    native_plan = [dict(topic='LanguageManager3144 effective language/mirror', checks=['Prove five actual TextAsset PPtrs and default/data/current/voice Japanese values; inspect Auto mode and ParseCellLocalizedText caller.', 'Current raw refs are local182..186 but must decode struct using sideA fields.']), dict(topic='Default and custom names', checks=['InputName..ctor0x17155d0 verified literal8901 ->default+0x90 and8875 ->family+0x98.', 'InputName.Init0x17149e0 obtains defaultName_/defaultFamilyName_ + current language through AdvParamManager and writes TMP inputs.', 'SetDefaultInput0x1714d10 verified same fields. Finish reset/config-save call chains.', 'TextChecker.CheckTextByteLength0x171cff0 uses Shift_JIS4371; .cctor0x171d0e0 initializes10-byte limit. Verify serialized input max and whether settings path changes behavior.', 'Character.csv contains no HIN/雛; Localize.csv has SampleKey only. Trace source story name macros and native nameplate behavior directly.']), dict(topic='Dynamic prompts and missing keys', checks=['Serialized key differences captured in serialized_key_audit.json; do not equate absent source key with active visible widget until references checked.', 'Scan Assembly-CSharp direct LocalizeText calls, LanguageSystemText enum calls, constructors, inlined save/delete coroutines and serialized key lists.', 'Resolve every dynamic/localization-key consumer for loaded classes; unused prototype exclusion needs loaded and Addressables proof.']), dict(topic='Full display text', checks=['Inspect all182 TMP/legacy widgets, including English placeholders and debug labels, plus all custom formatted fields.', 'Read metadata-visible debug statistic formatter labels; distinguish screen text from Debug.Log/parser diagnostics.', '172 gallery titles with Japanese mirrors;11 countdown voice titles;3258 character NameText cells. Preserve IDs, character/voice/portrait selectors and exact rich-control sequence.']), dict(topic='Binary write contracts after preview approval', checks=['Chapter2768 parses13grids exactly to EOF, no trailing4-byte zero. Recompute each changed grid UTF16 sum.', 'metadata31 uses literal length+offset pairs, not metadata39 offsets vector. Plan a version-specific rebuilder and assert all non-target tables unchanged.', 'Read saved/reopened Unity outputs; original ObjectReader can expose stale reader bytes after edits.']), dict(topic='Fonts and layout handoff', checks=['Font preview/weights handled by font agent. Record each actual UI/text font and preserve per-widget size/style.', 'After final translation, build required glyph repertoire and soft-wrap only explicit source breaks using final advances.', 'Bundle/Addressable inventory must cover possible extra displays and font consumers before full coverage claim.'])]
    dump('next_stage_checks.json', native_plan)
    summary = dict(stage='preview_readonly_inventory_complete', runtime_tested=False, source_modified=False, metadata_version=31, loaded_components=len(components), classes=len(classes), uigui_localize=classes['UguiLocalize'], language_manager_pid=3144, chapter_pid=2768, chapter_eof='exact;zero trailing bytes', language_tables=[dict(name=t['name'], pid=t['pid'], entries=t['entries']) for t in language_tables], widgets=dict(count=len(widgets), classes=dict(collections.Counter((o['cls'] for o in widgets))), nonempty=sum((o['nonempty'] for o in widgets))), serialized_key_difference=serialized_keys['missing_unique'], character_name_fields=settings['Character.csv']['display_fields'], character_unique_names=settings['Character.csv']['unique_display'], gallery_title_rows=settings['SceneGallery.csv']['display_rows'], gallery_style_rows=settings['SceneGallery.csv']['rich_control_rows'], sound_title_rows=settings['Sound.csv']['display_rows'], preliminary_only=True, pending_native_consumer_checks=len(native_plan))
    dump('status.json', summary)
    lines = ['# sideA Switch v1.0.1 界面预览阶段盘点', '', '本阶段仅读取有效原版资源，所有新文件仅写入 native_ui。未翻译、未写补丁、未修改源文件，未启动游戏或模拟器。字体十字预览由字体代理负责。', '', _ptp_config.value('text_data_02db3f7e2d'), '', _ptp_config.value('text_data_a212d05f12'), '', '| 文本表 | 本作PID | 非空记录 |', '|---|---:|---:|']
    lines += [f"| {t['name']} | {t['pid']} | {t['entries']} |" for t in language_tables]
    lines += ['', f"直接文字控件182个（TMP168、旧Text14）；其中非空{summary['widgets']['nonempty']}个。自定义存档项与回想项也含Auto、No Data、scene {{0:00}}，已另列候选，纯数字格式保留。102个UguiLocalize及InputGuideData/设置开关键已对源表求差。", '', '源表缺少的已序列化键：' + '、'.join(summary['serialized_key_difference']) + '。这些是待查的原版差项，本阶段没有增补；原生动态提示尚需完整差集审计。', '', '图库有176个数据行，其中172个非空标题、4个空行；Title与Japanese镜像一致。' + str(summary['gallery_style_rows']) + '个标题带cspace/scale样式。Sound有290个数据行、11个倒数语音标题。Character有3258个非空NameText、106个不同名称，不含HIN或雛。', '', _ptp_config.value('text_data_37d854950d'), '', _ptp_config.value('text_data_f02b886f24'), '', '下一阶段的具体检查见next_stage_checks.json。完整原串、对象与字段候选分别见loaded_component_inventory.json、static_widget_candidates.json、custom_display_candidates.json；原生默认名字证据见default_name_disassembly.json与native_default_slots.json。']
    (P / '初步盘点与待办.md').write_text('\n'.join(lines) + '\n', encoding='utf8')
    print(json.dumps(summary, ensure_ascii=False))
if __name__ == '__main__':
    main()
