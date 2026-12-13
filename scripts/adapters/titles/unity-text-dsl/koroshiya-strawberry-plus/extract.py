"""Koroshiya to Strawberry Plus: TextAsset message-body reader."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import re

NAME_LINE = re.compile(r'^【([^】]*)】$')

NAME_INLINE = re.compile(r'^【([^】]*)】(.+)$')

SKIP0 = '[;@*#'

CMD = re.compile(r'^\[[^\]]*\]$')

def is_text(u):
    if not u:
        return False
    if u[0] in SKIP0:
        return False
    if CMD.match(u):
        return False
    return True

def parse(s):
    out = []
    lines = s.replace('\r\n', '\n').split('\n')
    i, n = 0, len(lines)
    while i < n:
        t = lines[i].strip()
        if t.startswith('【') and '】' in t:
            k = t.index('】')
            rest = t[k + 1:].strip()
            if rest.startswith(';'):          # 【名】;注释
                rest = ''
            if rest and rest[0] not in '「（＜『':   # 名后杂字（作者手误，如 【ヨダカ/？？？】s）忽略
                rest = ''
            if rest:                           # 【名】正文 同行
                out.append(rest)
                i += 1
                continue
            buf = []
            j = i + 1
            while j < n:
                u = lines[j].strip()
                if not u:
                    break
                if u[0] in '[;@*#【':
                    break
                if CMD.match(u):
                    break
                buf.append(u)
                j += 1
            if buf:
                out.append(''.join(buf))
            i = j
            continue
        i += 1
    return out

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    import UnityPy
    env = UnityPy.load(str(source))
    scripts = []
    for obj in env.objects:
        if obj.type.name == "TextAsset":
            asset = obj.read()
            value = asset.m_Script
            if isinstance(value, bytes):
                value = value.decode("utf-8")
            scripts.append((asset.m_Name, value))
    names = [name for name, _ in scripts]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate TextAsset names require a source-aware review")
    rows = [row for name, value in sorted(scripts) for row in parse(value)]
    write_rows(output, rows, audit, textassets=len(scripts), menus_included=False)

if __name__ == "__main__":
    main()
