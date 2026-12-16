def render(parts):
    raw = ''.join(part['value'] for part in parts)
    speaker, separator, body = raw.partition('\n')
    if not separator or not body.lstrip().startswith(('「', '（', '『')):
        speaker = ''
    return raw.replace('\n', '').strip(), speaker
