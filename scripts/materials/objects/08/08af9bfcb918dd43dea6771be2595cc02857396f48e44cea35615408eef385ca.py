"""Shim: make `from cdarx import CDAR` resolve to the self-contained reader in cdarx.py,
so the pipeline no longer depends on tools/cdar.py (which was replaced at 23:36 with a
different implementation that does not parse this game's CDAR)."""
from cdarx import CDAR
