"""HDL G 表探针：键族统计 + 分区自证 + 双指令（_1 追加 op）检测。"""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import collections
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dyc_extract import load_hdlg

def main():
    sc = sys.argv[1]
    ja = load_hdlg(os.path.join(sc, 'script_dialog_ja.hdlg'))
    en = load_hdlg(os.path.join(sc, 'script_dialog_en.hdlg'))
    print('count ja=%d en=%d' % (len(ja), len(en)))
    fam = collections.Counter()
    for k in en:
        if not k:
            fam['<none>'] += 1
            continue
        m = re.match('^([A-Za-z]+)', k)
        fam[m.group(1) if m else '?'] += 1
    print('families:', dict(fam))
    for fam_name in fam:
        idx = [i for i, k in enumerate(en) if k and k.startswith(fam_name)][:1]
        if idx:
            i = idx[0]
            print('  %-6s first idx=%d key=%r ja=%r' % (fam_name, i, en[i], (ja[i] or '')[:60]))
    suf = collections.Counter()
    for k in en:
        if k and k.startswith('TRANS_W'):
            suf[k.split('_')[-1]] += 1
    print('TRANS_W suffix:', dict(suf))
    tags = collections.Counter()
    for v in ja:
        for t in re.findall('<[^>]{1,20}>', v or ''):
            tags[t] += 1
    print('tags:', dict(tags.most_common(20)))
    print('max len:', max((len(v or '') for v in ja)))
    idxs = [i for i, k in enumerate(en) if k and k.startswith('TRANS_W')]
    print('TRANS_W idx range:', idxs[0], idxs[-1], 'contiguous:', idxs[-1] - idxs[0] + 1 == len(idxs))
if __name__ == '__main__':
    main()
