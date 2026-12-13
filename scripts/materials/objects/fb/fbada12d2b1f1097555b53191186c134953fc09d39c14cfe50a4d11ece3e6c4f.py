# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    """仁義なき乙女 (CRPT type 3) 解密 —— 复用 tsundere 的 LCG 表/散列/scatter 核心，逐块 seed 复原。"""
    import sys, os, re
    sys.path.insert(0, __import__('os').environ.get('PRETRANS_PATH_8F16140D7E2B', 'input/tools'))
    import numpy as np
    from tsundere_extract import decrypt_block, score_block
    SRC = __import__('os').environ.get('PRETRANS_PATH_63C0D748431E', 'input/仁義なき乙女.sce')
    OUT = __import__('os').environ.get('PRETRANS_PATH_D25CB8CF7144', 'work')
    if len(sys.argv) > 1:
        SRC = sys.argv[1]
    if len(sys.argv) > 2:
        OUT = sys.argv[2]

    def main():
        data = open(SRC, 'rb').read()
        assert data[:4] == b'CRPT'
        pay = data[32:]
        NB = len(pay) // 1024
        blocks = np.frombuffer(pay[:NB * 1024], dtype=np.uint8).reshape(NB, 1024)
        dec = []
        scores = []
        for bi in range(NB):
            base = decrypt_block(bytes(blocks[bi]))
            k, sc = score_block(np.frombuffer(base, dtype=np.uint8))
            dec.append(bytes((c ^ k for c in base)))
            scores.append(sc)
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, 'full.bin'), 'wb').write(b''.join(dec))
        txt = b'\x00'.join((d for d, s in zip(dec, scores) if s >= 150))
        open(os.path.join(OUT, 'textblocks.bin'), 'wb').write(txt)
        hi = sum((1 for s in scores if s >= 150))
        print('NB=%d text_blocks=%d head=%s' % (NB, hi, b''.join(dec)[:32].hex(' ')))
        print('score distribution min/max=%d/%d' % (min(scores), max(scores)))
    if __name__ == '__main__':
        main()
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
