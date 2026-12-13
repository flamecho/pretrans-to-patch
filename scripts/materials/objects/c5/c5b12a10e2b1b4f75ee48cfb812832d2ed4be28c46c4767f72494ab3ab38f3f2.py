"""生成最终交付文件到 待提取/提取结果。
   dialogue.txt = 剧本正文（一次点击一行）+ 末尾合并用語辞典（一条一行）
"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_feb6c5f64b as _ptp_config
import sys, io, os, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract_sully as E
import extract_aux as A
SRC = os.path.join(HERE, 'out', 'STORY', 'SCRIPT')
SYSROOT = os.path.join(HERE, 'out', 'SYSTEM')
OUTDIR = _ptp_config.value('input_2ac0ef2d63')
os.makedirs(OUTDIR, exist_ok=True)
all_lines = []
per = collections.OrderedDict()
for num in sorted(set(E.STORY_FILES)):
    p = os.path.join(SRC, '%03d.DAT' % num)
    if not os.path.exists(p):
        continue
    skip = ((480000, 510000),) if num == 1000 else ()
    ls = [E.strip_tags(x).strip() for x in E.extract(p, skip)]
    ls = [x for x in ls if x and E.TEXTY.search(x)]
    per[num] = len(ls)
    all_lines.extend(ls)
dedup = []
for x in all_lines:
    if dedup and dedup[-1] == x:
        continue
    dedup.append(x)
names = A.glossary_names(SRC)
glines = A.glossary_lines(A.parse_dictionary(os.path.join(SYSROOT, 'DATABASE', 'dbDictionary.gbin'), names))
with io.open(os.path.join(OUTDIR, 'Sullyland Nursery Rhyme_用語辞典.txt'), 'w', encoding='utf-8-sig', newline='\n') as fh:
    for ln in glines:
        fh.write(ln + '\n')
dst = os.path.join(OUTDIR, 'Sullyland Nursery Rhyme_dialogue.txt')
with io.open(dst, 'w', encoding='utf-8-sig', newline='\n') as fh:
    for x in dedup:
        fh.write(x + '\n')
    for ln in glines:
        fh.write(ln + '\n')
print('OK %s' % dst)
print('dialogue=%d glossary=%d total=%d chars=%d files=%d' % (len(dedup), len(glines), len(dedup) + len(glines), sum((len(x) for x in dedup)) + sum((len(x) for x in glines)), len(per)))
