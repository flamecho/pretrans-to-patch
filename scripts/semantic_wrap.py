"""Plan a fixed number of explicit visual lines without editing any text."""

from dataclasses import dataclass
from functools import lru_cache
from math import isfinite
from typing import Callable, Sequence


@dataclass(frozen=True)
class WrapPlan:
    lines: tuple[str, ...]
    widths: tuple[float, ...]
    cuts: tuple[int, ...]  # character offsets into text with soft breaks removed


def plan_wrap(
    source_lines: Sequence[str],
    baseline_lines: Sequence[str],
    atoms: Sequence[str],
    measure: Callable[[str], float],
    boundary_cost: Callable[[str, str], tuple[int, int, int] | None],
    width_limit: float,
    *,
    tolerance: float = 0.0,
    span_valid: Callable[[str, int], bool] | None = None,
    tie_break: str = "preserve",
) -> WrapPlan | None:
    """Return a plan, or None if ineligible or no legal split fits.

    Pass logical lines without their separators from one click/page. ``atoms``
    must reconstruct the baseline and may protect words, macros and tags.
    ``measure`` receives a raw candidate line; it must apply the actual display
    rules for formatting, dynamic names and font metrics. ``boundary_cost``
    receives the raw prefix and suffix at a proposed cut, returns None to ban
    it, or (in_sentence, clause, other_penalty) to rank it lexicographically.
    ``tie_break='preserve'`` prefers fewer moved breaks, then smaller shifts.
    ``tie_break='latest'`` prefers later legal cuts after boundary quality,
    useful for width-forced wrapping that retains complete earlier phrases.
    Neither policy scores line-length balance. The boundary callback must
    forbid in-sentence cuts when they are not permitted by the current task.
    A caller with more than one active display profile must enforce every
    required profile, e.g. by measuring max(line width / box width).
    Optional ``span_valid(raw_line, zero_based_row)`` rejects undesirable whole
    spans, such as a one-character fragment. Keep language/title exceptions in
    this callback; boundary costs alone cannot judge a complete proposed line.
    """
    count = len(source_lines)
    if count <= 1:
        return None
    if len(baseline_lines) != count:
        raise ValueError("baseline line count differs from source")
    if any("\n" in line or "\r" in line for line in baseline_lines):
        raise ValueError("supply logical lines without separators")
    if not isfinite(width_limit) or width_limit <= 0 or not isfinite(tolerance) or tolerance < 0:
        raise ValueError("invalid width limit or tolerance")
    if tie_break not in {"preserve", "latest"}:
        raise ValueError("tie_break must be 'preserve' or 'latest'")
    flat = "".join(baseline_lines)
    if not all(atoms) or "".join(atoms) != flat:
        raise ValueError("atoms must reconstruct all baseline characters exactly")
    n = len(atoms)
    if n < count:
        return None

    positions = [0]
    for atom in atoms:
        positions.append(positions[-1] + len(atom))
    old_cuts = []
    offset = 0
    for line in baseline_lines[:-1]:
        offset += len(line)
        old_cuts.append(offset)
    costs = {
        i: boundary_cost(flat[:positions[i]], flat[positions[i]:])
        for i in range(1, n)
    }

    @lru_cache(maxsize=None)
    def width(start, end):
        result = measure(flat[positions[start]:positions[end]])
        if not isfinite(result) or result < 0:
            raise ValueError("line measure must be finite and nonnegative")
        return result

    # Widths need not be additive or monotone (e.g. kerning or formatting).
    states = {0: ((0, 0, 0, 0, 0), ())}
    for row in range(count):
        remaining = count - row - 1
        next_states = {}
        for start, (score, cuts) in states.items():
            for end in range(start + 1, n - remaining + 1) if remaining else (n,):
                penalty = costs[end] if remaining else (0, 0, 0)
                if penalty is None or not flat[positions[start]:positions[end]].strip():
                    continue
                if span_valid is not None and not span_valid(flat[positions[start]:positions[end]], row):
                    continue
                line_width = width(start, end)
                if line_width > width_limit + tolerance:
                    continue
                shift = abs(positions[end] - old_cuts[row]) if remaining and tie_break == "preserve" else 0
                candidate = (
                    score[0] + penalty[0], score[1] + penalty[1], score[2] + penalty[2],
                    score[3] + bool(shift), score[4] + shift,
                )
                candidate_cuts = cuts + (end,)
                candidate_key = (candidate, tuple(-positions[i] for i in candidate_cuts))
                previous = next_states.get(end)
                previous_key = (
                    previous[0], tuple(-positions[i] for i in previous[1])
                ) if previous is not None else None
                if previous_key is None or candidate_key < previous_key:
                    next_states[end] = (candidate, candidate_cuts)
        states = next_states
        if not states:
            return None

    ends = states[n][1]
    spans = list(zip((0,) + ends[:-1], ends))
    return WrapPlan(
        tuple(flat[positions[a]:positions[b]] for a, b in spans),
        tuple(width(a, b) for a, b in spans),
        tuple(positions[i] for i in ends[:-1]),
    )
