# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""ユア・メモリーズオフ～Girl's Style～ (PSP-JP, ULJM05435, MAGES. 2008)
SCENE00.AFS → 全文本提取。

载体：CRI AFS 归档（203 entries），每 entry = 一个场景块。
块内：二进制表（含名字池/立绘表）+ **文本池（NUL 分段）**。

记录（＝一次点击 = 一行）的判定：
    段内含终止命令  %K（通常）/ %W（演出框）/ %V（演出框）
    尾部 %P / %N 只是「清屏 / 续行」差异，均属同一次点击
    %K%p  = 该框之后紧跟选项；选项串本身无任何控制码
    %N %n = 框内软换行（同一框的多行用 NUL 分段，须拼接）
其余命令：%FS/%FE（字体）%S0xx/%O0xx（样式）%LC/%LE（色）%t0xx（歌词时序）%CFxxxx（色）
          %D（数值）%s/%d（格式串，仅系统块）
名札内嵌在记录首部：【海】… 【俊一＃】…（＃=心の声，(声)/(ラ) 等变体）；按规范剥离。

用法： python tools/yourmo_extract.py [--afs <path>] [--out <txt>]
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
import struct, re, os, argparse
CMD_RE = re.compile('%(?:KP|KN|Kp|FE|FS|LE|LC|S0\\d\\d|O0\\d\\d|t\\d\\d\\d|CF[0-9A-Fa-f]{3,6}|T[12]|[KPNpDnsdWV])')
TERM_RE = re.compile('%[KWV]')
EXCLUDE_BLOCKS = {0: '选项总池（330 条，327 与内嵌选项重复）+ 名字池', 1: '空/表', 2: '章节跳转说明（系统 UI）', 3: '空', 4: '分支名表（共通３月１日『天そば』…）+ 调试（タイトルＮｏ／選択肢Ｎｏ）', 5: '字体表（%CF/%CE）', 6: '立绘调试菜单（キャラクター%p / 服装 / 顔 / ポーズ）', 7: '立绘调试菜单', 8: '表', 9: '空', 10: '空', 11: '空', 12: '空', 13: '表', 14: '全是【%s】占位，无正文', 15: '全是【%s】占位，无正文', 16: '好感度 debug 提示 + 选项 debug 一览（２月１２日の選択肢…）'}
EXCLUDE_LINES = _PretransRequiredProfile('PRETRANS_PROFILE_B516D90B5B63')
NAME_RE = re.compile('^【[^】]{0,40}】')
GOOD_RE = re.compile('・(?:好感度|恋度) ?\\+')
JP_RE = re.compile('[ぁ-んァ-ヶ一-龯]')
KANA_RE = re.compile('[ぁ-んァ-ヶー]')
FIXUPS = _PretransRequiredProfile('PRETRANS_PROFILE_682CF6C352C3')

def clean(raw, stats):
    """一条原始记录 → 纯文本（返回 None 则丢弃）"""
    if GOOD_RE.search(raw):
        stats['drop_goodwill'] += 1
        return None
    if any((57344 <= ord(c) <= 63743 for c in raw)):
        stats['drop_pua'] += 1
        return None
    t = CMD_RE.sub('', raw)
    t = NAME_RE.sub('', t.strip())
    t = t.replace('├┤', '――')
    t = t.strip().strip('\u3000').strip()
    return t or None

def keep_line(line):
    """框文本合法性：挡掉块尾二进制碎片，保留纯标点/全角/英文台词"""
    if re.search('[\\uff61-\\uff9f]', line):
        return False
    if re.search('[\\x00-\\x08\\x0b-\\x1f]', line):
        return False
    if JP_RE.search(line):
        return True
    if re.search('[…‥「」『』？！。、・―～]', line):
        return True
    if re.search('[\\uff01-\\uff60]', line):
        return True
    if len(line) >= 6 and ' ' in line:
        return True
    return False

def plausible(t):
    """续行段是否像正文（挡掉表区二进制碎片）"""
    if len(t) < 4 or len(KANA_RE.findall(t)) < 2:
        return False
    for c in t:
        o = ord(c)
        if 12352 <= o <= 12543 or 19968 <= o <= 40959 or 65281 <= o <= 65376:
            continue
        if c in '、。「」『』（）()…‥―‐−─～〜！？!?・：；♪☆★○●◎◇◆□■△▲▽▼※→←↑↓℃\u3000':
            continue
        if 32 <= o <= 126:
            continue
        return False
    return True

def extract(data, stats):
    n = struct.unpack('<I', data[4:8])[0]
    ents = [struct.unpack('<II', data[8 + 8 * i:16 + 8 * i]) for i in range(n)]
    lines = []
    for idx, (off, size) in enumerate(ents):
        if idx in EXCLUDE_BLOCKS:
            stats['skip_block'] += 1
            continue
        blk = data[off:off + size]
        segs, p = ([], 0)
        while p < len(blk):
            e = blk.find(b'\x00', p)
            if e < 0:
                e = len(blk)
            segs.append(blk[p:e])
            p = e + 1
        first = None
        for k, s in enumerate(segs):
            if TERM_RE.search(s.decode('cp932', 'replace')):
                first = k
                break
        if first is None:
            stats['skip_block'] += 1
            continue
        j, steps = (first - 1, 0)
        while j >= 0 and steps < 20:
            try:
                pt = segs[j].decode('cp932')
            except UnicodeDecodeError:
                break
            bare = CMD_RE.sub('', pt).strip().strip('\u3000').strip()
            if not bare:
                j -= 1
                steps += 1
                continue
            if JP_RE.search(bare) and len(bare) >= 4:
                first = j
                j -= 1
                steps += 1
                continue
            break
        buf = []
        pending_opt = False
        for k in range(first, len(segs)):
            seg = segs[k]
            if not seg:
                continue
            try:
                raw = seg.decode('cp932')
            except UnicodeDecodeError:
                stats['undecodable'] += 1
                continue
            if TERM_RE.search(raw) or (raw.rstrip().endswith('%N') and JP_RE.search(CMD_RE.sub('', raw))):
                pending_opt = raw.rstrip().endswith('%p')
                t = clean(raw, stats)
                if t:
                    buf.append(t)
                line = ''.join(buf).strip().strip('\u3000').strip()
                buf = []
                if line and line in EXCLUDE_LINES:
                    stats['drop_junk'] += 1
                elif line and keep_line(line):
                    lines.append(line)
                    stats['say'] += 1
                elif line:
                    stats['drop_junk'] += 1
                continue
                continue
            if pending_opt:
                if not JP_RE.search(raw):
                    continue
                t = clean(raw, stats)
                if not t or t.startswith('【'):
                    pending_opt = False
                    continue
                lines.append(t)
                stats['opt'] += 1
                continue
            t = clean(raw, stats)
            if t and plausible(t):
                buf.append(t)
                stats['cont'] += 1
    return [FIXUPS.get(l, l) for l in lines]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--afs', default=__import__('os').environ.get('PRETRANS_PATH_0D00854AF0CA', 'input/SCENE00.AFS'))
    ap.add_argument('--out', default=__import__('os').environ.get('PRETRANS_PATH_A53D074F0C77', 'input/ユア・メモリーズオフ_全文本.txt'))
    a = ap.parse_args()
    stats = dict(skip_block=0, undecodable=0, drop_goodwill=0, drop_pua=0, say=0, opt=0, cont=0, drop_junk=0)
    data = open(a.afs, 'rb').read()
    lines = extract(data, stats)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8-sig', newline='\n') as fh:
        fh.write('\n'.join(lines) + '\n')
    print('lines=%d  say=%d opt=%d cont_merged=%d' % (len(lines), stats['say'], stats['opt'], stats['cont']))
    print('dropped: goodwill=%d pua=%d junk=%d undecodable_seg=%d skipped_blocks=%d' % (stats['drop_goodwill'], stats['drop_pua'], stats['drop_junk'], stats['undecodable'], stats['skip_block']))
    print('out:', a.out)
if __name__ == '__main__':
    main()
