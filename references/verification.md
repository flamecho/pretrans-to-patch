# Verification and closeout

## Validation layers

| Layer | Required proof | What it does not prove |
|---|---|---|
| Source | Exact revision/hash, parser/schema and expected bytes | Another edition's compatibility |
| Text | Complete requested coverage, provenance, keys/control/page identity | Runtime display or translation proofreading |
| Typography | Final repertoire, native mapping/ink/bindings, measured profiles, approved sample identity | Arbitrary player Unicode or GPU appearance |
| Binary | Reference/extent/alignment/capacity checks; inverse or unchanged-byte proof | Native load behavior without a proved consumer |
| Package | Safe paths, CRCs, complete payload manifests/hashes, final-resource parse | Engine correctness by itself |
| Deployment | Isolated copy/apply/restore and actual payload identity | Game boot or on-device rendering |
| Runtime | Authorized execution of the exact target and reported path | Paths/scenes not exercised |

Keep user acceptance, patcher GUI tests, isolated CPU checks and actual game
runtime as separate fields. CPU interpreters must state stubs, bounds, actual
instructions and negative controls; token resolution alone may miss initializer,
allocation, GC, async or relocation behavior. Mark untested runtime false.

Reuse a passed check if its inputs, tool, policy and consumer assumptions are
unchanged. A documentation-only move needs link verification, not a game rebuild.
A final wording/font/glyph change invalidates its dependent coverage/layout
evidence; rerun that scope and the final package layer. Hash-bind every result.

## Feedback diagnosis

Identify the exact displayed media/release before inferring a cache or loader
cause. Compare original behavior at the same stage and respect live user work.
Separate observed facts from tested causes and unresolved leads. Component-group
isolation against a working baseline is more useful than stacking speculative
fixes. A failed hypothesis remains history, not a universal troubleshooting rule.

Record an original anomaly rather than silently repairing unrelated branches,
empty placeholders or disabled routes. Keep known scope exclusions explicit.
Accepted output does not erase unresolved observations or retroactively make
static work a runtime test.

## Closeout

Preserve originals, databases, reusable tools, notices, frozen wording, durable
evidence, current installations, rollback material and accepted releases. If the
user intentionally moved an artifact, record it as user-managed; do not search,
restore or rebuild it merely to tidy a report.

When cleanup is authorized and its acceptance condition is met, inventory exact
resolved targets and their ownership. Copy reusable material and referenced
evidence out first, check hashes, then update links. Reject unrelated projects,
live inputs, reparse points and protected extraction stores. For a redundant
unpacked delivery compare the full retained package before classifying it.

Move only approved targets to the OS Recycle Bin and verify the actual result.
Never fall back to permanent deletion or empty the bin. On a failed/partial
operation reconcile original paths and receipts before retrying. Record top-level
targets, file counts, bytes moved and any retained exceptions; bytes recycled
are not the same as disk space freed.

Archive general decisions with their conditions. Keep offsets, fonts, versions,
case acceptance and source snapshots with their engine-specific case, never as
another game's defaults. Historical builders require deliberate adaptation.
Details: [validation lessons](verification.md) and [tool index](reusable-assets.md).
