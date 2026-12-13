# Prepared extraction-history source; see catalog.json for scope, configuration and validation limits.
import argparse
import collections
import re
import unicodedata
from pathlib import Path
JP_RANGES = ((12352, 12543), (13312, 40959), (63744, 64255), (12288, 12351))
SPEAKER = re.compile('[\\x00-\\x1F\\x7F-\\x9F]*【([^【】\\x00-\\x1F\\x7F-\\x9F]+)】[\\x00-\\x1F\\x7F-\\x9F]*')
SPEAKER_BYTES = re.compile(b'\\x0e\\x81\\x79([^\\x00]{1,64}?)\\x81\\x7a')
QUOTE_PAIRS = (('「', '」'), ('『', '』'), ('（', '）'), ('〈', '〉'), ('《', '》'))
MACRO = re.compile('#[^#\\r\\n]{1,40}#')

def contains_japanese(text):
    return any((any((start <= ord(char) <= end for start, end in JP_RANGES)) for char in text))

def quote_is_open(text):
    for opening, closing in QUOTE_PAIRS:
        if text.startswith(opening) and text.count(opening) > text.count(closing):
            return (opening, closing)
    return None

def has_control(text):
    return any((unicodedata.category(char) == 'Cc' for char in text))

def scan_fields(data):
    fields = []
    markers = []
    for match in SPEAKER_BYTES.finditer(data):
        try:
            label = match.group(1).decode('cp932')
        except UnicodeDecodeError:
            continue
        if label:
            markers.append((match.start(), '', label))
    start = 0
    while start < len(data):
        end = data.find(b'\x00', start)
        if end < 0:
            end = len(data)
        raw = data[start:end]
        if raw:
            try:
                text = raw.decode('cp932')
            except UnicodeDecodeError:
                text = None
            if text is not None and contains_japanese(text):
                if not SPEAKER.fullmatch(text):
                    fields.append((start, text, None))
        start = end + 1
    fields.extend(markers)
    fields.sort(key=lambda item: item[0])
    return fields

def extract_messages(fields):
    messages = []
    skipped_controls = 0
    pending_speaker = None
    overwritten_speakers = 0
    current = None

    def flush():
        nonlocal current
        if current is not None:
            messages.append(current)
            current = None
    for offset, text, speaker in fields:
        if speaker:
            flush()
            if pending_speaker is not None:
                overwritten_speakers += 1
            pending_speaker = speaker
            continue
        if has_control(text):
            flush()
            skipped_controls += 1
            continue
        if current is not None:
            quote = quote_is_open(current['text'])
            if quote is not None and offset == current['last_offset'] + 64:
                current['text'] += text
                current['last_offset'] = offset
                current['chunks'] += 1
                if quote_is_open(current['text']) is None:
                    flush()
                continue
            flush()
        current = {'offset': offset, 'last_offset': offset, 'text': text, 'speaker': pending_speaker, 'chunks': 1}
        pending_speaker = None
        if quote_is_open(text) is None:
            flush()
    flush()
    return (messages, skipped_controls, overwritten_speakers, int(pending_speaker is not None))

def main():
    parser = argparse.ArgumentParser(description='Extract PureloverFlavor SCR/YAM CP932 scenario text.')
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    data = args.source.read_bytes()
    if not data.startswith(b'SCR\x00'):
        raise SystemExit('unsupported script signature: expected SCR\\0')
    fields = scan_fields(data)
    name_markers = sum((bool(speaker) for _, _, speaker in fields))
    messages, skipped_controls, overwritten_speakers, orphan_speakers = extract_messages(fields)
    lines = [f"{item['speaker'] or ''}{item['text']}" for item in messages]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', encoding='utf-8-sig', newline='\n') as stream:
        stream.write('\n'.join(lines) + '\n')
    text_macros = collections.Counter((macro for item in messages for macro in MACRO.findall(item['text'])))
    speaker_macros = collections.Counter((macro for item in messages for macro in MACRO.findall(item['speaker'] or '')))
    continued = sum((item['chunks'] > 1 for item in messages))
    options = sum((not item['text'].startswith(('「', '『', '（', '〈', '《')) for item in messages))
    unclosed = [item for item in messages if quote_is_open(item['text']) is not None]
    print(f"signature=SCR\\0 size={len(data)} header_u32={int.from_bytes(data[4:8], 'little')}")
    print(f'japanese_fields={len(fields)} name_markers={name_markers} control_fields_skipped={skipped_controls}')
    print(f"rows={len(lines)} continued_messages={continued} unquoted_fields={options} named_rows={sum((item['speaker'] is not None for item in messages))}")
    print(f'speaker_markers_overwritten={overwritten_speakers} speaker_markers_orphaned={orphan_speakers}')
    print(f'dynamic_text_macros={dict(sorted(text_macros.items()))} dynamic_speaker_macros={dict(sorted(speaker_macros.items()))}')
    print(f'source_quote_mismatches={len(unclosed)}')
    for item in unclosed[:10]:
        print(f"  quote-mismatch @0x{item['offset']:x}: {item['text']}")
    print(f'output={args.output}')
if __name__ == '__main__':
    main()
