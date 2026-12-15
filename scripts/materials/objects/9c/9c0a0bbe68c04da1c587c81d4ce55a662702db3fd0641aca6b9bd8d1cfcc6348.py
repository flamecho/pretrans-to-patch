"""Compact read-only checks of fonts, geometry, tables and native strings."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
from collections import Counter
import json
import re
import struct
from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from fontTools.ttLib import TTFont
from project import *
from make_preview import framework, font_image

def main():
    approval = load(REPORT / '当前字体预览状态.json')
    approval.update(approval='approved by user: 可以', build_authorized=True, approved_revision='v7_arpl_bold')
    save(REPORT / '字体预览确认记录.json', approval)
    progress('用户已确认v7加粗预览，采用文鼎PL简报宋及缺字专用思源宋体补齐方案；开始完整字库、补译与软换行制作，保留旧版成品。')
    typed = load(WORK / 'typed_resources.json')
    for label in ('original', 'baseline'):
        print('\nTABLES', label)
        for t in typed[label]['tables']:
            d = t['tree']
            print(d.get('m_Name'), t['id'], len(d.get('param', [])), repr(d.get('param', [])[:2]))
        print('BODY', label)
        for t in typed[label]['font_consumers']:
            if t['file'] == 'level7' and t['id'] in (739, 874, 885, 682, 806):
                print(t['id'], t.get('gameobject'), t['tree']['m_FontData'])
    env = framework(WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs/Data/data.unity3d')
    for o in env.objects:
        if o.assets_file.name == 'level7' and o.path_id == 476:
            print('BODY_RECT', o.read_typetree())
    _, fd, _, _ = font_image(framework(WORK / 'original/Data/data.unity3d'))
    primary = TTFont(ROOT / 'resources/fonts/文鼎PL简报宋/gbsn00lp.ttf').getBestCmap()
    fallback = TTFont(ROOT / 'resources/fonts/Kannagi_candidates_20261205/SourceHanSerifSC-Regular.otf').getBestCmap()
    unmapped = [g['index'] for g in fd['m_CharacterRects'] if g['index'] not in primary and g['index'] not in fallback]
    print('ORIGINAL_FONT_UNMAPPED', [(hex(n), chr(n)) for n in unmapped])
    literals = load(WORK / 'native/stringliteral.json')
    east = [r for r in literals if re.search('[\\u3040-\\u30ff\\u3400-\\u9fff]', r['value'])]
    save(WORK / 'native_east_asian_literals.json', east)
    print('NATIVE_LITERALS', len(east))
    for r in east:
        print(r['address'], repr(r['value']))
    md = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    flat = (WORK / 'original/main.flat').read_bytes()
    for name, start, end in [('EventTalk.SetMessage', 34435360, 34435904)]:
        text = '\n'.join((f'{i.address:x}: {i.mnemonic} {i.op_str}' for i in md.disasm(flat[start:end], start)))
        (WORK / f'{name}.asm').write_text(text, 'utf-8')
        print(name, text)
if __name__ == '__main__':
    main()
