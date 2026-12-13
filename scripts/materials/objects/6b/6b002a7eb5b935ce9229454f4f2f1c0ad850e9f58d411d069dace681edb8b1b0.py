raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import struct, sys, os, re
SJIS2 = []
for lead in list(range(129, 160)) + list(range(224, 253)):
    for trail in list(range(64, 127)) + list(range(128, 253)):
        try:
            ch = bytes([lead, trail]).decode('cp932')
            if len(ch) == 1:
                SJIS2.append(ch)
        except Exception:
            pass
KANJI = [ch for ch in SJIS2 if '一' <= ch <= '鿿']
HIRA_BASE = 209
KATA_BASE = 292
KANJI_BASE = 491

def decode(code):
    if code >= 61440:
        return None
    if code <= 16:
        return None
    if HIRA_BASE <= code <= HIRA_BASE + 82:
        try:
            return bytes([130, 159 + (code - HIRA_BASE)]).decode('cp932')
        except Exception:
            return None
    if KATA_BASE <= code <= KATA_BASE + 85:
        try:
            return bytes([131, 64 + (code - KATA_BASE)]).decode('cp932')
        except Exception:
            return None
    if code >= KANJI_BASE:
        i = code - KANJI_BASE
        if 0 <= i < len(KANJI):
            return KANJI[i]
        return None
    s = code + 33088
    if 33088 <= s <= 33276:
        try:
            ch = s.to_bytes(2, 'big').decode('cp932')
            if len(ch) == 1:
                return ch
        except Exception:
            pass
    return None
