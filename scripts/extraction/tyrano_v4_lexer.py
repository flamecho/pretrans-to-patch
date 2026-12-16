"""Independent lexer for the verified UTF-8 Hoshikuzu Tyrano v4 subset."""

import argparse
import hashlib
import json
from pathlib import Path


DIALECT = "hoshikuzu-tyrano-v4-verified-subset"


def parse_parameters(source):
    output = ""
    quote = ""
    characters = 0
    for character in source:
        if not quote and character in "\"'":
            quote = character
            characters = 0
        elif quote:
            if character == quote:
                quote = ""
                if not characters:
                    output += "undefined"
            else:
                output += character.replace("=", "#").replace(" ", "")
                characters += 1
        else:
            output += character
    fields = output.split(" ")
    tag = fields.pop(0).strip()
    index = 0
    while index < len(fields):
        value = fields[index]
        if value == "":
            fields.pop(index)
            continue
        if value == "=" and index > 0 and index + 1 < len(fields):
            fields[index - 1] += "=" + fields[index + 1]
            del fields[index:index + 2]
            continue
        if value.startswith("=") and index > 0:
            fields[index - 1] += value
            fields.pop(index)
            continue
        if value.endswith("=") and index + 1 < len(fields):
            fields[index] += fields.pop(index + 1)
        index += 1
    parameters = {}
    for field in fields:
        pair = field.split("=")
        key = pair[0].strip()
        value = pair[1].strip() if len(pair) > 1 else ""
        if key == "*":
            parameters[key] = ""
        if value:
            parameters[key] = value.replace("#", "=")
        if value == "undefined":
            parameters[key] = ""
    return tag, parameters


def scan(content):
    content.decode("utf-8")
    result = []
    comment = False
    script = False
    byte_position = 0
    for line_number, raw_line in enumerate(content.splitlines(keepends=True), 1):
        raw = raw_line.decode("utf-8")
        text = raw.strip().lstrip("\ufeff")
        line_start = byte_position
        byte_position += len(raw_line)
        if "endscript" in text:
            script = False
        if comment and text == "*/":
            comment = False
            continue
        if text == "/*":
            comment = True
            continue
        if comment or text.startswith(";"):
            continue

        def add(tag, parameters, literal=None):
            result.append({
                "index": len(result),
                "name": tag,
                "pm": parameters,
                "line": line_number,
                "line_byte_start": line_start,
                "line_byte_end": byte_position,
                "raw_line": raw,
                "literal": literal,
            })

        if text.startswith("#"):
            names = text.replace("#", "", 1).strip().split(":")
            add("chara_ptext", {"name": names[0],
                               "face": names[1] if len(names) > 1 else ""})
            continue
        if text.startswith("*"):
            values = text[1:].split("|")
            add("label", {"label_name": values[0].strip(),
                          "val": values[1].strip() if len(values) > 1 else ""})
            continue
        if text.startswith("@"):
            tag, parameters = parse_parameters(text[1:])
            add(tag, parameters)
            if tag == "iscript":
                script = True
            elif tag == "endscript":
                script = False
            continue
        if text.startswith("_"):
            text = text[1:]
        segment = ""
        tag_content = ""
        depth = 0
        for character in text:
            if depth:
                if character == "]" and not script:
                    depth -= 1
                    if not depth:
                        tag, parameters = parse_parameters(tag_content)
                        add(tag, parameters)
                        if tag == "iscript":
                            script = True
                        elif tag == "endscript":
                            script = False
                        tag_content = ""
                    else:
                        tag_content += character
                elif character == "[" and not script:
                    depth += 1
                    tag_content += character
                else:
                    tag_content += character
            elif character == "[" and not script:
                if segment:
                    add("text", {"val": segment}, segment)
                    segment = ""
                depth = 1
            else:
                segment += character
        if segment:
            add("text", {"val": segment}, segment)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path,
                        help="one explicitly selected UTF-8 scenario; no directory probing")
    parser.add_argument("--output", required=True, type=Path,
                        help="new JSONL path; refuses overwrite")
    options = parser.parse_args()
    if options.output.exists():
        raise FileExistsError(options.output)
    content = options.input.read_bytes()
    tokens = scan(content)
    digest = hashlib.sha256(content).hexdigest()
    with options.output.open("x", encoding="utf-8", newline="\n") as writer:
        for token in tokens:
            writer.write(json.dumps(
                dict(token, source_name=options.input.name,
                     source_sha256=digest, dialect=DIALECT),
                ensure_ascii=False,
            ) + "\n")
    print(json.dumps({"tokens": len(tokens), "source_sha256": digest,
                      "dialect": DIALECT}))


if __name__ == "__main__":
    main()
