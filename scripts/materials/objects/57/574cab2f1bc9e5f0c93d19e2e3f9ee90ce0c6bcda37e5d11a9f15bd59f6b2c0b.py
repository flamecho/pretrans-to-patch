"""Emit the updated term-variable table: index / code / kana / kanji / description."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import sys, struct, io
sys.path.insert(0, _ptp_config.value('input_32d172acad'))
sys.path.insert(0, _ptp_config.value('input_253e4417f5'))
from cdarx import CDAR
import emit_v7 as E
from vtk import VTK
c = CDAR(_ptp_config.value('input_954833b0e9'))
d = c.data(1110)
offs = []
i = 2
while i + 1 < len(d):
    v = struct.unpack_from('<H', d, i)[0]
    if offs and v <= offs[-1]:
        break
    offs.append(v)
    i += 2
out = []
out.append('=== 遥かなる時空の中で Ultimate —— 剧本文本变量表（7e XX）===')
out.append('')
out.append('机制：剧本里 `7e <索引> <形态>` 三字节指令 = 插入第 <索引> 号术语；')
out.append('      形态字节永不显示。索引 0..145 对应下表，按五十音排序。')
out.append('      术语数据 = CDAR entry 1110（游戏内置「用語辞典」）。')
out.append('')
out.append('汉字列：★ = 该汉字形态在游戏数据中确证存在（脚本对白/说明里出现过），已用于替换；')
out.append('        假名 = 游戏数据中不存在该词的汉字形态（写作假名的难读词，如こころのかけら），保持假名。')
out.append('')
out.append('%4s %6s %-12s %-12s %s' % ('索引', '码', '读法', '显示', '说明'))
out.append('-' * 100)
n_kanji = 0
for k in range(len(offs)):
    a = offs[k]
    b = offs[k + 1] if k + 1 < len(offs) else len(d)
    s = E.decode(d[a:b])[0].replace('\n', '')
    head = E.VT[k]
    body = s[len(head):].lstrip(' ')
    kanji = VTK.get(k)
    if kanji:
        n_kanji += 1
        disp = '★' + kanji
    else:
        disp = head
    out.append('%4d   %02X   %-12s %-12s %s' % (k, k, head, disp, body[:60]))
out.append('')
out.append('共 %d 条；其中 %d 条已替换为汉字，%d 条保持假名。' % (len(offs), n_kanji, len(offs) - n_kanji))
out.append('')
out.append('--- 保持假名的 %d 条（游戏数据中无该汉字形态）---' % (len(offs) - n_kanji))
for k in range(len(offs)):
    if k not in VTK:
        out.append('  0x%02X  %s' % (k, E.VT[k]))
with io.open(_ptp_config.value('input_105e4fb7f2'), 'w', encoding='utf-8-sig', newline='\n') as f:
    f.write('\n'.join(out) + '\n')
print('entries:', len(offs), 'kanji:', n_kanji, 'kana:', len(offs) - n_kanji)
print('written 待提取/提取结果/遥かUltimate_变量表.txt')
