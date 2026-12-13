"""Keep visible strings separate from lookup keys and shared-engine templates."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import bisect
import re
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from analyze_resources import framework, strings
from make_preview import font_image
from project import *

def main():
    native = load(WORK / 'native/script.json')['ScriptMethod']
    names = {r['Address']: r['Name'] for r in native}
    starts = sorted(names)
    blob = (WORK / 'original/main.flat').read_bytes()
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    md.skipdata = True
    evidence = {}
    wanted = ('SceneChapter$$SettingCharacter', 'SceneChapter$$SettingLovePoint', 'SceneChapter$$SettingFilePath', 'DialogBase$$Open_YesNo', 'DialogCommon$$Open_YesNo')
    for method in native:
        if method['Name'] not in wanted:
            continue
        start = method['Address']
        end = starts[bisect.bisect_right(starts, start)]
        lines, calls = ([], [])
        for ins in md.disasm(blob[start:end], start):
            name = names.get(int(ins.op_str[1:], 16), '') if ins.mnemonic in ('bl', 'b') and ins.op_str.startswith('#0x') else ''
            lines.append(f'{ins.address:x}: {ins.mnemonic} {ins.op_str}' + (' ; ' + name if name else ''))
            if name:
                calls.append(name)
        path = REPORT / '原生界面证据' / (method['Name'].replace('$$', '.') + '.asm')
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines), 'utf-8')
        evidence[method['Name']] = {'address': hex(start), 'file': str(path), 'calls': calls}
    env = framework(WORK / 'stage/atmosphere/contents' / TITLE / 'romfs/Data/data.unity3d')
    _, fd, _, _ = font_image(env)
    consumers = []
    for obj in env.objects:
        if obj.type.name != 'MonoBehaviour':
            continue
        d = obj.read_typetree()
        if 'm_FontData' not in d:
            continue
        go = obj.assets_file.objects[d['m_GameObject']['m_PathID']]
        comps = [obj.assets_file.objects[r['component']['m_PathID']] for r in go.read_typetree()['m_Component']]
        rect = next((o for o in comps if o.type.name == 'RectTransform'))
        consumers.append({'file': obj.assets_file.name, 'id': obj.path_id, 'name': go.read_typetree()['m_Name'], 'rect_id': rect.path_id, 'rect': rect.read_typetree(), 'font': d['m_FontData'], 'text': d['m_Text']})
    save(WORK / 'final_display_consumers.json', consumers)
    tables = load(WORK / 'typed_resources.json')
    a = {t['tree']['m_Name']: t['tree'] for t in tables['original']['tables']}
    b = {t['tree']['m_Name']: t['tree'] for t in tables['baseline']['tables']}
    scopes = []
    for name in b:
        if re.fullmatch('DataChapter[1-6]', name):
            visible, purpose = (['data1', 'data2'], 'chapter labels and synopses; data3/data4 script references')
        elif name == 'DataChapterMain':
            visible, purpose = (['data1', *[f'data{i}' for i in range(5, 13)]], 'character/chapter labels; data3 affinity key and data4 route flag retained')
        elif name in ('DataSpecialOmake', 'DataSpecialBgm', 'DataSpecialMovie'):
            visible, purpose = (['data1'], 'gallery labels; remaining values resource and unlock references')
        elif name == 'DataGlobalValue':
            visible, purpose = ([], 'reviewed by exact data1 key: dialogs, route/end display values and default-name initializers')
        else:
            visible, purpose = ([], 'native config/lookup/resource/flag fields; not indiscriminately translated')
        entries = []
        for x, y in zip(a[name].get('param', []), b[name].get('param', [])):
            for field in visible:
                if isinstance(y.get(field), str) and y[field]:
                    assert not re.search('[ぁ-ヿ]', y[field]), (name, y['Index'], field, y[field])
                    entries.append({'index': y['Index'], 'field': field, 'source': x[field], 'translation': y[field]})
        scopes.append({'table': name, 'visible_fields': visible, 'classification': purpose, 'entries': entries})
    save(REPORT / '可见界面与控制键范围.json', {'tables': scopes, 'native_evidence': evidence, 'default_name': '瑞希', 'surname': '木南', 'database_provenance': 'DeepSeek-V4.1-Flash machine translation; unreviewed as supplied. No full-corpus human proofreading claimed.', 'kept_kana': {'script': 'km_t11_01', 'ordinal': 103, 'text': 'ん', 'reason': 'Japanese shiritori rule, semantically necessary'}, 'image_baked_text': 'excluded by user request', 'runtime_tested': False})
    print('POPUP CANDIDATES')
    for c in consumers:
        if '对话消息' in c['text'] or c['name'] == 'Text_Message':
            print(c['file'], c['id'], c['name'], c['font']['m_FontSize'], c['rect']['m_SizeDelta'], repr(c['text'][:80]))
    print('FONT', {k: v for k, v in fd.items() if k not in ('m_CharacterRects', 'm_KerningValues', 'm_FontData')})
    progress('已复查可见界面、默认姓名、章节/鉴赏标签及运行时控制键；保留分支/解锁键和角色查找键，区分图片文字与共享引擎模板资料。')
if __name__ == '__main__':
    main()
