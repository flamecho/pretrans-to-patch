raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from pathlib import Path
from collections import Counter
import json
import struct
import sys
from project import *
sys.path.insert(0, str(DEPS))
sys.path.insert(0, str(EXTRACT))
import UnityPy
import psarc_extract
from fontTools.ttLib import TTFont
from io import BytesIO

def main():
    log('接续任务：源PKG/PFS解包已完成且HMAC通过，保留已有解包结果。现核实Unity原字体、字号/描边消费者和全部屏幕文字载体；字体确认前不生成成品补丁。')
    extracted = WORK / 'psarc'
    if not (extracted / 'Media/resources.assets').exists():
        psarc_extract.main(str(WORK / 'dec/archive.psarc'), str(extracted))
    entries = []
    fonts = []
    objects = []
    script_dir = WORK / 'scripts_source'
    script_dir.mkdir(exist_ok=True)
    font_dir = WORK / 'fonts_original'
    font_dir.mkdir(exist_ok=True)
    layout_dir = WORK / 'layouts_source'
    layout_dir.mkdir(exist_ok=True)
    for path in sorted(extracted.rglob('*')):
        if not path.is_file():
            continue
        entries.append({'member': str(path.relative_to(extracted)), 'bytes': path.stat().st_size, 'sha256': sha(path)})
        if path.suffix == '.resS':
            continue
        env = UnityPy.load(str(path))
        counts = Counter()
        for obj in env.objects:
            counts[obj.type.name] += 1
            record = {'file': str(path.relative_to(extracted)), 'path_id': obj.path_id, 'type': obj.type.name}
            if obj.type.name == 'Font':
                tree = obj.read_typetree()
                raw = bytes(tree.get('m_FontData', []))
                name = tree.get('m_Name', 'unnamed')
                record.update(name=name, data_bytes=len(raw), data_sha256=hashlib.sha256(raw).hexdigest())
                record['settings'] = {k: v for k, v in tree.items() if k not in {'m_FontData', 'm_CharacterRects', 'm_KerningValues', 'm_CharacterInfo'}}
                record['character_count'] = len(tree.get('m_CharacterRects', tree.get('m_CharacterInfo', [])))
                if raw:
                    target = font_dir / f'{path.name}_{obj.path_id}_{name}.ttf'
                    target.write_bytes(raw)
                    record['extracted_font'] = str(target)
                    try:
                        font = TTFont(BytesIO(raw))
                        record['font_names'] = {str(n): font['name'].getDebugName(n) for n in (1, 2, 4, 6)}
                        record['unicode_characters'] = len(font.getBestCmap() or {})
                        record['units_per_em'] = font['head'].unitsPerEm
                        record['weight'] = font['OS/2'].usWeightClass
                    except Exception as error:
                        record['font_parse_error'] = str(error)
                fonts.append(record)
                save(font_dir / f'{path.name}_{obj.path_id}_metadata.json', tree if not raw else {k: v for k, v in tree.items() if k != 'm_FontData'})
            elif obj.type.name == 'TextAsset':
                data = obj.read()
                raw = data.m_Script
                if isinstance(raw, str):
                    raw = raw.encode('utf-8', 'surrogateescape')
                record.update(name=data.m_Name, bytes=len(raw))
                if raw.startswith(b'\xff\xfe'):
                    (script_dir / f'{data.m_Name}.txt').write_text(raw[2:].decode('utf-16-le'), encoding='utf-8')
                    record['carrier'] = 'utf16le_script'
                else:
                    (layout_dir / f'{data.m_Name}.bin').write_bytes(raw)
                    record['carrier'] = 'binary_layout'
            elif obj.type.name in {'MonoBehaviour', 'MonoScript', 'GameObject'}:
                try:
                    record['tree'] = obj.read_typetree()
                except Exception as error:
                    record['tree_error'] = str(error)
            objects.append(record)
        print(path.name, dict(counts), flush=True)
    save(DURABLE / 'PSARC成员清单.json', entries)
    save(DURABLE / '原字体清单.json', fonts)
    save(WORK / 'unity_objects.json', objects)
    log(f"Unity资源盘点完成：PSARC共{len(entries)}个成员，实际Font对象{len(fonts)}个；UTF-16脚本{len(list(script_dir.glob('*.txt')))}个，二进制界面布局{len(list(layout_dir.glob('*.bin')))}个。原字体与消费者元数据已落盘。")
    for font in fonts:
        print(json.dumps(font, ensure_ascii=False), flush=True)
if __name__ == '__main__':
    main()
