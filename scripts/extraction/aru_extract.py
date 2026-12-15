from __future__ import annotations

import collections
import hashlib
import json
import re
import sys
from pathlib import Path

import argparse
from pathlib import Path
parser = argparse.ArgumentParser(description='Use a fresh project with the effective files in input/. Run without --publish first.')
parser.add_argument('project', type=Path)
parser.add_argument('--publish', action='store_true', help='Read back the local candidate and write the project results')
options = parser.parse_args()
if not __debug__:
    parser.error('Python assertions are required')
work = options.project.resolve(strict=True)
if not (work/'input').is_dir():
    parser.error('Missing input directory')
if options.publish:
    for folder in ('results','evidence'):
        (work/folder).mkdir(exist_ok=True)
WORK = work
DATA = WORK / "input" / "html-document" / "0.htdocs" / "data" / "scenario"
TITLE = "[NS-JP]アル管理人の恋"
OUT = WORK / "results" / f"{TITLE}.txt"
EVIDENCE = WORK / "evidence" / f"{TITLE}_证据"
DEFAULTS = {"sf.player_fname": "水瀬", "sf.player_name": "じゅん"}
SOURCES = [
    "scenario_common0.ks",
    "scenario_felix.ks",
    "scenario_guillaume.ks",
    "scenario_josh.ks",
    "scenario_ling.ks",
    "scenario_sasha.ks",
    "scenario_sean.ks",
    "extras.ks",
]

TAG_RE = re.compile(r"\[([^\]]+)\]")
JAPANESE_RE = re.compile(r"[\u3040-\u30ff\u3400-\u9fff\uff00-\uffef]")


def read(path: Path) -> str:
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig")
    if "\ufffd" in text:
        raise ValueError(path)
    return text


def character_names() -> dict[str, str]:
    result: dict[str, str] = {}
    for line in read(DATA / "character.ks").splitlines():
        match = re.search(r'name="([^"]+)".*?jname="([^"]+)"', line)
        if not match:
            continue
        key, value = match.groups()
        if value == "sf.player_name":
            value = DEFAULTS["sf.player_name"]
        if value == "sf.player_fname":
            value = DEFAULTS["sf.player_fname"]
        if JAPANESE_RE.search(value):
            result[key] = value
    return result


def expand(value: str) -> str:
    value = value.replace("&sf.player_fname", DEFAULTS["sf.player_fname"])
    value = value.replace("&sf.player_name", DEFAULTS["sf.player_name"])
    value = re.sub(r"\[minase\]", DEFAULTS["sf.player_fname"], value, flags=re.I)
    value = re.sub(r"\[jun\]", DEFAULTS["sf.player_name"], value, flags=re.I)
    value = re.sub(r'\[emb\s+exp="sf\.player_(fname|name)"\]',
                   lambda match: DEFAULTS[f"sf.player_{match.group(1)}"], value)
    value = value.replace("[star]", "").replace("[note]", "")
    return value


def speaker(raw: str, names: dict[str, str]) -> str:
    value = raw[1:].strip()
    if not value:
        return ""
    value = expand(value)
    if value in names:
        return names[value]
    return value


def attr(tag: str, key: str) -> str | None:
    match = re.search(rf'\b{re.escape(key)}\s*=\s*"([^"]*)"', tag)
    if match:
        return match.group(1)
    match = re.search(rf"\b{re.escape(key)}\s*=\s*([^\s]+)", tag)
    return match.group(1) if match else None


def clean_body(text: str) -> str:
    text = expand(text)
    text = re.sub(r"\[[^\]]+\]", "", text)
    return text.replace("\r", "").replace("\n", "").strip()


def extract_file(path: Path, names: dict[str, str]) -> tuple[list[dict], list[dict]]:
    rows: list[dict] = []
    controls: list[dict] = []
    name = ""
    body = ""
    in_script = False
    current_label = ""
    line_no = 0
    source_lines = read(path).splitlines()
    quizzes = dict(re.findall(r'(tf\.quiz\d+) = "(.*?)";', read(path)))
    name_line = 0
    fragments = []
    active_quote = ''

    def flush(reason: str) -> None:
        nonlocal body, active_quote
        value = clean_body(body)
        if value:
            continuation = bool(name and name == active_quote and not value.startswith('「'))
            if '「' in value or '」' in value:
                active_quote = name if value.rfind('「') > value.rfind('」') else ''
            elif active_quote != name:
                active_quote = ''
            rows.append({"source": path.name, "source_line": line_no,
                         "label": current_label, "name_line": name_line, "visible": name,
                         "fragments": sorted(set(fragments)), "continuation":continuation,
                         "kind": "story", "speaker": '' if continuation else name, "text": value,
                         "boundary": reason})
        body = ""
        fragments.clear()

    def consume(value: str) -> None:
        nonlocal body
        body += value
        if value.strip(): fragments.append(line_no)

    for line_no, line in enumerate(source_lines, 1):
        stripped = line.strip()
        if stripped == '*credit' and path.name == 'scenario_common0.ks': break
        if stripped == '+++エンド２': continue
        if stripped == "[iscript]":
            in_script = True
            continue
        if stripped == "[endscript]":
            in_script = False
            continue
        if in_script or not stripped or stripped.startswith(";"):
            continue
        if stripped.startswith("*"):
            current_label = stripped[1:].split()[0]
            continue
        if path.name == "extras.ks" and current_label.endswith("_en"):
            continue
        if stripped.startswith("#"):
            name = speaker(stripped, names)
            name_line = line_no
            continue
        if stripped.startswith("@"): 
            continue

        cursor = 0
        for match in TAG_RE.finditer(line):
            raw = match.group(0)
            controls.append({"source": path.name, "source_line": line_no,
                             "tag": raw})
            consume(line[cursor:match.start()])
            tag = match.group(1).strip()
            command = tag.split(None, 1)[0].lower()
            if command in ('jun','minase'):
                consume(expand(raw))
            elif command in ('s_ptext','mtext'):
                value = attr(tag,'text')
                if value.startswith('&'):
                    key = value[1:]
                    fragments.append(next(index for index, entry in enumerate(source_lines, 1) if entry.strip().startswith(key + ' =')))
                    value = ' ' + quizzes[key]
                consume(value)
            elif command == "p":
                flush("p")
            elif command == "l":
                flush("l")
            elif command == "r":
                pass
            elif command == "chat_talk":
                chat_text = attr(tag, "text")
                chat_name = attr(tag, "name") or ""
                if chat_text:
                    chat_speaker = expand(chat_name)
                    if chat_speaker in names:
                        chat_speaker = names[chat_speaker]
                    name = chat_speaker
                    name_line = line_no
                    consume(chat_text)
            elif command == "glink":
                if body.strip():
                    name = ''
                    name_line = 0
                    flush('question')
                choice = attr(tag, "text")
                if choice:
                    rows.append({"source": path.name, "source_line": line_no,
                                 "kind": "choice", "speaker": "",
                                 "text": clean_body(choice), "boundary": "glink",
                                 "label":current_label,"fragments":[line_no],"target": attr(tag, "target") or ""})
            cursor = match.end()
        consume(line[cursor:])

    flush("eof")
    return rows, controls


def main() -> None:
    names = character_names()
    rows: list[dict] = []
    controls: list[dict] = []
    file_stats = []
    uses = []
    skipped = []
    for filename in SOURCES:
        path = DATA / filename
        raw = path.read_bytes()
        file_rows, file_controls = extract_file(path, names)
        offsets = []
        position = 0
        for entry in raw.splitlines(keepends=True):
            offsets.append(position)
            position += len(entry)
        entries = read(path).splitlines()
        labels = {entry.strip().split('|')[0].split()[0] for entry in entries if entry.strip().startswith('*')}
        mapped = set()
        for row in file_rows:
            if row['kind'] == 'choice':
                assert '*' + row['target'].lstrip('*') in labels, row['target']
            indices = set(row['fragments'])
            if row.get('name_line'): indices.add(row['name_line'])
            row['origin'] = [{'line': index, 'byte': offsets[index-1], 'raw': entries[index-1]} for index in sorted(indices)]
            mapped.update(indices)
        declarations = {index for index, entry in enumerate(entries,1) if filename != 'extras.ks' and entry.strip().startswith('#&sf.player_name')}
        for index in sorted(mapped | declarations):
            for match in re.finditer(r'\[jun\]|\[minase\]|&sf\.player_(?:fname|name)',entries[index-1]):
                token = match.group()
                slot = 'sf.player_fname' if token in ('[minase]', '&sf.player_fname') else 'sf.player_name'
                uses.append(dict(source=filename,line=index,column=match.start()+1,token=token,slot=slot,value=DEFAULTS[slot],mapped=index in mapped))
        waits = collections.Counter((item['source_line'],item['tag'][1]) for item in file_controls if item['tag'] in ('[p]','[l]'))
        for row in file_rows:
            if row['boundary'] in ('p','l'): waits[row['source_line'],row['boundary']] -= 1
        assert min(waits.values()) >= 0
        for index, tag in waits.elements():
            assert filename == 'extras.ks' or (filename == 'scenario_common0.ks' and index == 4755)
            skipped.append(dict(source=filename,line=index,tag=tag,reason='chat graphic' if filename=='extras.ks' else 'ending image'))
        assert all(item['source_line'] in mapped for item in file_controls if item['tag'].startswith(('[mtext ', '[s_ptext ', '[glink ')))
        rows.extend(file_rows)
        controls.extend(file_controls)
        file_stats.append({"file": filename, "bytes": len(raw),
                           "sha256": hashlib.sha256(raw).hexdigest(),
                           "rows": len(file_rows), "controls": len(file_controls)})

    lines = []
    for row in rows:
        text = row["text"]
        line = row["speaker"] + text if row["kind"] == "story" else text
        if line and not re.search(r"[\r\n\ufffd]", line):
            row["line"] = len(lines) + 1
            row["output"] = line
            lines.append(line)

    print(collections.Counter(row['boundary'] for row in rows),len(lines),sum(row.get('continuation',False) for row in rows),max(map(len,lines)))
    print(lines[:4], [row['text'] for row in rows if row['boundary']=='question'])
    assert not any(re.search(r'\[|\]|&tf\.|&sf\.|\+\+\+|\ufffd',line) for line in lines)
    assert len(rows)==len(lines) and all(row['boundary']!='eof' for row in rows)
    print(collections.Counter(item['token'] for item in uses),len(skipped))
    assert len(skipped)==13 and len(rows)==9536
    if '--publish' not in sys.argv: return
    if OUT.exists(): raise FileExistsError(OUT)
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    content = ("\n".join(lines) + "\n").encode("utf-8-sig")
    OUT.write_bytes(content)
    (EVIDENCE / "events.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8")
    (EVIDENCE / "scripts.json").write_text(json.dumps(file_stats, ensure_ascii=False, indent=2), encoding="utf-8")
    (EVIDENCE / "controls.json").write_text(json.dumps(controls, ensure_ascii=False), encoding="utf-8")
    (EVIDENCE / "names.json").write_text(json.dumps({"defaults": DEFAULTS, "speakers": names, "uses": uses, "references": ["first.ks:230-234", "subroutine.ks:249-254", "character.ks"]}, ensure_ascii=False, indent=2), encoding="utf-8")
    (EVIDENCE / 'skipped.json').write_text(json.dumps(skipped,ensure_ascii=False,indent=2),encoding='utf8')
    chars = collections.Counter("".join(lines))
    (EVIDENCE / "characters.tsv").write_text(
        "code\tchar\tcount\tutf8\n" + "".join(
            f"U+{ord(ch):04X}\t{ch}\t{count}\t{ch.encode('utf8').hex()}\n"
            for ch, count in sorted(chars.items())), encoding="utf-8")
    summary = {
        "sha256": hashlib.sha256(content).hexdigest(), "size": len(content),
        "lines": len(lines), "rows": len(rows),
        "story": sum(row["kind"] == "story" for row in rows),
        "choices": sum(row["kind"] == "choice" for row in rows),
        "speakers": collections.Counter(row["speaker"] for row in rows if row["kind"] == "story" and row["speaker"]),
        "files": file_stats,
    }
    (EVIDENCE / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
