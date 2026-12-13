# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""ネオ アンジェリーク 天使の涙  (PSV-JP, PCSG01068, Otomate / Idea Factory)  全文本提取

容器链
------
  NoNpDrm zip(PCSG01068 目录) -> psvpfsparser -i <PCSG01068> -o dec -z <zRIF> -f cma.henkaku.xyz
    -> Data/CORE.DAT / Data/DATA.PAK  均为 zip
    -> DATA.PAK = 527 个「单文件 zip」顺序串联(每块 512B 对齐；7z 只认第一个)
    -> Data/CORE.DAT = 单文件 zip -> CORE.DAT_
    -> 内层 `DAT ` 归档: [u32 count] + count × (name[0x20] + u32 size + u32 offset) + 数据区

与 学園K V Edition(同引擎, engines/dat-pak-scd.md) 的差异
------------------------------------------------------------
  * 名札不走 char_id，而是「记录内的 <u16 len> + "名前"」→ 名札串形如 `"レイン"` / `""` / `"&"`
  * 主角名宏: `&` = 名(默认 アンジェリーク) / `#` = 愛称(默认 アンジェ)；`%`(姓 セリーヌ) 正文未用
  * 无 DICT.BIN(用語辞典)；CORE 内为 QUOTE.BIN(无文本，非载体)
  * 追加载体: DATA.PAK 内 50 个 LT*.txt = 角色書簡(沙龙信件功能) / CORE 内 STORYFLOW.BIN = 章題

SCD 记录(UTF-8)
--------------
  记录头 = ff ff ff ff <u16 seq> <u16 kind>
  文本   = `02 00 2d 31 <u16 name_len> <name> <u16 text_len> <text>`
           name = `"..."`(名札) / `""`(旁白无名) / `"&"`(主角)
  選択肢 = `61 00 14 00 <u32 scene_id> <u32 idx> ...` -> CHOICE.BIN[(scene_id, idx)]
  行内   = `\\` 框内软换行(合并) ; `\\`+TAB 换行+缩进 ; 全角空格 U+3000 = 原文保留

用法
----
  python tools/neoangelique_extract.py \\
      --pak <caller-work-directory>/dec/Data/DATA.PAK --core <caller-work-directory>/dec/Data/CORE.DAT \\
      --out "<caller-supplied output> アンジェリーク 天使の涙_全文本.txt" \\
      [--given アンジェリーク --nick アンジェ] [--no-letters] [--no-titles]
r"""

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
import sys, os, re, struct, argparse, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gakuenk_extract as G
LABEL = re.compile('^"([^"]*)"$')
U8RUN = re.compile(b'(?:[\\xe3-\\xe9\\xef\\xf0][\\x80-\\xbf]{2,3})+')

def _ctls_ok(s):
    """允许 `\\`+控制字节(0x08 / 0x09) 的换行参数；其余控制字节=误命中。
    本作框内软换行有 3 形：`\\`(后接文字) / `\\`+0x08 / `\\`+0x09(TAB)。
    gakuenk.scan_strings 会因「含控制符」整条丢弃，导致静默漏收 40% 正文(实测 14141 条)。"""
    for k, c in enumerate(s):
        if ord(c) < 32 and c != '\n':
            if k == 0 or s[k - 1] != '\\':
                return False
    return True

def scan_strings(b, minlen=2, maxlen=6000):
    """同 gakuenk.scan_strings，但用 _ctls_ok 放宽 `\\`+控制字节。"""
    res, i, n = ([], 0, len(b))
    while i + 4 < n:
        L = b[i] | b[i + 1] << 8
        if minlen <= L <= maxlen and i + 2 + L <= n:
            try:
                s = b[i + 2:i + 2 + L].decode('utf-8')
            except UnicodeDecodeError:
                i += 1
                continue
            s = s.rstrip('\x00')
            if s and _ctls_ok(s):
                res.append((i, s))
                i += 2 + L
                while i < n and b[i] == 0:
                    i += 1
                continue
        i += 1
    return res

def is_label(s):
    m = LABEL.match(s)
    return bool(m) and len(m.group(1)) <= 16

def clean(s, given, nick):
    s = s.replace('\\', '')
    s = ''.join((c for c in s if ord(c) >= 32))
    s = s.replace('&', given).replace('#', nick)
    s = s.strip()
    return TEXT_FIX.get(s, s)

def blank_like(x):
    return x.strip() == ''
TEXT_FIX = _PretransRequiredProfile('PRETRANS_PROFILE_28729DA7C2EC')

def scd_lines(blob, choices, given, nick):
    ev = [('text', o, s) for o, s in scan_strings(blob) if not is_label(s) and G.JP.search(s)]
    for o, sid, idx in G.scan_choices(blob):
        if (sid, idx) in choices:
            ev.append(('opt', o, list(choices[sid, idx])))
    ev.sort(key=lambda t: t[1])
    out, n_opt = ([], 0)
    for kind, _o, payload in ev:
        if kind == 'opt':
            for o in payload:
                o = clean(o, given, nick)
                if not blank_like(o):
                    out.append(o)
                    n_opt += 1
        else:
            t = clean(payload, given, nick)
            if not blank_like(t):
                out.append(t)
    return (out, n_opt)

def letters_lines(lt, given, nick):
    """LT*.txt = 角色書簡；整封并作一行（去 CR/LF 与空行）"""
    out = []
    for name in sorted(lt):
        txt = lt[name].decode('utf-8', 'replace')
        one = txt.replace('\r', '').replace('\n', '')
        one = clean(one, given, nick)
        if not blank_like(one):
            out.append(one)
    return out

def storyflow_lines(sf, given, nick):
    """STORYFLOW.BIN = 章題/事件名（UTF-8 游程扫描：名称前无 NUL 分隔，紧跟二进制字段）"""
    out = []
    for m in U8RUN.finditer(sf):
        try:
            s = m.group().decode('utf-8')
        except UnicodeDecodeError:
            continue
        if len(s) >= 2 and G.JP.search(s) and (not any((ord(c) < 32 for c in s))):
            out.append(clean(s, given, nick))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pak', default=__import__('os').environ.get('PRETRANS_PATH_5059433B0FC9', 'input/DATA.PAK'))
    ap.add_argument('--core', default=__import__('os').environ.get('PRETRANS_PATH_94968497C7C6', 'input/CORE.DAT'))
    ap.add_argument('--out', default=__import__('os').environ.get('PRETRANS_PATH_6AB6953690D4', 'input/[PSV-JP]ネオ アンジェリーク 天使の涙_全文本.txt'))
    ap.add_argument('--given', default='アンジェリーク')
    ap.add_argument('--nick', default='アンジェ')
    ap.add_argument('--no-letters', action='store_true')
    ap.add_argument('--no-titles', action='store_true')
    args = ap.parse_args()
    scds, lt = ([], {})
    for _, blob in G._iter_single_zips(open(args.pak, 'rb').read()):
        for iname, sub in G.dat_entries(blob):
            if iname.endswith('.SCD'):
                scds.append((iname, sub))
            elif iname.endswith('.txt'):
                lt[iname] = sub
    scds.sort()
    core = {}
    for _, blob in G._iter_single_zips(open(args.core, 'rb').read()):
        for nm, sub in G.dat_entries(blob):
            core.setdefault(nm, sub)
    choices = G.parse_choices(core['CHOICE.BIN']) if 'CHOICE.BIN' in core else {}
    per_file, matched, n_opt = ({}, set(), 0)
    for iname, blob in scds:
        ls, n_o = scd_lines(blob, choices, args.given, args.nick)
        per_file[iname] = ls
        n_opt += n_o
        for _o, sid, idx in G.scan_choices(blob):
            matched.add((sid, idx))
    unmatched = [(s, i) for s, i in sorted(choices) if (s, i) not in matched]
    tail = []
    for sid, idx in unmatched:
        opts = [clean(o, args.given, args.nick) for o in choices[sid, idx] if not blank_like(clean(o, args.given, args.nick))]
        fn = next((f'{sid:0{d}}.SCD' for d in (6, 7) if f'{sid:0{d}}.SCD' in per_file), None)
        per_file[fn].extend(opts) if fn else tail.extend(opts)
        n_opt += len(opts)
    lines = [l for iname in sorted(per_file) for l in per_file[iname]] + tail
    n_text = len(lines) - n_opt
    L, T = ([], [])
    if not args.no_letters:
        L = letters_lines(lt, args.given, args.nick)
        lines += L
    if not args.no_titles and 'STORYFLOW.BIN' in core:
        T = storyflow_lines(core['STORYFLOW.BIN'], args.given, args.nick)
        lines += T
    lines = [l for l in lines if not blank_like(l)]
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print(f'SCD={len(scds)}  選択肢ブロック={len(choices)}  (内联命中 {len(matched)}, 置场景末 {len(unmatched)})', file=sys.stderr)
    print(f'正文行={n_text}  选项行={n_opt}  書簡={len(L)}  章題={len(T)}  合计={len(lines)}', file=sys.stderr)
    print('wrote', args.out, file=sys.stderr)
if __name__ == '__main__':
    main()
