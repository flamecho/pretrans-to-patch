"""クランク・イン 资料・システムテキスト 生成。
来源：cmp.psarc/data/chart.txt（流程圖）＋ 解密 eboot 的 UTF-16LE 串表（UI/キャスト/楽曲）。"""
import os, re, sys
EXT = 'ext/cmp'
ELF = 'eboot_elf.bin'

def rd(p):
    return open(p, 'rb').read().decode('utf-16-le', 'replace')

def le_runs(d, start, end, minlen=2):
    out = []
    cur = ''
    i = start
    while i + 1 < end:
        ch = d[i] | d[i + 1] << 8
        if 32 <= ch <= 126 or 12288 <= ch <= 12543 or 19968 <= ch <= 40959 or (65281 <= ch <= 65376) or (ch in (8213, 8214, 8216, 8217, 8220, 8221, 8230, 12316, 8592, 8594, 9675, 9632, 12293)):
            cur += chr(ch)
            i += 2
        else:
            if len(cur) >= minlen:
                out.append(cur)
            cur = ''
            i += 1
    if len(cur) >= minlen:
        out.append(cur)
    return out

def build_chart():
    d = rd(f'{EXT}/data/chart.txt')
    rows = [l for l in d.split('\r\n') if l]
    res = []
    for r in rows:
        p = r.split(',')
        if len(p) < 18:
            continue
        grp, title = (p[14], p[15])
        desc = ''.join(p[17:]).strip()
        if not title and (not desc):
            continue
        if title == '非表示のため不要':
            continue
        res.append((grp, title, desc))
    return res

def build_ui_and_credits():
    d = open(ELF, 'rb').read()
    ui = []
    for kw in ['クイックロードしますか？', 'タイトルへ戻りますか？', 'データをロードしますか？', 'データにセーブしますか？', '設定を初期化しますか？', '姓差替', '名差替', 'コードネーム差替', 'ここから開始しますか？', 'ＡＣＣＥＳＳ\u3000ＥＲＲＯＲ', '？？？？', '左向き', '右向き', '制服（春秋）', '制服（夏）', '私服（春秋）', '私服（夏）', 'ドレス', '中学生編', '画面表示', 'パターン', 'スーツ', '撮影中', 'オープン', 'その他']:
        b = kw.encode('utf-16-le')
        if b in d:
            ui.append(kw)
    cred = le_runs(d, 891136, 950272, 2)
    for i, s in enumerate(cred):
        if s.strip().startswith('橘\u3000文月'):
            cred = cred[i:]
            break
    return (ui, cred)

def main(out):
    lines = []
    lines.append('# ' + '=' * 60)
    lines.append('# クランク・イン （Crank In） 资料 / システム / クレジット テキスト')
    lines.append('# 来源：cmp.psarc 的 data/chart.txt ＋ 解密 eboot.bin(SELF→ELF) 的 UTF-16LE 串表')
    lines.append('# ' + '=' * 60)
    lines.append('')
    chart = build_chart()
    lines.append(f'## 【1】流程圖 / チャート（{len(chart)} 条）')
    lines.append('')
    for grp, title, desc in chart:
        g = f'{grp}｜' if grp else ''
        lines.append(f'【{title}】{desc}（{g[:-1]}）' if g else f'【{title}】{desc}')
    ui, cred = build_ui_and_credits()
    lines.append('')
    lines.append(f'## 【2】システム / UI / 効果名（{len(ui)} 条）')
    lines.append('')
    for s in ui:
        lines.append(s)
    lines.append('')
    lines.append(f'## 【3】キャスト / スタッフ（クレジット、{len(cred)} 行）')
    lines.append('')
    for s in cred:
        s = s.strip()
        if s:
            lines.append(s)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8-sig', newline='\n') as f:
        f.write('\n'.join(lines) + '\n')
    print('wrote', out, len(lines), 'lines;', len(chart), 'chart;', len(cred), 'credits')
if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'crankin_data.txt')
