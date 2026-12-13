# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
def _historical_source_entry():
    import re
    SRC = 'plain.bin'
    OUT = __import__('os').environ.get('PRETRANS_PATH_F23DD3494E08', 'input/Hoshi no Oujo Hikari no Tsubasa + Koi no Patissier.txt')
    data = open(SRC, 'rb').read()
    NAME_MARK = b'\x05\x80\x80\x80'
    OP = {'c0fe': '春日', 'c0ff': 'ひなた'}

    def repl(tok):
        out = bytearray()
        i = 0
        n = len(tok)
        while i < n:
            if tok[i:i + 4] == NAME_MARK and i + 6 <= n:
                op = tok[i + 4:i + 6].hex()
                nm = OP.get(op)
                if nm:
                    out += nm.encode('cp932')
                    i += 6
                    continue
                i += 6
                continue
            out.append(tok[i])
            i += 1
        return bytes(out)

    def jp(c):
        o = ord(c)
        return 12352 <= o <= 12543 or 19968 <= o <= 40959 or c in '、。」「…！？ー♪～（）・，．々〆〇０１２３４５６７８９'

    def bad(c):
        o = ord(c)
        return o == 65533 or 65377 <= o <= 65439 or 57344 <= o <= 63743 or (o < 32) or (127 <= o < 160)

    def coherent(s):
        if len(s) < 2:
            return False
        if any((bad(c) for c in s)):
            return False
        hira = sum((1 for c in s if 12353 <= ord(c) <= 12447))
        if hira < 1:
            return False
        if sum((1 for c in s if jp(c))) < len(s) * 0.7:
            return False
        run = mx = 0
        for c in s:
            if 19968 <= ord(c) <= 40959:
                run += 1
                mx = max(mx, run)
            else:
                run = 0
        if mx >= 6 and hira <= 1:
            return False
        return True
    lines = []
    for tok in data.split(b'\x00'):
        if len(tok) < 3:
            continue
        if all((32 <= b < 127 for b in tok)):
            continue
        t = repl(tok)
        try:
            s = t.decode('cp932')
        except Exception:
            s = t.decode('cp932', 'replace')
        if coherent(s):
            lines.append(s.strip('\u3000 '))
    print('候选行', len(lines))
    open(OUT, 'w', encoding='utf-8-sig', newline='\n').write('\n'.join(lines) + '\n')
    print('写出', OUT)
if __name__ == '__main__':
    import argparse
    _description = 'Historical source reference. Adapt explicit paths, dependencies and output handling before use; original entry is not invoked.'
    argparse.ArgumentParser(description=_description).parse_args()
    raise SystemExit(_description)
