# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    import sys, io
    T = open(__import__('os').environ.get('PRETRANS_PATH_99A4630435AF', 'input/chartable.bin'), 'rb').read().decode('utf-8')
    SRC = __import__('os').environ.get('PRETRANS_PATH_4AD2C1818F70', 'input/uma_text_2.bytes')

    def decode(body, start=16):
        """yield (byteoffset, char_or_special)"""
        out = []
        i = start
        n = len(body)
        while i < n:
            b = body[i]
            if b == 0:
                out.append((i, None))
                i += 1
            elif b < 128:
                out.append((i, T[b - 1]))
                i += 1
            else:
                code = body[i + 1] + 128 * (b - 129)
                idx = code + 127
                out.append((i, T[idx] if idx < len(T) else '�'))
                i += 2
        return out
    if __name__ == '__main__':
        d = open(SRC, 'rb').read()
        st = int(sys.argv[1], 0) if len(sys.argv) > 1 else 16
        ln = int(sys.argv[2], 0) if len(sys.argv) > 2 else 600
        res = decode(d, st)
        buf = []
        for off, ch in res:
            if off < st:
                continue
            if off > st + ln:
                break
            buf.append('⟦00⟧' if ch is None else ch)
        print(''.join(buf))
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
