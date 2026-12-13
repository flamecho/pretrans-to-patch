"""Contextual overrides keyed by stable page ordinal and exact frozen prefix."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_b7539fcd08 as _ptp_config
PREFIXES = _ptp_config.value('prefixes_3618c5c41d')
DUPLICATES = {16231: 1615, 24684: 3087, 31396: 9789, 32466: 15708, 33227: 19256, 34458: 26032, 35022: 27990, 35297: 28392, 35368: 28529, 35512: 28673}
for repeated, original in DUPLICATES.items():
    PREFIXES[repeated] = PREFIXES[original]

def apply(text, prefixes):
    remaining = text
    lines = []
    for prefix in prefixes:
        assert remaining.startswith(prefix), (remaining, prefix)
        lines.append(prefix)
        remaining = remaining[len(prefix):]
    assert remaining
    lines.append(remaining)
    return lines
