"""Shared exact text invariants for this title's case-sensitive runtime macros."""
import collections
import json
import re
SOFT = re.compile('\\\\r\\\\n|\\\\n|\\r\\n|\\n')
PARAM = re.compile('<param=([^<>]+)>')
TAG = re.compile('<[^<>]+>')

def read_rows(path):
    return [json.loads(line) for line in path.read_text('utf8').splitlines() if line.strip()]

def macro_counts(text):
    return dict(collections.Counter(PARAM.findall(text)))

def utf16_length(text):
    return len(text.encode('utf-16-le')) // 2
