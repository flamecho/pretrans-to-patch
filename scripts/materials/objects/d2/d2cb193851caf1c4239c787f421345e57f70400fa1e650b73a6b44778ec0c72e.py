# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""カエル畑DEつかまえて☆彡 (NS-JP, TAKUYO) text extract.

Chain: XCI -> secure HFS0 -> program NCA (Standard crypto, gamecard) -> RomFS
       -> SCRDATA1.BIN/.ARC (LSDARC V.100, all isPacked=0) + SCR 2.00 disasm -> lines.

Line rules (skill pretrans-extractor section 0):
  0x5a  message box text              -> one click = one line
  0xfc  message box text with %s      -> %s <- name slots (surname/given/nick)
  0xf0  chapter title card (扉文)     -> displayed
  0x5c  choices                       -> "text ,FLAG" ; text = before last ASCII comma
  in-string: \\n = in-box line break (merge) ; \\c = control code (drop)
"""

class _PretransRequiredProfile:
    """Lazy caller-owned literal/JSON profile; no file access during import."""

    def __init__(self, variable):
        self.variable = variable
        self.value = None

    def _load(self):
        if self.value is None:
            import os, json, ast
            path = os.environ.get(self.variable)
            if not path:
                raise ValueError('Provide caller-owned profile path in ' + self.variable)
            with open(path, 'r', encoding='utf-8') as handle:
                text = handle.read()
            self.value = json.loads(text) if path.lower().endswith('.json') else ast.literal_eval(text)
        return self.value

    def __getitem__(self, key):
        return self._load()[key]

    def __iter__(self):
        return iter(self._load())

    def __len__(self):
        return len(self._load())

    def __contains__(self, key):
        return key in self._load()

    def get(self, *args):
        return self._load().get(*args)

    def items(self):
        return self._load().items()

    def keys(self):
        return self._load().keys()

    def values(self):
        return self._load().values()
import os
import re
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _lib import gss_lsdarc as L
from _lib import himehibi_disasm as D
NAME_SLOTS = {'1802': '菅野', '0c02': '風羽', 'f405': 'スガ'}
NAME_MACROS = {'@GameLast': NAME_SLOTS['1802']}
RE_NAME_MACRO = re.compile('|'.join((re.escape(k) for k in NAME_MACROS)))
TEXT_PATCH = _PretransRequiredProfile('PRETRANS_PROFILE_3E3B347D76F2')
CALL_OPS = {30}
MSG_OPS = {90, 252}
TITLE_OP = 240
OPT_OP = 92
EXCLUDE = set('AUTOEXEC INIT PRG_BG PRG_EFFECT PRG_NAME PRG_PLATE PRG_ROUTE PRG_STAND\nPRG_THREAD RELOAD SELECT2 MINI_HOU MINI_GOMI MINI_KINOKO'.split())
EXTRA_ORDER = ['KAKEAI_HAM01', 'KAKEAI_HAM02', 'KAKEAI_HIR01', 'KAKEAI_HIR02', 'KAKEAI_KUG01', 'KAKEAI_KUG02', 'KAKEAI_MAI01', 'KAKEAI_MAI02', 'KAKEAI_NIR02', 'KAKEAI_NOR01', 'KAKEAI_TOG01', 'KAKEAI_TOG02', 'SP_DORAMA01', 'SP_DORAMA02', 'SP_DORAMA03', 'SP_DORAMA04', 'SP_DORAMA05', 'SP_DORAMA06', 'SP_DORAMA07', 'SP_DORAMA08', 'SP_DORAMA09', 'SP_DORAMA10']
RE_NL = re.compile('\\\\n')
RE_CTRL = re.compile('\\\\[a-zA-Z]')

def clean(s):
    s = RE_NL.sub('', s)
    s = RE_CTRL.sub('', s)
    s = RE_NAME_MACRO.sub(lambda m: NAME_MACROS[m.group()], s)
    s = s.strip().strip('\u3000').strip()
    return TEXT_PATCH.get(s, s)

def subst(s, ops):
    it = iter([NAME_SLOTS.get(v, '') for t, v in ops[1:] if t == 6])
    return re.sub('%s', lambda m: next(it, ''), s)

def lines_of(name, scripts, stats):
    res, err = D.disasm(scripts[name])
    if err:
        raise RuntimeError('%s disasm error %r' % (name, err))
    for off, op, size, ident, ops in res:
        ss = [v for t, v in ops if t == 3]
        if op in MSG_OPS and ss:
            txt = clean(subst(ss[0], ops) if op == 252 else ss[0])
            if txt:
                stats[op] = stats.get(op, 0) + 1
                yield txt
        elif op == TITLE_OP and ss:
            txt = clean(ss[0])
            if txt:
                stats[op] = stats.get(op, 0) + 1
                yield txt
        elif op == OPT_OP:
            for s in ss:
                txt = clean(s.rsplit(',', 1)[0] if ',' in s else s)
                if txt:
                    stats[op] = stats.get(op, 0) + 1
                    yield txt

def _canon(n, scripts, lower):
    n = n.strip()
    if n.lower().endswith('.scr'):
        n = n[:-4]
    return lower.get(n.lower(), n)

def build_order(scripts):
    lower = {k.lower(): k for k in scripts}

    def calls(name):
        res, _ = D.disasm(scripts[name])
        out = []
        for off, op, size, ident, ops in res:
            if op in CALL_OPS:
                ss = [v for t, v in ops if t == 3]
                if ss:
                    out.append(_canon(ss[0], scripts, lower))
        return out
    order, seen = ([], set())

    def rec(n):
        if n in seen or n not in scripts:
            return
        seen.add(n)
        order.append(n)
        for c in calls(n):
            rec(c)
    rec('AUTOEXEC')
    story = [n for n in order if n not in EXCLUDE]
    for e in EXTRA_ORDER:
        if e in scripts and e not in story:
            story.append(e)
    return (story, seen, order)

def main():
    romfs = sys.argv[1] if len(sys.argv) > 1 else __import__('os').environ.get('PRETRANS_PATH_B8A450DDE455', 'work')
    out = sys.argv[2] if len(sys.argv) > 2 else __import__('os').environ.get('PRETRANS_PATH_65D6C46967C0', 'input/カエル畑DEつかまえて☆彡_全文本.txt')
    ents, arc = L.load(os.path.join(romfs, 'SCRDATA1.BIN'), os.path.join(romfs, 'SCRDATA1.ARC'))
    scripts = {e['name']: L.unpack_entry(arc, e) for e in ents}
    order, seen, raw = build_order(scripts)
    stats = {}
    lines = []
    for name in order:
        lines.extend(lines_of(name, scripts, stats))
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        for l in lines:
            f.write(l + '\n')
    print('scripts: total=%d reached=%d in-order=%d' % (len(scripts), len(seen), len(order)))
    print('lines: total=%d  by-op=%s' % (len(lines), {hex(k): v for k, v in sorted(stats.items())}))
    print('wrote', out)
if __name__ == '__main__':
    main()
