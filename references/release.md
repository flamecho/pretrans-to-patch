# Build a native delta release

## Freeze inputs before choosing the wrapper

Record requested target, current source version and accepted resource baseline.
Choose one deployment method matching the request: native override, manual
overlay, scripted installer or a file-relative image patcher. Compatibility-only
work freezes target native-file hashes; it does not authorize a font/text rebuild.

Assert expected source bytes, file hashes and schema before editing. Preserve
non-target fields, archive member order/identity, compressed streams where
possible, alignment and native capacity constraints. Validate inverse recovery
or every untouched interval. Equal extracted bytes alone do not validate native
sequential loading, index caches, external mirrored tables or container crypto.

Use a new versioned output; reject same-path inputs and existing outputs rather
than overwriting. Package intended deltas, manifest, deployment instructions,
source/version requirements and relevant notices only. Do not include complete
game images, original executables/firmware, keys, donor corpora or tool caches.

## Establish a writer separately from a reader

An [extraction helper](../scripts/extraction/index.md) proves only its documented
reading subset. Before editing a new dialect, identify the native consumer and
build a bounded writer in the project: assert source revision, record grammar,
encoded lengths, reference classes, allocation limits, ordering and compression.
Use no-op/inverse recovery and unchanged-byte checks, then independently reopen
the produced resource. Do not disable a reader assertion merely to accept a
rebuilt file or assume its random-access view matches sequential native loading.

Keep source records immutable. A translation adapter selects editable display
fields while preserving dynamic expressions and native identity. Reconcile
shared pools, mirrored indexes/caches and references after permitted size changes.
Adding soft LF bytes can change a proved length/count field despite identical
flattened wording; update only fields whose consumer semantics are established.
Bounded reader tests and the handoff validator do not supply this native writer.

## Platform decision

| Target | Establish before build |
|---|---|
| Native PC | Actual resource search order, plugin/override architecture, encoding, font and measurement APIs; hash-checked backup/restore |
| Switch | Correct base/update/DLC ownership and effective resources; native RomFS override paths; exact Build ID and loader address mapping for ExeFS patches |
| Vita | Effective base/update/rePatch precedence; target-accepted executable container, compression/segment semantics and deployment path |
| PSP | Source internal-file inventory, current-image extents, archive mirrors, authenticated caches, native executable and font limits |

Do not convert platforms by implication. Copying a decrypted analysis ELF into a
native EBOOT slot is not a deployable executable. A DLC can be an unlock flag
while its script resides in an update. Source metadata and actual loader behavior
decide ownership, not archive size or a successful generic extractor.

For manual overlays omit installer/uninstaller scripts, keep documentation out
of runtime paths and specify exactly which files to copy and restore. Test on a
scratch copy. Scripted installers must support the exact matching baseline and
verify backups, installed hashes, restoration and additions removed on rollback.

For PSP ISO delivery use [the reusable template](details/psp-delivery.md).
Its base contract identifies internal files and applies file-relative deltas to
the current ISO layout, not recorded LBAs or whole-image-size gates. Growth is a
separate opt-in with a proven native relocation/alias contract and independent
multi-extent/untouched-byte checks. Equivalent images can yield different whole
ISO hashes; target internal-file identity remains the compatibility contract.

## Read back the sealed artifact

Check ZIP member safety, collisions, CRCs, manifest coverage and every hash.
Then parse the bytes inside the final package, not just the build tree. Verify
all included executable/resource pairings, actual font samples and final text
requirements. Inspect a sealed EXE's embedded payload/config and use that same
EXE in isolated application tests; rebuilding a similar EXE is not equivalent.

GUI presentation changes still require embedded-payload/core identity and the
relevant actual-window check. A tested patcher GUI is not a tested game. See
[PSP image details](details/psp-delivery.md)
and [verification](verification.md) only when that layer needs work.

For a PSP buffer corruption or profile mismatch supported by consumer evidence,
read [native capacity/profile diagnosis](details/psp-native-capacity-and-profile-regressions.md).
Validate loaded lengths, allocator rounding, resource-switch sequences and the
memory budget independently of archive free space and parser acceptance.
