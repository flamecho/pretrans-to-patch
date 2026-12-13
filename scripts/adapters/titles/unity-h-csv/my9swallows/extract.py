"""My9Swallows TOPSTARS LEAGUE: SET_TALK scripts, flow and CSV choices."""
import argparse
from pathlib import Path
from output_guard import prepare, write_rows
import csv, re

PROTAG = '%+&'

TALK = re.compile(r'SET_TALK\s*\(\s*([^,]+?)\s*,\s*([^,]+?)\s*,\s*"((?:[^"\\]|\\.)*)"\s*,'
                  r'\s*([^,]+?)\s*,\s*"((?:[^"\\]|\\.)*)"\s*\)')

CHOICE_JUMP = re.compile(r'CHOICE_JUMP\s*\(\s*([^,)]+?)\s*,')

def unescape(s):
    return s.replace('\\\u3000', '').replace('\\', '')

def read_csv(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.reader(f))

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit", type=Path)
    args = parser.parse_args(argv)
    source, output, audit = prepare(args.source, args.output, args.audit)
    def csv_rows(name):
        return read_csv(str(source / name))
    order = [row[2].strip() for row in csv_rows("STORYFLOW.csv")[1:] if len(row)>2 and row[2].strip()]
    have = {file.stem: file for file in source.glob("*.h")}
    selected = [name for name in order if name in have]
    if len(selected)!=len(set(selected)):
        raise ValueError("Duplicate flow script names require inspection")
    choices = {}
    current = None
    for row in csv_rows("CHOICE.csv")[1:]:
        if len(row)<4:
            continue
        if row[0].strip():
            current=row[0].strip()
            choices.setdefault(current,[])
        if current is not None and row[3].strip():
            choices[current].append(unescape(row[3].strip()))
    rows=[]; emitted=set(); talks=options=0
    for name in selected:
        value=have[name].read_text(encoding="utf-8-sig")
        for line in value.splitlines():
            match=TALK.search(line)
            if match:
                visible=unescape(match.group(5)).strip()
                if visible:
                    rows.append(visible); talks+=1
                continue
            match=CHOICE_JUMP.search(line)
            if match:
                choice_id=match.group(1).strip()
                if choice_id not in choices:
                    raise ValueError(f"Unknown choice group: {choice_id}")
                if choice_id not in emitted:
                    rows.extend(choices[choice_id]); options+=len(choices[choice_id]); emitted.add(choice_id)
    glossary=0
    for name in ("DICT.csv","DICT_BASEBALL.csv"):
        if not (source/name).is_file():
            continue
        for row in csv_rows(name)[1:]:
            if len(row)>=4 and row[2].strip() and row[3].strip():
                rows.append("【"+row[2].strip()+"】"+re.sub(r"\s*\n\s*","",row[3].strip())); glossary+=1
    write_rows(output,rows,audit,script_files=len(selected),unlisted_scripts=sorted(set(have)-set(order)),
               missing_flow_scripts=[name for name in order if name not in have],unreferenced_choice_groups=sorted(set(choices)-emitted),
               messages=talks,choices=options,glossary=glossary)

if __name__ == "__main__":
    main()
