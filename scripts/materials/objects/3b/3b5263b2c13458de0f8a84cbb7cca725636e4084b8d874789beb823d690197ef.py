# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""[PC-JP]貴方の鳥籠（LiveMaker 3 / VF ver=102 / TpWord 102）驱动。

复用 `livemaker_extract.py` 的通用实现，本作增量只有两项：
  1. 系统菜单按结构区段剔除（标题 / エンドリスト / アルバム / おまけ 共 30 条「選択値」），
     证据＝各区段内的引擎资源串（スタート画面・エンドリスト.gal・スチル.gal・プレビューメニュー），
     详见解析报告 §选项；
  2. 玩家输入姓名 `名字`/`名前`（1357/1277 次 TWdOpeVar）落 ⟨名字⟩/⟨名前⟩ 占位，不猜填。

用法：
    python tools/katakago_extract.py --verify
    python tools/katakago_extract.py --out "<caller-supplied output>"
"""
import argparse
import sys
import livemaker_extract as L
SYSTEM_SPANS = [(46080, 51200), (2380800, 2381824), (3129344, 3141632), (3195648, 3196416)]
VAR_REPL = {'⟦VAR:名字⟧': '中西', '⟦VAR:名前⟧': '美奈'}
REPLAY_BLOCKS = {2382501, 2586492, 2754909, 2880673, 2996112, 3152306, 3197648}

def main():
    ap = argparse.ArgumentParser(description='[PC-JP]貴方の鳥籠 提取驱动')
    ap.add_argument('--exe', required=True)
    ap.add_argument('--out')
    ap.add_argument('--verify', action='store_true')
    a = ap.parse_args()
    L.DUAL_PAUSE = False
    L.SPLIT_LINE = False
    L.INLINE_PH = True
    L.OPT_SKIP['00000001.lsb'] = SYSTEM_SPANS
    _scan = L.scan_tpwords

    def scan_filtered(b, *a, **k):
        return [t for t in _scan(b, *a, **k) if t[0] not in REPLAY_BLOCKS]
    L.scan_tpwords = scan_filtered
    stats, lines = L.run(a.exe, None if a.verify else a.out)
    if not a.verify:
        path = a.out
        raw = open(path, 'rb').read()
        assert raw[:3] == b'\xef\xbb\xbf'
        body = raw[3:].decode('utf-8')
        for k, v in VAR_REPL.items():
            body = body.replace(k, v)
        with open(path, 'wb') as f:
            f.write(b'\xef\xbb\xbf' + body.encode('utf-8'))
        left = body.count('⟦')
        print('占位替换后残留 ⟦ 计数 = %d' % left)
        print('成品 %d 行 / %d 字' % (body.count('\n'), sum((len(x) for x in body.split('\n')))))
        assert left == 0
if __name__ == '__main__':
    main()
