"""Explicit caller configuration; no discovery of original machine folders."""
import json
from pathlib import Path
_VALUES = {}
def configure(values):
    if not isinstance(values, dict): raise TypeError('Configuration must be a mapping')
    _VALUES.clear()
    _VALUES.update(values)
def load(filename):
    configure(json.loads(Path(filename).read_text(encoding='utf-8-sig')))
def value(key):
    if key not in _VALUES or _VALUES[key] is None: raise ValueError('Required explicit source configuration: '+key)
    return _VALUES[key]
def path(key):
    return Path(value(key))
def bytes_value(key):
    return bytes.fromhex(value(key))
