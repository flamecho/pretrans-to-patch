# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
"""レッドベルの慟哭 正文提取（成品生成）。

★ 与 ネオンクラッシュ 同构（2026-10-26 实证）：
  `CMsg.Text.value` = `作者号,语音资源名,语音变体名`（如 `6,@06_0198,@06_0198z`、`0,EV37_0101,moge`），
  **不含正文**；真日文正文 = 该 CMsg 前面连续的 `CommentScriptLine.commentText`，按序直接拼接。

输入是 W1 dump 的 Script 原始对象字节（`<caller-work-directory>/nani/*.bin`，无 typetree 也能解）：
  16B m_GameObject | 4B m_Enabled | 12B m_Script | string m_Name
  u32 行数 n，随后 n×8B {rid u32, u32 0}
  i32 ver=2 | i32 refCount
  每个 ref：u32 rid, u32 0, string 类名, string ns, string asm, 然后**直接**跟数据（无 dataSize）
    CommentScriptLine : u32 lineIndex, string lineHash, string commentText
    CommandScriptLine : u32 lineIndex, string lineHash, u32 目标rid → 指向 CMsg
    EmptyScriptLine   : u32 lineIndex, string lineHash

用法: python tools/redbell_dialog.py <nani目录> <all.tsv> [--final 成品.txt]
"""
import argparse
import glob
import os
import re
import struct
JP = re.compile('[\u3040-ヿ一-鿿]')
INLINE_CODE = re.compile('[a-z]\\d{2}[a-z]\\d+(_[a-z0-9]+)?')
NAME_TAG = re.compile('^[^\\s。、！？…「」『』（）?!：:]{1,16}(?=「|（|『)')
PART_END = re.compile('(は|が|を|に|で|と|も|の|へ|や|から|まで|より|て|ば|る|た|だ)$')
CLASSES = ('CommentScriptLine', 'CommandScriptLine', 'EmptyScriptLine', 'LabelScriptLine', 'CMsg')
SKIP_HEAD = ('◆', '◇', '＝', '=', '■', '●', '＊', '*', '※')
SKIP_WORD = ('話者名', '演技', 'BGM', 'SE：', 'SE:', '登場人物', 'pg遷移', 'pg構築', '演出', '名前表記', '読み：', '読み:', '字幕', 'ルビ', '注釈', 'メモ')

def rdstr(d, o):
    n = struct.unpack_from('<I', d, o)[0]
    o += 4
    if n > len(d) - o:
        raise ValueError
    s = d[o:o + n].decode('utf-8', 'replace')
    return (s, o + n + 3 & ~3)

def is_stage(s):
    if not s:
        return True
    if s.startswith(SKIP_HEAD):
        return True
    return any((s.startswith(w) for w in SKIP_WORD))

def entries(d):
    out = []
    for cls in CLASSES:
        k = cls.encode()
        i = 0
        while True:
            i = d.find(k, i)
            if i < 0:
                break
            if struct.unpack_from('<I', d, i - 4)[0] == len(k):
                out.append((i - 12, cls))
            i += 1
    out.sort()
    res = []
    for k, (pos, cls) in enumerate(out):
        o = pos + 8
        try:
            _c, o = rdstr(d, o)
            _n, o = rdstr(d, o)
            _a, o = rdstr(d, o)
        except ValueError:
            continue
        res.append((pos, struct.unpack_from('<I', d, pos)[0], cls, o))
    return res

def comment_text(d, o):
    _li = struct.unpack_from('<I', d, o)[0]
    o += 4
    _h, o = rdstr(d, o)
    t, o = rdstr(d, o)
    return t

def cmd_target(d, o):
    _li = struct.unpack_from('<I', d, o)[0]
    o += 4
    _h, o = rdstr(d, o)
    return struct.unpack_from('<I', d, o)[0]
DEV_WORDS = ('フェードイン', 'フェードアウト', 'コメントアウト', '調整', 'TODO', 'メモ', 'でも良いかも', '確認用', '仮置き')
SENT_END = ('。', '！', '？', '…', '」', '』', '）', '♪', 'ー')
DEV_MARK = ('話者ID表', '話者表', '合成ボイス', 'ID変更', 'IDを変更', 'ボイス差し替え', 'ボイスID', '話者ID')
_NOTE_PAT = ['^EV\\d+_\\d+(で|のため|に)?', '^★+\\s*', '^合成ボイス(が流れるので|のため|ここから|ここまで)?', '^ここからボイスも[^、。]*', '^ボイス差し替え', '^話者ID表', '^話者表', '^ID(を)?変更']

def strip_dev_fragment(t):
    """剥掉开发注记：尾随型在最后一个收尾引号处截断；前导型按注记词表反复削前缀，削完为空则整行丢弃。"""
    hit = [t.find(w) for w in DEV_MARK if t.find(w) >= 0]
    if not hit:
        return t
    first = min(hit)
    for q in ('」', '』', '）'):
        k = t.rfind(q, 0, first)
        if k >= 0:
            return t[:k + 1]
    prev = None
    while prev != t:
        prev = t
        for pat in _NOTE_PAT:
            t = re.sub(pat, '', t)
    t = t.strip()
    if not re.search('[\u3040-ヿ一-鿿]', t):
        return ''
    return t
NOTE_KEY = ('立ち絵', '非表示', '暗転', '時間経過', '場面転換', '回想', 'カット', '選択肢', '汎用', '名前呼び変え', '演出', 'フェード', '画面', '立ち位置', 'モヤ', 'スチル')
PROD_ANY = ('立ち絵', 'スチル', '立ち位置', 'カットイン', '名前呼び変え', 'モーション', 'アイコン', '代用')
POLITE_END = re.compile('(?<!ま)(します|ください|ません|ます)$')

def is_note(s):
    """判断一条注释是**作者注记/演出指示**（不上屏），还是正文。"""
    s = s.strip()
    if not s:
        return True
    if s.startswith(('@', '//', '#', '◆', '◇', '■', '●', '＝', '=', '※', '↓', '↑', '←', '→', '・')):
        return True
    if re.match('^[^：:]{1,10}[：:]', s):
        return True
    if any((k in s[:12] for k in NOTE_KEY)):
        return True
    if len(s) <= 14 and (not re.search('[。！？…」』）]', s)):
        return True
    if not s.endswith(('」', '』', '）')) and any((k in s for k in PROD_ANY)):
        return True
    if not s.endswith(('」', '』', '）')) and POLITE_END.search(s):
        return True
    return False
DIGIT = str.maketrans('０１２３４５６７８９', '0123456789')
BARE = re.compile('^(?:#{2,})?・?[^\\s。、！？…「」『』（）?!：:]{1,16}$')
HIRA = re.compile('[\u3040-ゟ]')

def norm_name(s):
    """名札归一化：去 `#`/`・` 前缀，全角数字→半角（作者 `２人`/`2人` 混写）。"""
    s = s.strip().lstrip('#').strip()
    if s.startswith('・'):
        s = s[1:]
    return s.translate(DIGIT)

def build_names(files):
    """全库名札集合：`短、无平假名、无标点` 且**下一行是引号开头**的注释，出现 ≥2 次即认定为名札。
    用于剔除「框内第二个名札」（本作 23,663 框里只有 1 框出现，属作者改稿残留）。"""
    from collections import Counter
    cnt = Counter()
    for p in files:
        try:
            d = open(p, 'rb').read()
            ents = entries(d)
        except Exception:
            continue
        texts = []
        for pos, rid, cls, o in ents:
            if cls != 'CommentScriptLine':
                continue
            try:
                t = comment_text(d, o) or ''
            except Exception:
                continue
            t = t.strip()
            if t:
                texts.append(t)
        for i, t in enumerate(texts[:-1]):
            if not BARE.match(t) or HIRA.search(t):
                continue
            if t.startswith(('@', '//', '◆', '◇', '※', '↓', '↑', '←', '→', '＝')):
                continue
            if any((k in t for k in NOTE_KEY)) or any((k in t for k in PROD_ANY)):
                continue
            if texts[i + 1].startswith(('「', '（', '『')):
                cnt[norm_name(t)] += 1
    return {k for k, v in cnt.items() if v >= 2}

def strip_nametag(t):
    """`ロドス・ハートフィールド「…」` → `「…」`。
    名札在源侧是**单独一条注释**（下一行才是台词），拼过来后粘在行首 ⇒ 剥。
    判据：前缀 ≤16 字、不含句读、不以助词收尾（`〜は「…」` 这种是正文，不能剥）。"""
    m = NAME_TAG.match(t)
    if m and (not PART_END.search(m.group(0))):
        return t[m.end():]
    m = KATA_NAME.match(t)
    if m and len(m.group(0)) >= 4:
        return t[m.end():]
    return t
NOTE_HEAD = ('前セリフの名前呼び変え', '以下、元のシナリオ')
NOTE_HEAD_RE = [re.compile('^↓[^「（]{0,24}?カット'), re.compile('^↓王への謁見のほうが正しいです'), re.compile('^↓なくてもいいかも'), re.compile('^↓これなくてもよいかも？'), re.compile('^引用ここまで（[^）]*）'), re.compile('^引用ここまで'), re.compile('^EV\\d{2}_\\d{4}から引用'), re.compile('^以下、元のシナリオ[-ー―─\\s]*'), re.compile('^ここから(?:ジュリエットの|２人とも)?(?:私服|隊服)?立ち絵(?:は(?:私服|隊服))?'), re.compile('^「[^」]{0,24}」をカットすると[^。]{0,40}?(?:ます|です|ください)'), re.compile('^「[^」]{0,24}」もカットしたほうが[^。]{0,30}?思います'), re.compile('^「[^」]{0,24}」とありますが.*?、、、')]
KATA_NAME = re.compile('^[ァ-ヶー・]{2,24}(?=[^ァ-ヶー・はがをにでとものへや、。！？…「」『』（）])')
NOTE_CUT = ('※修正前', '※修正後', '※メモ')

def strip_note_head(t):
    """作者注记粘在正文行首/行尾（`前セリフの名前呼び変え…`、`＠名\u3000←追加テキスト「…`、`…「台词」※修正前「旧稿」`）。
    有 `「` 的 ⇒ 从第一个 `「` 起保留；否则按注记词表反复削前缀；`※修正` 类从该处截断。"""
    for w in NOTE_CUT:
        k = t.find(w)
        if k > 0:
            t = t[:k]
    if '「' in t:
        k = t.find('「')
        if k > 0:
            t = t[k:]
    for w in NOTE_HEAD:
        if t.startswith(w):
            t = t[len(w):]
            break
    prev = None
    while prev != t:
        prev = t
        for pat in NOTE_HEAD_RE:
            t = pat.sub('', t)
    return t.strip()

def strip_speaker(t):
    """`・ローズ「台词」` → `「台词」`；只有名札（`・ローズ`）→ 空串（丢弃）。"""
    if not t.startswith('・'):
        return t
    m = re.match('^・[^「（【]{1,14}(?=[「（【])', t)
    if m:
        return t[m.end():]
    return ''

def classify_drop(t):
    """返回剔除类别（None=保留）。判据见报告 §剔除。"""
    if not t:
        return None
    if t.startswith('・'):
        return 'speaker-label'
    if t.startswith('◆') or t.startswith('◇') or t.startswith('＝'):
        return 'stage'
    for w in ('BGM', 'SE：', 'SE:', 'Voice', 'ボイス'):
        if t.startswith(w):
            return 'sfx'
    if any((w in t for w in DEV_WORDS)) and (not t.rstrip().endswith(SENT_END)):
        return 'dev-comment'
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src')
    ap.add_argument('out')
    ap.add_argument('--final')
    a = ap.parse_args()
    rows, reasons, drops, dsamples = ([], {}, {}, {})
    mid_close = []
    dual_name = []
    files = sorted(glob.glob(os.path.join(a.src, '*.bin')))
    NAME_SET = build_names(files)
    for p in files:
        d = open(p, 'rb').read()
        name = os.path.basename(p).split('_', 1)[-1].replace('.bin', '')
        ents = entries(d)
        refs = {rid: (cls, o) for pos, rid, cls, o in ents if rid}
        o = 28
        try:
            nl = struct.unpack_from('<I', d, o)[0]
            o = o + 4 + nl + 3 & ~3
            n = struct.unpack_from('<I', d, o)[0]
            o += 4
        except Exception:
            print('skip', p)
            continue
        seq = []
        for k in range(n):
            rid = struct.unpack_from('<I', d, o + k * 8)[0]
            if rid not in refs:
                seq.append(('?', None))
                continue
            cls, off = refs[rid]
            if cls == 'CommandScriptLine':
                try:
                    t = cmd_target(d, off)
                    cls = refs.get(t, ('CommandScriptLine', None))[0]
                except Exception:
                    pass
            if cls == 'CommentScriptLine' and off is not None:
                try:
                    cs = (comment_text(d, off) or '').strip()
                except Exception:
                    cs = ''
                if cs.startswith('@cMsg ') or cs == '@cMsg':
                    cls = 'CMsg'
            seq.append((cls, off))
        idx = 0
        for i, (cls, off) in enumerate(seq):
            if cls != 'CMsg':
                continue
            idx += 1
            buf, stage = ([], False)
            ntag = 0
            for j in range(i - 1, -1, -1):
                cc, oo = seq[j]
                if cc == 'EmptyScriptLine':
                    nxt = None
                    for jj in range(j - 1, -1, -1):
                        c2, o2 = seq[jj]
                        if c2 == 'EmptyScriptLine':
                            continue
                        if c2 != 'CommentScriptLine':
                            break
                        try:
                            t2 = (comment_text(d, o2) or '').strip().lstrip('#').strip()
                        except Exception:
                            break
                        if t2:
                            nxt = t2
                        break
                    if nxt is not None and is_note(nxt):
                        break
                    continue
                if cc != 'CommentScriptLine':
                    break
                s = (comment_text(d, oo) or '').strip().lstrip('#').strip()
                if not s:
                    continue
                if s.startswith('@') or s.startswith('//'):
                    break
                s = INLINE_CODE.sub('', s)
                if not s:
                    continue
                if is_stage(s):
                    stage = True
                    break
                m = re.match('^[^\\s「」]{1,10}：(.*)$', s)
                if m:
                    tail = m.group(1)
                    if '「' in tail:
                        s = tail
                    else:
                        stage = True
                        break
                if s.startswith('@'):
                    continue
                if any((w in s for w in DEV_WORDS)) and (not s.rstrip().endswith(SENT_END)):
                    drops['dev-comment'] = drops.get('dev-comment', 0) + 1
                    dsamples.setdefault('dev-comment', []).append(s[:50])
                    continue
                if not JP.search(s):
                    break
                if buf and BARE.match(s) and (not HIRA.search(s)) and buf[-1].startswith(('「', '（', '『')) and (norm_name(s) in NAME_SET):
                    drops['name-tag'] = drops.get('name-tag', 0) + 1
                    ntag += 1
                    if ntag >= 2:
                        dual_name.append((name, idx, s))
                    continue
                buf.append(s)
            _fwd = list(reversed(buf))
            for _k in range(len(_fwd) - 1):
                if _fwd[_k].endswith('」') and '「' not in _fwd[_k + 1]:
                    mid_close.append((name, idx, _fwd))
                    break
            txt = ''.join(reversed(buf))
            while txt.startswith('「「'):
                txt = '「' + txt[2:]
            why = 'comment' if txt else 'stage-only' if stage else 'no-comment'
            if txt:
                txt = strip_speaker(txt)
                if not txt:
                    drops['speaker-label'] = drops.get('speaker-label', 0) + 1
                    why = 'speaker-label'
            if txt:
                txt = strip_speaker(strip_dev_fragment(strip_note_head(strip_nametag(txt))))
            if txt:
                _drop = classify_drop(txt)
                if _drop:
                    drops[_drop] = drops.get(_drop, 0) + 1
                    dsamples.setdefault(_drop, []).append(txt[:60])
                    txt, why = ('', _drop)
            if not txt:
                reasons[why] = reasons.get(why, 0) + 1
            rows.append((name, idx, txt, why))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(('%s\t%d\t%s\t%s' % r for r in rows)))
    have = [r for r in rows if r[2]]
    print('CMsg %d  有正文 %d  无正文 %d' % (len(rows), len(have), len(rows) - len(have)))
    print('残余原因', reasons)
    print('剔除', drops)
    if dual_name:
        print('单框出现 ≥2 个名札 %d 处（作者改稿残留；名札已剔、正文保留）：' % len(dual_name))
        for nm, i, t in dual_name[:8]:
            print('   %s #%d 第二个名札=%r' % (nm, i, t))
    if mid_close:
        print('框内「非末行已用 」 收尾」%d 处（作者笔误；一框一行合并后行中会出现孤立 」）：' % len(mid_close))
        for nm, i, r in mid_close[:8]:
            print('   %s #%d %r' % (nm, i, ''.join(r)[:78]))
    if a.final:
        with open(a.final, 'w', encoding='utf-8-sig', newline='\n') as f:
            f.write('\n'.join((r[2] for r in have)))
        print('成品 ->', a.final, len(have), '行')
if __name__ == '__main__':
    main()
