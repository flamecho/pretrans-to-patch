# Semantic soft wrapping

## Establish the layout contract

Recover a complete message from native clicks, hard page controls and reachable
branches before planning lines. A source string or physical record is not always
one message; a record may also imply an automatic native newline. Do not add
mutually exclusive name branches as if simultaneously displayed.

Use the adapter's [display-state evidence](extraction/layout.md), not the layout
of its reading TXT. Derived whole-page rows are useful review views; they do not
create extra game messages or erase intermediate waits. Preserve stable mapping
from each visual line back to the contributing native records and branch state.
If boundaries are unknown, resolve that parser/consumer question before reflow.

Measure the active frame's inner width/height, padding, scale, line spacing,
glyph advances and overhang, names and style controls. Include ordinary, log,
fullscreen, centered and special-position consumers actually used. A native
function's existence does not prove scripts call it. The longest source line is
an observation, never a measured renderer limit. Separate geometric capacity,
chosen release policy and observed maximum rows.

Widget auto-wrap, script soft breaks and hard page transitions are separate.
Inspect active runtime overrides; the source prefab can be overwritten each
message. Dynamic frame growth, scrollable content and rich-text size tags need
their own measures. Count positioning blank rows if the native reader does.

## Plan without changing wording

Honor the current user's policy. A character-count review trigger initiates
evaluation, not fixed-length slicing. Prefer fitting complete sentences/clauses;
then other meaningful punctuation; use natural phrase boundaries when width
requires them. Never split tightly related words merely to balance line lengths.
Unequal lines are acceptable. Judge ellipses/dashes in context; keep a complete
pause and tightly attached terminal punctuation intact where possible.

Protect names with honorifics, terms, numbers/times/ratios, repeated complete
words, macro expressions and control sequences as indivisible spans. A tokenizer
does not determine meaning. Freeze overrides by stable selector and exact text,
and invalidate an override when its source changes.

Only remove/add separators proven soft. Preserve flat translated text including
ordinary spaces, ordered macros, branches, voice IDs, waits and real page/click
boundaries. Source hard-group counts and effective layout profiles remain exact.
Retain fixed source line counts only when the user/consumer requires them; an
optional reflow need not inherit an old arbitrary line count.

## Review regressions and prove the result

Compare newly short rows with the baseline and the preceding boundary. Better
punctuation percentages can coexist with thousands of worse fragments. Audit
width/height, leading punctuation, protected-word cuts, repeated-word splits,
short fragments and special pauses together; do not optimize one aggregate ratio.

Measure both default and explicitly bounded custom names. A fullwidth sample is
not a worst-case width for a proportional font. Preserve original input limits
and use the real maximum profile; report inherited overflows separately from
newly introduced ones. Do not silently shrink a font, change clicks or rewrite
text to force a fit.

Reparse final packaged scripts and compare flattened wording, non-text fields,
record/control identity and native boundaries. Keep explicit exceptions tied to
source evidence, not broad punctuation exemptions. Freeze the last translation
revision before binding final counts and hashes.

## Relevant helpers and detail

[semantic_wrap.py](../scripts/semantic_wrap.py) plans fixed-count candidates from
caller-supplied atoms, width and boundary policy; it cannot infer semantics or
native pages. Use [fixed-line checks](../scripts/verify_soft_wrap.py) for that
contract, or [frozen-break audit](../scripts/audit_frozen_soft_breaks.py) when row
counts may change. Read [font production](details/font-production.md)
for measured glyphs and [bounded rewriting](details/binary-rewriting.md)
for executable-edit contracts.

[PSP capacity/profile diagnosis](details/psp-native-capacity-and-profile-regressions.md)
covers conditional buffer and window-profile failures. Apply those checks only
when the actual consumer evidence warrants them; no title's geometry is a default.

For fixed encoded-byte fields and relocation limits, read [script capacity](details/binary-rewriting.md).
