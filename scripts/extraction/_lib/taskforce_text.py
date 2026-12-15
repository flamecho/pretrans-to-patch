"""Read the verified Taskforce2 CP932 message-block dialect without executing it.

Caller must establish the active name mark, command registry, source order and
native blank-line/message behavior. This is not a DXArchive reader or a writer.
Source byte spans include line endings; reading projection is deliberately separate.
"""
from dataclasses import dataclass
import hashlib
import re


@dataclass(frozen=True)
class SourceLine:
    number: int
    offset: int
    raw: bytes
    text: str
    role: str


@dataclass(frozen=True)
class Message:
    offset: int
    length: int
    line_start: int
    line_end: int
    raw_sha256: str
    text_lines: tuple[str, ...]
    speaker_key: str | None
    voice_key: str | None
    speaker_header: str | None


def parse(data, *, name_mark, commands):
    """Return (line ledger, message tokens); fail on unproved ASCII statements.

    Prefix comments/macros/commands outside a message may share its paragraph.
    A command or comment inside a message token is rejected, rather than silently
    using it as a made-up page boundary. Empty physical lines close tokens. Source
    physical line breaks are retained until a caller requests a reading view.
    """
    if not name_mark or len(name_mark) != 1:
        raise ValueError("One explicitly verified name mark is required")
    if b"\0" in data:
        raise ValueError("Embedded NUL is outside the text-source contract")
    command_set = {c.casefold() for c in commands}
    lines, messages, token = [], [], []
    offset = 0

    def flush():
        if not token:
            return
        first, last = token[0], token[-1]
        content = [x.text.lstrip(" \t") for x in token]
        speaker = voice = header = None
        if content[0].startswith(name_mark):
            header = content.pop(0)
            fields = header[len(name_mark):].split(",", 1)
            speaker = fields[0].strip(" \t")
            voice = fields[1].strip(" \t") if len(fields) == 2 else None
            if not speaker:
                raise ValueError(f"Empty speaker at line {first.number}")
        if not content or any(t.startswith(name_mark) for t in content):
            raise ValueError(f"Missing body or multiple speakers at line {first.number}")
        end = last.offset + len(last.raw)
        messages.append(Message(
            first.offset, end-first.offset, first.number, last.number,
            hashlib.sha256(data[first.offset:end]).hexdigest(), tuple(content),
            speaker, voice, header,
        ))
        token.clear()

    for number, raw in enumerate(data.splitlines(keepends=True), 1):
        text = raw.decode("cp932", "strict").removesuffix("\n").removesuffix("\r")
        t = text.lstrip(" \t")
        if not t:
            role = "blank"
        elif t.startswith(("//", "#")):
            role = "comment"
        elif t.startswith("@"):
            role = "macro_call"
        elif re.match(r"[A-Za-z_:]", t):
            identifier = re.match(r"[A-Za-z_][A-Za-z_0-9]*", t)
            if not identifier:
                raise ValueError(f"Unproved statement at line {number}: {t!r}")
            cmd = identifier.group().casefold()
            tail = t[identifier.end():].lstrip()
            if cmd not in command_set and not re.match(r"(?:\([^\r\n]*\))?\s*=", tail):
                raise ValueError(f"Unknown command at line {number}: {cmd}")
            role = "assignment" if re.match(r"(?:\([^\r\n]*\))?\s*=", tail) else "command"
        else:
            role = "speaker" if t.startswith(name_mark) else "body"
        line = SourceLine(number, offset, raw, text, role)
        lines.append(line)
        offset += len(raw)
        if role == "blank":
            flush()
        elif role in ("body", "speaker"):
            token.append(line)
        elif token:
            raise ValueError(f"Statement inside native message token at line {number}")
    flush()
    if offset != len(data):
        raise ValueError("Incomplete source consumption")
    return lines, messages


def reading_text(message, *, aliases=None, remove_control):
    """Join proven soft lines, preserve visible spaces/punctuation, prefix name.

    remove_control is explicit: the caller must prove the native handler removes
    this sequence. Original trailing spaces/tabs remain part of the source wording.
    """
    if not remove_control:
        raise ValueError("Explicit native removal sequence required")
    body = "".join(line.replace(remove_control, "")
                   for line in message.text_lines)
    if not body:
        raise ValueError("Empty reading message")
    name = (aliases or {}).get(message.speaker_key, message.speaker_key)
    return (name or "") + body
