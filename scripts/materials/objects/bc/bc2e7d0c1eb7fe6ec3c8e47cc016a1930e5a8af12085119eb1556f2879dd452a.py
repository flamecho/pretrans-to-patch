# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""Extract all displayed text from étude prologue 〜揺れ動く心のかたち〜 Portable
(PSP, ULJM-05252, Takuyo ｇss engine: LSDARC V.100 + 'SCR 2.00').

Same family as ひめひび -Princess Days- / Cafe Cuillere (see tools/himehibi_*.py).

Container : PSP_GAME/USRDIR/SCRDATA.BIN  (LSDARC V.100 index, 683 scripts, all isPacked=0)
            PSP_GAME/USRDIR/SCRDATA.ARC  (payload)
EBOOT     : PSP_GAME/SYSDIR/BOOT.BIN is a PLAIN ELF ( = decrypted EBOOT.BIN ), and holds the
            engine's map-event script table (507 NUL-padded CP932 names, 4-byte aligned,
            starting at 0x6edf8 right after the 'GET_SCRIPT_NAME' native-function name).

Text-bearing opcodes (identical semantics to ひめひび/Cafe Cuillere):
  0x5a  message box text          -> one click = one line
  0x5c  choices                   -> (u32 count, "text,FLAG", ...) ; text = before last ASCII ','
Excluded: 0xfd (slot assign: 0c02 = name plate, 5003 = background image, ...),
          0x3c/0x3d (SE/BGM), 0x3b/0x107/0x10c/0x146 (images/format paths),
          0x1d/0x1e (script calls), 0x25/0x22/0x21/0x23/0x36/... (variables/flags/flow)
No %s / no ruby / no rename macro: the two protagonists (郡司\u3000達也 / 佐伯\u3000瞳) are
fixed, established characters -> names are written literally in the scripts.
"""
import sys, os, re, io
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'tools'))
from _lib.himehibi_lsdarc import read_index
from _lib.himehibi_disasm import disasm
GAMEDIR = os.environ.get('ETUDE_DIR', os.path.join(HERE, '..', __import__('os').environ.get('PRETRANS_PATH_FF7E3495F255', 'work'), 'iso', 'PSP_GAME'))
ISO = os.path.join(GAMEDIR, 'USRDIR')
BOOT = os.path.join(GAMEDIR, 'SYSDIR', 'BOOT.BIN')
BOOT_TABLE_OFF = 454136
NAME_RE = re.compile('^[A-Za-z0-9_\\u3000-\\u30ff\\u4e00-\\u9fff]{1,40}$')
EXCLUDE = {'AUTOEXEC', 'INIT', 'INITFLG', 'MAIN', 'PRG_BG', 'PRG_DEBUG_NOMAL', 'PRG_DEBUG_VOICE', 'PRG_DEBUG_GRAPH', 'PRG_MAP', 'PRG_OPENING', 'PRG_ENDING', 'PRG_NAME', 'PRG_STAND', 'PRG_DATE', 'RELOAD', 'YURASHI', 'RUNBLE', 'SELECT', 'SELECT2'}
RE_LINEBREAK = re.compile('\\\\n')
RE_CTRL = re.compile('\\\\[a-zA-Z]')
RE_AT = re.compile('@[a-zA-Z]')
RE_HASH = re.compile('#[A-Za-z0-9]+#')
PUNCT_FIX = {'､': '、'}
TEXT_PATCH = {'（……真田君？\u3000どうしたんだろう……)': '（……真田君？\u3000どうしたんだろう……）', '（……あ、クレーンゲーム、新しいの入ったんだ)」': '（……あ、クレーンゲーム、新しいの入ったんだ）'}

def clean(s):
    s = RE_LINEBREAK.sub('', s)
    s = RE_CTRL.sub('', s)
    s = RE_AT.sub('', s)
    s = RE_HASH.sub('', s)
    for a, b in PUNCT_FIX.items():
        s = s.replace(a, b)
    s = s.strip().strip('\u3000').strip()
    return TEXT_PATCH.get(s, s)

def load():
    ents, _ = read_index(os.path.join(ISO, 'SCRDATA.BIN'))
    d = open(os.path.join(ISO, 'SCRDATA.ARC'), 'rb').read()
    scripts = {e['name']: d[e['off']:e['off'] + e['usz']] for e in ents}
    return ([e['name'] for e in ents], scripts)

def boot_table():
    """The engine's map-event script table inside the plain-ELF BOOT.BIN."""
    d = open(BOOT, 'rb').read()
    p, out = (BOOT_TABLE_OFF, [])
    while p < len(d):
        e = d.find(b'\x00', p)
        if e < 0:
            break
        s = d[p:e].decode('cp932', 'replace')
        if not NAME_RE.match(s):
            break
        ne = d.find(b'\x00', p + (e - p + 1 + 3) // 4 * 4)
        if ne < 0 or not NAME_RE.match(d[p + (e - p + 1 + 3) // 4 * 4:ne].decode('cp932', 'replace')):
            break
        out.append(s)
        p += (e - p + 1 + 3) // 4 * 4
    return out

def calls(name, scripts, ops_set=(29, 30)):
    """0x1e / 0x1d call targets, in source order."""
    res, _ = disasm(scripts[name])
    out = []
    for off, op, size, ident, ops in res:
        if op in ops_set:
            ss = [v for t, v in ops if t == 3]
            if ss:
                out.append(ss[0])
    return out

def build_order(names, scripts):
    idx = {n.upper(): n for n in names}
    emitted, order = (set(), [])

    def add(n):
        k = n.upper()
        real = idx.get(k[:-4] if k.endswith('.SCR') else k)
        if not real or real.upper() in EXCLUDE or real.upper() in emitted:
            return
        emitted.add(real.upper())
        order.append(real)
    for n in calls('PRG_OPENING', scripts):
        add(n)
    for n in boot_table():
        add(n)
    for n in calls('PRG_ENDING', scripts):
        add(n)
    add('PRG_MESS')
    for n in names:
        add(n)
    return order

def script_lines(name, scripts):
    res, _ = disasm(scripts[name])
    for off, op, size, ident, ops in res:
        if op == 90:
            for t, v in ops:
                if t == 3:
                    yield clean(v)
        elif op == 92:
            ss = [v for t, v in ops if t == 3]
            first = ops[0] if ops else None
            if first and first[0] == 1 and re.fullmatch('[0-9a-f]{8}', first[1]) and (int(first[1], 16) == len(ss)):
                pass
            for s in ss:
                txt = s.rsplit(',', 1)[0] if ',' in s else s
                txt = clean(txt)
                if txt:
                    yield txt
if __name__ == '__main__':
    names, scripts = load()
    raw = []
    for n in scripts:
        res, _ = disasm(scripts[n])
        for off, op, size, ident, ops in res:
            if op == 90:
                raw += [v for t, v in ops if t == 3]
    for k in TEXT_PATCH:
        c = sum((1 for s in raw if k in s))
        assert c == 1, f'TEXT_PATCH key occurs {c}x: {k!r}'
    order = build_order(names, scripts)
    outfile = sys.argv[1] if len(sys.argv) > 1 else None
    lines, per = ([], [])
    for n in order:
        c = 0
        for t in script_lines(n, scripts):
            lines.append(t)
            c += 1
        per.append((n, c))
    print(f'# {len(order)} scripts, {len(lines)} lines')
    if outfile:
        os.makedirs(os.path.dirname(outfile), exist_ok=True)
        with io.open(outfile, 'w', encoding='utf-8-sig', newline='\n') as f:
            for l in lines:
                f.write(l + '\n')
        with io.open(outfile + '.scripts.txt', 'w', encoding='utf-8') as f:
            for n, c in per:
                f.write(f'{n}\t{c}\n')
        print('# wrote', outfile)
    else:
        for l in lines[:40]:
            print(l)
