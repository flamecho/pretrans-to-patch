"""CAGE 系列 6 部：nscript.dat -> 成品（BOM/LF）+ 引号最小归一化"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_e4007157ff as _ptp_config
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract_ns import decode, extract, clean
GAMES = [('zero', '_src_cagezero/[JP]CAGE-ZERO-/nscript.dat', '[JP]CAGE-ZERO-.txt'), ('fool', '_src_cagefool/[JP]CAGE-FOOL-/nscript.dat', '[JP]CAGE-FOOL-.txt'), ('school', '_src_cageschool/nscript.dat', '[JP]CAGE-SCHOOL- ver 2.00.txt'), ('another', '_src_cageanother/[JP]CAGE-ANOTHER-/nscript.dat', '[JP]CAGE-ANOTHER-.txt'), ('open', '_src_cageopen/[JP]CAGE-OPEN-/patch/cageopen130/nscript.dat', '[JP]CAGE-OPEN-.txt'), ('close', '_src_cageclose/[JP]CAGE-CLOSE-/nscript.dat', '[JP]CAGE-CLOSE-.txt')]

def fixq(l):
    for _ in range(3):
        if l.count('「') == l.count('」') and l.count('『') == l.count('』'):
            return l
        if l.endswith('」') and l.count('『') > l.count('』'):
            l = l[:-1] + '』'
        elif l.endswith('」') and l.count('「') == 0 and (l.count('『') == 0):
            l = '「' + l
        else:
            return l
    return l
if __name__ == '__main__':
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for slug, src, dst in GAMES:
        out, nm, nc = extract(decode(os.path.join(root, src)))
        out = [fixq(x) for x in clean(out)]
        open(os.path.join(root, _ptp_config.value('input_0ed26952f4'), slug + '.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
        open(os.path.join(root, '提取结果', dst), 'w', encoding='utf-8-sig', newline='\n').write('\n'.join(out) + '\n')
        print('%-8s lines=%6d merged=%5d cmd=%6d' % (slug, len(out), nm, nc))
