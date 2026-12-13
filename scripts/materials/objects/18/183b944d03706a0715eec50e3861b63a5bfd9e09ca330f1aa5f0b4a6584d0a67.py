# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""RATW 提取：分离式 VF（game.ext 目录 + game.dat 数据）→ 复用 livemaker_extract 多脚本管线。

用法：python ratw_extract.py [--verify]
双版判据：PAUSE 事件 = 同框「继续」点击（引擎书 §4 L0）⇒ --dual-pause 段行＋合并行。
"""
import sys, zlib, argparse
from pathlib import Path
sys.path.insert(0, __import__('os').environ.get('PRETRANS_PATH_604CD7317E62', 'input/tools'))
import livemaker_extract as lm
SRC = Path(__import__('os').environ.get('PRETRANS_PATH_663F7B5A6BE6', 'work'))
OUT = Path(__import__('os').environ.get('PRETRANS_PATH_0D00FE5F35C2', 'input/[JP]Round Around the World.txt'))

class SplitArc:
    """game.ext = VF 目录（offsets 相对 game.dat）；trailer 全零。

    目录里每个成员有 `/name` 与 `name` 两条（字节相同，仅 7B 例外且无正文）⇒ 归一化为无斜杠名。
    """

    def __init__(self):
        self.dir = lm.VFArchive((SRC / 'game.ext').read_bytes())
        self.dat = (SRC / 'game.dat').read_bytes()
        assert self.dir.offsets[0] == 0 and self.dir.offsets[-1] == len(self.dat)
        assert not any(self.dir.encflags)
        self.ver = self.dir.ver
        self.count = self.dir.count
        self.dir_end = self.dir.dir_end
        self.offsets = self.dir.offsets
        self.names = [n.lstrip('/\\') for n in self.dir.names]
        self.index = {}
        for i, n in enumerate(self.names):
            self.index.setdefault(n, i)

    def check(self):
        errs = []
        if self.offsets[0] != 0:
            errs.append('首项 offset != 0')
        if self.offsets[-1] != len(self.dat):
            errs.append('末项 offset != game.dat 长度')
        if any((self.offsets[i] > self.offsets[i + 1] for i in range(self.count))):
            errs.append('offsets 非单调')
        return errs

    def read(self, name):
        i = self.index[name]
        raw = self.dat[self.offsets[i]:self.offsets[i + 1]]
        return zlib.decompress(raw) if self.dir.ctypes[i] == 0 else raw

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--verify', action='store_true')
    a = ap.parse_args()
    lm.DUAL_PAUSE = True
    lm.OPT_SKIP = {'00000003.lsb': ((7168, 7680), (16640, 17152))}
    arc = SplitArc()
    lm.load = lambda exe: arc
    _refs = lm.refs_of
    lm.refs_of = lambda b: [(o, t) for o, t in _refs(b) if t in arc.index]
    lm.run(str(SRC / 'RATW.exe'), None if a.verify else str(OUT))
if __name__ == '__main__':
    main()
