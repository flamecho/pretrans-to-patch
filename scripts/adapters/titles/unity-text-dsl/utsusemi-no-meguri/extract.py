"""Utsusemi no Meguri: talk/hitret and choice reading view."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import collections, re

NAME = '天音'

SKIP = re.compile(r'^(um_tDebug|exp_check|bundle_test|test_sound|voice_test|'
                  r'macro_|white_flash|red_flash|bunki_test|ov|Recollection|Start)')

MIDBOX = ('@talkov',)

def natural(n):
    return [int(x) if x.isdigit() else x for x in re.split(r'(\d+)', n)]

def clean(s):
    s = s.replace('<pf>', NAME).replace('[r]', '')
    return s.strip()

def parse(t):
    """→ (lines, stat)。一次点击一行：@talk…@hitret；@choice 一条一行。"""
    lines = []
    stat = collections.Counter()
    body = []
    in_box = False
    for raw in t.split('\n'):
        s = raw.strip()
        if not s or s.startswith(';') or s.startswith('*'):
            stat['skip'] += 1
            continue
        if s.startswith('@'):
            cmd = s.split(' ', 1)[0].split('\t', 1)[0]
            if cmd == '@talk':
                if in_box:
                    stat['talk_before_hitret'] += 1
                    _flush(body, lines, stat)
                body = []
                in_box = True
            elif cmd == '@hitret':
                if in_box:
                    _flush(body, lines, stat)
                    body = []
                    in_box = False
                else:
                    stat['orphan_hitret'] += 1
            elif cmd == '@choice':
                m = re.match(r'@choice\s+text=(.*?)(?:\s+file=|$)', s)
                if m:
                    o = clean(m.group(1))
                    if o:
                        lines.append(o)
                        stat['opt'] += 1
                else:
                    stat['choice_notext'] += 1
            elif cmd in MIDBOX:
                stat['midbox_' + cmd] += 1
                continue
            else:
                if in_box:
                    stat['cmd_in_box_' + cmd] += 1
                in_box = False
                body = []
            continue
        if in_box:
            # `;` 注释行、`>um_t01_75` 型作者注（脚本残留，非上屏文本）一律不入正文
            if not s.startswith(';') and not s.startswith('>'):
                body.append(raw)
    if in_box:
        stat['unclosed'] += 1
    return lines, stat

def _flush(body, lines, stat):
    txt = clean(''.join(x.strip() for x in body))
    if txt:
        lines.append(txt)
        stat['box'] += 1
    else:
        stat['empty_box'] += 1

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    import UnityPy
    env = UnityPy.load(str(source))
    scripts = {}
    for obj in env.objects:
        if obj.type.name != "TextAsset":
            continue
        asset = obj.read()
        if asset.m_Name in scripts:
            raise ValueError("Duplicate TextAsset name")
        value = asset.m_Script
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        scripts[asset.m_Name] = value.replace("\ufeff", "").replace("\r\n", "\n")
    counts = collections.Counter()
    rows = []
    included = [name for name in sorted(scripts, key=natural) if not SKIP.match(name)]
    for name in included:
        values, stats = parse(scripts[name])
        counts.update(stats)
        rows.extend(values)
    anomalies = {k: v for k, v in counts.items() if k in {"talk_before_hitret", "orphan_hitret", "choice_notext", "unclosed"} and v}
    if anomalies:
        raise ValueError(f"Unverified page/choice boundaries: {anomalies}")
    write_rows(output, rows, audit, included_scripts=len(included), excluded_scripts=len(scripts)-len(included), counts=dict(counts))

if __name__ == "__main__":
    main()
