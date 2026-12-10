# Intake, coverage and translation reuse

## Recover state

Record requested native target, edition/language, base/update/DLC relationship,
exact source hash, deployment method, latest accepted package and live ownership.
Resource equality does not make two differently packaged releases identical.
An old executable may intentionally be absent from the user-selected baseline.
Never restore historical members merely because an earlier case contained them.

Distinguish present evidence, historical reports and unknowns. Retain original
sources read-only and put edits in a separate work directory. Do not guess a
translation schema, compression variant or source revision from its filename.

## Accept extraction without losing its native identity

For raw resources enter [extraction](extraction.md) first. For existing records,
verify the exact source-set/member hashes, parser and policy identity, and the
native member/record/field/occurrence selectors before adopting them. Reopen raw
spans where available. Reject duplicated physical selectors hidden behind new
record IDs; different fields or proved occurrences remain separate records.
Retain the adapter's source-consumption and included/excluded/unresolved ledger.
A valid JSON schema cannot establish that an adapter found all display consumers.

Use the [handoff contract](extraction/handoff.md) or an equivalent project schema.
Keep original byte spans, parsed text, display projections, selected translations
and stored/lookup identities separate. Never use a TXT line number as the only
native key. Click segment and whole-page reading rows can refer to the same native
records; only the native record enters translation and writeback once. Reading
name expansion, speaker prefixes, ruby removal or page joining are not edits to
source data. A reading-only export may require renewed parsing before it can
support a patch; report the missing contracts rather than inventing controls.

## Inventory and match

1. Inventory every requested surface using stable source/member/record selectors.
   Include native fallback prompts and all default-name initialization paths.
   Kanji-only strings, English labels, mirrors, replay-only text and scrollable
   paragraphs require classification; a kana search cannot prove coverage.
2. Parse by the actual record grammar and validate extents, counts and references.
   If JSON fails, report why; permit only a separately recorded, bounded fallback
   for the demonstrated syntax problem. Never silently skip a failed resource.
3. Bind each translation row to its stable native selector and original source
   hash before matching. Candidate normalization (spaces/default names) never
   replaces the preserved source text or turns two source occurrences into one.
   Inspect the donor's table, source notices and license. First exact-match, then
   generate conservative whitespace/default-name candidates. Preserve original
   IDs, surrounding context, ambiguous matches and chosen provenance.
4. A unique match can still be shifted, truncated or contextually wrong. Check
   neighboring meanings, names and grammatical continuations. Translate missing
   material directly and record corrections separately from reused wording.
5. Freeze reviewed wording before layout. Compare ordered macro/control streams
   as well as text. Similar rendered words do not authorize merging distinct
   records, branches, voices or terminal empty slots.

Do not replace dynamic names with fixed defaults in patch bytes. Expand names
only in a temporary measurement view. Treat source, selected translation,
display output and internal identity as separate fields.

## Shared-identity hazards

Visible text can also supply a jump target, voice key, actor lookup, saved value
or filename. Trace all consumers before translation. For empty optional fields,
trace fallback-generated IDs and assignment values as well as explicit values.
Preserve original order for duplicate labels and original disabled choices that
lack a target. Never invent a route to make an audit green.

Name-entry defaults may come from a saved profile even after resource labels
change. Patch only the proven initializer or exact legacy fallback required by
scope; pass arbitrary custom values through. Present annotated pronoun choices
separately from stored identity and body expansion, so a label cannot become the
pronoun or break branching. Menu hiding may be original script behavior; compare
the same stage before restoring a supposedly missing UI.

When tables share identity, prove required equality on both sides. Prefer a
display conversion or explicit alias map; blanket substring replacement can
retranslate already converted names or grow a suffix repeatedly.

## Character and donor review

Keep original glyph distinctions and punctuation unless a wording correction is
authorized. Conversion dictionaries and tokenizers suggest candidates; context
decides adoption. Recollect the final repertoire after the last supplement or
annotation. A database field that sounds like “manual” is not proof of review.
Do not publish donor corpora or assume their terms permit redistribution.

## Further diagnosis

Read [choice identities](details/identity-contracts.md) for generated
targets; [voice keys](details/identity-contracts.md) for audio/backlog sharing;
[Mono display/state](engines/unity/display-state.md) for saved-name and UI logic.
Load only the guide matching the unresolved problem.

## Carry coverage through the whole task

Coverage follows requested surfaces through source discovery, extraction, donor
matching, direct supplements and final packaged readback. Count native records
separately from reading rows, duplicate language pools and excluded control/key
fields. Store an explicit reason for exclusions and an owner/evidence need for
unresolved fields. A narrative extraction preset cannot exclude menus or default
names from a full-visible-text patch. Update the ledger after a new UI path,
annotation or supplement changes the actual required repertoire.
